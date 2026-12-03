import json
import re
import shutil
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

import requests

from app.config.database import proposals_collection, reference_papers_collection, users_collection
from app.ml.faiss import papers_faiss, proposals_faiss
from app.services.embedding_service import chunk_text, generate_embeddings_batch
from app.services.pdf_service import extract_text
from app.services.preprocessing import (
    extract_abstract_from_text,
    extract_authors_from_text,
    preprocess_text,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
SEED_FILE = PROJECT_ROOT / "dataset" / "seed_papers.json"
WHITEPAPER_UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploads" / "whitepapers"
WHITEPAPER_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def reconstruct_openalex_abstract(inverted_index: Optional[Dict[str, List[int]]]) -> str:
    """Reconstruct plain-text abstract from OpenAlex's inverted index format."""
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    position_words: Dict[int, str] = {}
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            position_words[pos] = word
    if not position_words:
        return ""
    max_pos = max(position_words.keys())
    words = [position_words.get(i, "") for i in range(max_pos + 1)]
    return re.sub(r"\s+", " ", " ".join(w for w in words if w)).strip()


def fetch_openalex_papers(
    query: str,
    domain: Optional[str] = None,
    limit: int = 25,
) -> List[Dict[str, Any]]:
    """Fetch research papers & white papers from the free OpenAlex REST API."""
    per_page = max(1, min(limit, 50))
    params = {
        "search": query,
        "per-page": per_page,
        "filter": "has_abstract:true",
        "sort": "relevance_score:desc",
    }
    headers = {
        "User-Agent": "AI-RD-Evaluation-System/2.0 (mailto:research-eval@example.org)"
    }
    resp = requests.get("https://api.openalex.org/works", params=params, headers=headers, timeout=20)
    resp.raise_for_status()
    data = resp.json()

    papers: List[Dict[str, Any]] = []
    for work in data.get("results", []):
        title = (work.get("display_name") or work.get("title") or "").strip()
        abstract = reconstruct_openalex_abstract(work.get("abstract_inverted_index"))
        if not title or not abstract:
            continue

        authors = [
            a.get("author", {}).get("display_name", "").strip()
            for a in work.get("authorships", [])
            if a.get("author", {}).get("display_name")
        ][:10]

        primary_topic = work.get("primary_topic") or {}
        inferred_domain = (
            domain
            or primary_topic.get("field", {}).get("display_name")
            or primary_topic.get("display_name")
            or "General R&D"
        )

        best_oa = work.get("best_oa_location") or {}
        oa_info = work.get("open_access") or {}
        pdf_url = best_oa.get("pdf_url") or oa_info.get("oa_url") or ""
        landing_url = work.get("doi") or best_oa.get("landing_page_url") or work.get("id") or ""

        openalex_id = (work.get("id") or "").split("/")[-1]
        papers.append({
            "external_id": f"openalex:{openalex_id}" if openalex_id else f"openalex:{uuid4()}",
            "title": title,
            "authors": authors,
            "abstract": abstract,
            "domain": inferred_domain,
            "source": "openalex",
            "year": work.get("publication_year"),
            "url": landing_url,
            "pdf_url": pdf_url,
            "citation_count": int(work.get("cited_by_count") or 0),
        })

    return papers


def fetch_arxiv_papers(
    query: str,
    domain: Optional[str] = None,
    limit: int = 25,
) -> List[Dict[str, Any]]:
    """Fetch preprints & technical white papers from the free arXiv Atom API."""
    max_results = max(1, min(limit, 50))
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    resp = requests.get("https://export.arxiv.org/api/query", params=params, timeout=20)
    resp.raise_for_status()

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(resp.text)

    papers: List[Dict[str, Any]] = []
    for entry in root.findall("atom:entry", ns):
        raw_title = entry.findtext("atom:title", default="", namespaces=ns)
        raw_abstract = entry.findtext("atom:summary", default="", namespaces=ns)
        title = re.sub(r"\s+", " ", raw_title).strip()
        abstract = re.sub(r"\s+", " ", raw_abstract).strip()
        if not title or not abstract:
            continue

        entry_id = entry.findtext("atom:id", default="", namespaces=ns).strip()
        arxiv_short = entry_id.split("/abs/")[-1] if "/abs/" in entry_id else entry_id.split("/")[-1]

        authors = [
            a.findtext("atom:name", default="", namespaces=ns).strip()
            for a in entry.findall("atom:author", ns)
            if a.findtext("atom:name", default="", namespaces=ns)
        ][:10]

        published = entry.findtext("atom:published", default="", namespaces=ns)
        year = int(published[:4]) if len(published) >= 4 and published[:4].isdigit() else None

        pdf_url = ""
        for link in entry.findall("atom:link", ns):
            if link.attrib.get("title") == "pdf" or link.attrib.get("type") == "application/pdf":
                pdf_url = link.attrib.get("href", "")
                break
        if not pdf_url and arxiv_short:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_short}.pdf"

        cat_el = entry.find("atom:category", ns)
        category = cat_el.attrib.get("term", "") if cat_el is not None else ""

        papers.append({
            "external_id": f"arxiv:{arxiv_short}" if arxiv_short else f"arxiv:{uuid4()}",
            "title": title,
            "authors": authors,
            "abstract": abstract,
            "domain": domain or category or "Computer Science & AI",
            "source": "arxiv",
            "year": year,
            "url": entry_id,
            "pdf_url": pdf_url,
            "citation_count": 0,
        })

    return papers


def _build_paper_index_text(paper: Dict[str, Any]) -> str:
    parts = [
        paper.get("title", ""),
        paper.get("domain", ""),
        paper.get("abstract", ""),
        paper.get("full_text", ""),
    ]
    return " ".join(p.strip() for p in parts if p and p.strip())


def index_paper_in_faiss(paper_doc: Dict[str, Any], persist: bool = True) -> int:
    """Chunk, embed, and add a single reference paper document into papers_faiss."""
    doc_id = str(paper_doc["_id"])
    text = _build_paper_index_text(paper_doc)
    chunks = chunk_text(text)
    if not chunks:
        return 0
    vectors = generate_embeddings_batch(chunks)
    meta = {
        "source_type": "reference_paper",
        "title": paper_doc.get("title", "Untitled Paper"),
        "domain": paper_doc.get("domain", "General R&D"),
        "source": paper_doc.get("source", "openalex"),
        "year": paper_doc.get("year"),
        "url": paper_doc.get("url") or paper_doc.get("pdf_url") or "",
        "authors": paper_doc.get("authors", [])[:5],
    }
    return papers_faiss.add_document_chunks(
        doc_id=doc_id,
        chunks=chunks,
        embeddings=vectors,
        doc_metadata=meta,
        replace_existing=True,
        persist=persist,
    )


def ingest_papers(papers: List[Dict[str, Any]]) -> Dict[str, int]:
    """Deduplicate papers, store them in MongoDB, and add chunks to FAISS."""
    inserted = 0
    skipped = 0
    chunks_indexed = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    for item in papers:
        title = (item.get("title") or "").strip()
        abstract = (item.get("abstract") or "").strip()
        if not title or not abstract:
            skipped += 1
            continue

        ext_id = item.get("external_id")
        existing = None
        if ext_id:
            existing = reference_papers_collection.find_one({"external_id": ext_id}, {"_id": 1})
        if not existing:
            existing = reference_papers_collection.find_one(
                {"title": {"$regex": f"^{re.escape(title)}$", "$options": "i"}},
                {"_id": 1},
            )
        if existing:
            skipped += 1
            continue

        doc = {
            "external_id": ext_id or f"custom:{uuid4()}",
            "title": title,
            "authors": item.get("authors") or [],
            "abstract": abstract,
            "full_text": item.get("full_text", ""),
            "domain": item.get("domain") or "General R&D",
            "source": item.get("source") or "openalex",
            "year": item.get("year"),
            "url": item.get("url") or "",
            "pdf_url": item.get("pdf_url") or "",
            "citation_count": int(item.get("citation_count") or 0),
            "ingested_at": now_iso,
        }
        res = reference_papers_collection.insert_one(doc)
        doc["_id"] = res.inserted_id
        chunks_indexed += index_paper_in_faiss(doc, persist=False)
        inserted += 1

    if inserted > 0:
        papers_faiss.save()

    return {
        "fetched": len(papers),
        "inserted": inserted,
        "skipped": skipped,
        "chunks_indexed": chunks_indexed,
    }


def ingest_pdf_whitepaper(
    file: Any,
    title: str,
    domain: str,
    authors: List[str],
    year: Optional[int],
    uploaded_by: str,
) -> Dict[str, Any]:
    """Save a white-paper PDF locally, extract text, store in MongoDB, and index in FAISS."""
    filename = f"{uuid4()}.pdf"
    file_path = WHITEPAPER_UPLOAD_DIR / filename

    with open(str(file_path), "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    raw_text = extract_text(str(file_path))
    clean_text = preprocess_text(raw_text)
    if not clean_text:
        raise ValueError("Could not extract readable text from the uploaded PDF.")

    abstract = (
        extract_abstract_from_text(raw_text)
        or extract_abstract_from_text(clean_text)
        or clean_text[:600].strip()
    )
    resolved_authors = authors or extract_authors_from_text(raw_text) or extract_authors_from_text(clean_text)
    uploader_doc = users_collection.find_one({"email": uploaded_by}, {"name": 1}) if uploaded_by else None
    uploaded_by_name = (uploader_doc or {}).get("name", "")

    now_iso = datetime.now(timezone.utc).isoformat()
    doc = {
        "external_id": f"local:{filename}",
        "title": title.strip(),
        "authors": resolved_authors,
        "abstract": abstract,
        "full_text": clean_text,
        "domain": domain.strip() or "General R&D",
        "source": "local_whitepaper",
        "year": year or datetime.now(timezone.utc).year,
        "url": "",
        "pdf_url": "",
        "file_path": str(file_path),
        "uploaded_by": uploaded_by,
        "uploaded_by_name": uploaded_by_name,
        "citation_count": 0,
        "ingested_at": now_iso,
    }
    res = reference_papers_collection.insert_one(doc)
    doc["_id"] = res.inserted_id
    chunks_added = index_paper_in_faiss(doc, persist=True)

    doc["_id"] = str(doc["_id"])
    doc.pop("full_text", None)
    doc["chunks_indexed"] = chunks_added
    return doc


def seed_default_papers_if_empty() -> Dict[str, int]:
    """Ensure baseline seed papers exist in MongoDB and are indexed in FAISS."""
    count = reference_papers_collection.count_documents({})
    result = {"fetched": 0, "inserted": 0, "skipped": 0, "chunks_indexed": 0}
    if count == 0 and SEED_FILE.exists():
        with open(SEED_FILE, "r", encoding="utf-8") as fh:
            seed_data = json.load(fh)
        result = ingest_papers(seed_data)

    # Ensure FAISS index matches MongoDB if index is currently empty
    papers_faiss.ensure_loaded()
    if papers_faiss.get_stats()["total_chunks"] == 0 and reference_papers_collection.count_documents({}) > 0:
        sync_papers_faiss()
    return result


def backfill_local_whitepaper_abstracts() -> int:
    """
    Re-extract clean abstracts and paper authors for previously uploaded
    local white papers when needed.
    """
    updated = 0
    for doc in reference_papers_collection.find({"source": "local_whitepaper", "full_text": {"$exists": True}}):
        updates: Dict[str, Any] = {}
        extracted = extract_abstract_from_text(doc.get("full_text", ""))
        if extracted and extracted != doc.get("abstract"):
            updates["abstract"] = extracted
        if not doc.get("authors"):
            extracted_authors = extract_authors_from_text(doc.get("full_text", ""))
            if extracted_authors:
                updates["authors"] = extracted_authors
        if updates:
            reference_papers_collection.update_one({"_id": doc["_id"]}, {"$set": updates})
            updated += 1
    return updated


def sync_papers_faiss() -> Dict[str, Any]:
    """Rebuild the reference papers FAISS index from MongoDB."""
    papers_faiss.clear(persist=False)
    total_chunks = 0
    total_docs = 0
    for paper in reference_papers_collection.find({}):
        total_chunks += index_paper_in_faiss(paper, persist=False)
        total_docs += 1
    papers_faiss.save()
    return {"papers_indexed": total_docs, "chunks_indexed": total_chunks}


def sync_proposals_faiss() -> Dict[str, Any]:
    """Rebuild the internal proposals FAISS index from MongoDB."""
    proposals_faiss.clear(persist=False)
    total_chunks = 0
    total_docs = 0
    for prop in proposals_collection.find({}):
        text = prop.get("extracted_text") or ""
        full = f"{prop.get('title', '')}. {prop.get('domain', '')}. {text}".strip()
        chunks = chunk_text(full)
        if not chunks:
            continue
        vectors = generate_embeddings_batch(chunks)
        meta = {
            "source_type": "proposal",
            "title": prop.get("title", "Untitled Proposal"),
            "domain": prop.get("domain", "General"),
            "source": "internal_proposal",
            "year": prop.get("uploaded_at").year if hasattr(prop.get("uploaded_at"), "year") else None,
            "url": "",
            "authors": [prop.get("researcher_email", "")] if prop.get("researcher_email") else [],
        }
        total_chunks += proposals_faiss.add_document_chunks(
            doc_id=str(prop["_id"]),
            chunks=chunks,
            embeddings=vectors,
            doc_metadata=meta,
            replace_existing=True,
            persist=False,
        )
        total_docs += 1
    proposals_faiss.save()
    return {"proposals_indexed": total_docs, "chunks_indexed": total_chunks}


def rebuild_all_faiss_indexes() -> Dict[str, Any]:
    """Rebuild both internal proposals and reference papers FAISS indexes."""
    p_stats = sync_proposals_faiss()
    r_stats = sync_papers_faiss()
    return {**p_stats, **r_stats}
