import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from sklearn.metrics.pairwise import cosine_similarity

from app.config.database import proposals_collection, reference_papers_collection, users_collection
from app.ml.faiss import papers_faiss, proposals_faiss
from app.services.embedding_service import chunk_text, generate_embeddings_batch
from app.services.paper_ingestion_service import (
    seed_default_papers_if_empty,
    sync_proposals_faiss,
)
from app.services.preprocessing import extract_abstract_from_text, extract_authors_from_text


_STOPWORDS = {
    "about", "above", "after", "again", "against", "among", "analysis",
    "approach", "based", "because", "before", "being", "between", "could",
    "during", "efficient", "evaluation", "framework", "however", "method",
    "methods", "model", "models", "other", "paper", "proposed", "research",
    "results", "several", "should", "since", "study", "system", "systems",
    "their", "there", "these", "those", "through", "under", "using", "where",
    "which", "while", "within", "without", "would",
}


def _extract_keywords(text: str) -> Set[str]:
    tokens = re.findall(r"[a-zA-Z0-9]{4,}", (text or "").lower())
    return {t for t in tokens if t not in _STOPWORDS}


def _keyword_jaccard(query_kw: Set[str], candidate_text: str) -> float:
    if not query_kw:
        return 0.0
    cand_kw = _extract_keywords(candidate_text)
    if not cand_kw:
        return 0.0
    union = query_kw | cand_kw
    return len(query_kw & cand_kw) / len(union) if union else 0.0


def calculate_similarity(current_embedding, stored_embeddings):
    """Legacy pairwise cosine similarity retained for backward compatibility."""
    if not stored_embeddings:
        return []

    similarities = []
    for item in stored_embeddings:
        similarity = cosine_similarity(
            [current_embedding],
            [item["embedding"]],
        )[0][0]
        similarities.append({
            "_id": str(item["_id"]),
            "title": item["title"],
            "similarity_score": round(float(similarity * 100), 2),
        })

    similarities.sort(key=lambda x: x["similarity_score"], reverse=True)
    return similarities


def _ensure_indexes_ready() -> None:
    """Lazy-initialize both FAISS stores from MongoDB / seed data if empty."""
    proposals_faiss.ensure_loaded()
    if (
        proposals_faiss.get_stats()["total_chunks"] == 0
        and proposals_collection.count_documents({}) > 0
    ):
        sync_proposals_faiss()

    papers_faiss.ensure_loaded()
    if papers_faiss.get_stats()["total_chunks"] == 0:
        seed_default_papers_if_empty()


def _aggregate_chunk_hits(
    chunk_hits: List[Dict[str, Any]],
    query_keywords: Set[str],
    query_domain: str,
    exclude_doc_id: Optional[str],
    top_k: int,
) -> List[Dict[str, Any]]:
    """Aggregate chunk-level FAISS hits into ranked document-level similarity matches."""
    if not chunk_hits:
        return []

    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for hit in chunk_hits:
        doc_id = hit.get("doc_id")
        if not doc_id or (exclude_doc_id and doc_id == exclude_doc_id):
            continue
        grouped[doc_id].append(hit)

    results: List[Dict[str, Any]] = []
    norm_domain = (query_domain or "").strip().lower()

    for doc_id, hits in grouped.items():
        hits.sort(key=lambda h: h["chunk_score"], reverse=True)
        best_hit = hits[0]
        best_sem = best_hit["chunk_score"]
        top2_avg = (
            (hits[0]["chunk_score"] + hits[1]["chunk_score"]) / 2.0
            if len(hits) > 1
            else best_sem
        )

        cand_text = f"{best_hit.get('title', '')} {best_hit.get('snippet', '')}"
        kw_score = _keyword_jaccard(query_keywords, cand_text)

        combined_ratio = (0.80 * best_sem) + (0.15 * top2_avg) + (0.05 * kw_score)
        score_pct = combined_ratio * 100.0

        cand_domain = (best_hit.get("domain") or "").strip().lower()
        if norm_domain and cand_domain and (norm_domain in cand_domain or cand_domain in norm_domain):
            score_pct += 2.0

        score_pct = round(max(0.0, min(100.0, score_pct)), 2)

        results.append({
            "_id": doc_id,
            "title": best_hit.get("title", "Untitled"),
            "similarity_score": score_pct,
            "source_type": best_hit.get("source_type", "proposal"),
            "source": best_hit.get("source", "internal_proposal"),
            "domain": best_hit.get("domain", ""),
            "year": best_hit.get("year"),
            "url": best_hit.get("url", ""),
            "authors": best_hit.get("authors", []),
            "matched_snippet": best_hit.get("snippet", ""),
        })

    results.sort(key=lambda r: r["similarity_score"], reverse=True)
    return results[:top_k]


def index_proposal_in_faiss(proposal_doc: Dict[str, Any]) -> int:
    """Chunk, embed, and add a newly saved proposal into proposals_faiss."""
    doc_id = str(proposal_doc["_id"])
    text = f"{proposal_doc.get('title', '')}. {proposal_doc.get('domain', '')}. {proposal_doc.get('extracted_text', '')}".strip()
    chunks = chunk_text(text)
    if not chunks:
        return 0
    vectors = generate_embeddings_batch(chunks)
    uploaded_at = proposal_doc.get("uploaded_at")
    year = uploaded_at.year if hasattr(uploaded_at, "year") else None
    meta = {
        "source_type": "proposal",
        "title": proposal_doc.get("title", "Untitled Proposal"),
        "domain": proposal_doc.get("domain", "General"),
        "source": "internal_proposal",
        "year": year,
        "url": "",
        "authors": [proposal_doc.get("researcher_email", "")] if proposal_doc.get("researcher_email") else [],
    }
    return proposals_faiss.add_document_chunks(
        doc_id=doc_id,
        chunks=chunks,
        embeddings=vectors,
        doc_metadata=meta,
        replace_existing=True,
        persist=True,
    )


def find_similar_documents(
    query_text: str,
    title: str = "",
    domain: str = "",
    exclude_doc_id: Optional[str] = None,
    top_k_proposals: int = 5,
    top_k_papers: int = 5,
) -> Dict[str, Any]:
    """
    Search both internal proposals and external white papers / research literature
    using chunked Sentence-BERT embeddings + FAISS cosine similarity + keyword boost.
    """
    _ensure_indexes_ready()

    full_query = f"{title}. {domain}. {query_text}".strip()
    query_chunks = chunk_text(full_query, chunk_words=180, overlap_words=40, max_chunks=8)
    if not query_chunks:
        return {
            "internal_matches": [],
            "literature_matches": [],
            "combined_matches": [],
            "highest_score": None,
        }

    query_vectors = generate_embeddings_batch(query_chunks)
    query_kw = _extract_keywords(full_query[:4000])

    prop_hits = proposals_faiss.search(query_vectors, top_k=30)
    paper_hits = papers_faiss.search(query_vectors, top_k=40)

    internal_matches = _aggregate_chunk_hits(
        prop_hits, query_kw, domain, exclude_doc_id, top_k_proposals
    )
    literature_matches = _aggregate_chunk_hits(
        paper_hits, query_kw, domain, exclude_doc_id, top_k_papers
    )

    combined = sorted(
        internal_matches + literature_matches,
        key=lambda x: x["similarity_score"],
        reverse=True,
    )
    highest_score = combined[0]["similarity_score"] if combined else None

    return {
        "internal_matches": internal_matches,
        "literature_matches": literature_matches,
        "combined_matches": combined,
        "highest_score": highest_score,
    }


def semantic_search_library(
    query: str,
    domain: Optional[str] = None,
    source: Optional[str] = None,
    include_public_proposals: bool = True,
    top_k: int = 12,
) -> List[Dict[str, Any]]:
    """
    FAISS semantic search for the Common User / R&D Paper Reference Library.
    Searches merged external research papers and optionally public/accepted proposals.
    """
    _ensure_indexes_ready()
    clean_query = (query or "").strip()
    if not clean_query:
        return []

    query_vec = generate_embeddings_batch([clean_query])
    query_kw = _extract_keywords(clean_query)

    paper_hits = papers_faiss.search(query_vec, top_k=max(40, top_k * 4))
    paper_matches = _aggregate_chunk_hits(
        paper_hits, query_kw, domain or "", None, top_k * 2
    )

    # Enrich with full abstract & citation count from MongoDB
    from bson import ObjectId

    paper_ids = []
    for m in paper_matches:
        try:
            paper_ids.append(ObjectId(m["_id"]))
        except Exception:
            pass
    paper_docs = {}
    if paper_ids:
        for doc in reference_papers_collection.find({"_id": {"$in": paper_ids}}):
            paper_docs[str(doc["_id"])] = doc

    uploader_emails = {
        d.get("uploaded_by", "")
        for d in paper_docs.values()
        if d.get("uploaded_by")
    }
    uploader_map = {
        u["email"]: u.get("name", "")
        for u in users_collection.find({"email": {"$in": list(uploader_emails)}}, {"email": 1, "name": 1})
        if u.get("email")
    } if uploader_emails else {}

    enriched: List[Dict[str, Any]] = []
    for m in paper_matches:
        if domain and domain.lower() != "all":
            if domain.lower() not in (m.get("domain") or "").lower():
                continue
        if source and source.lower() != "all":
            if source.lower() != (m.get("source") or "").lower():
                continue
        doc = paper_docs.get(m["_id"], {})
        has_local_pdf = bool(doc.get("file_path") and Path(doc["file_path"]).exists())
        abstract = doc.get("abstract", m.get("matched_snippet", ""))
        authors = doc.get("authors", m.get("authors", []))
        if doc.get("source") == "local_whitepaper":
            full_or_abs = doc.get("full_text", "") or abstract
            extracted_abs = extract_abstract_from_text(full_or_abs)
            if extracted_abs:
                abstract = extracted_abs
            extracted_auth = extract_authors_from_text(full_or_abs)
            if extracted_auth:
                authors = extracted_auth
        up_email = doc.get("uploaded_by", "")
        up_name = doc.get("uploaded_by_name") or uploader_map.get(up_email, "")
        enriched.append({
            **m,
            "authors": authors,
            "abstract": abstract,
            "pdf_url": doc.get("pdf_url", ""),
            "has_pdf": has_local_pdf or bool(doc.get("pdf_url")),
            "uploaded_by_name": up_name,
            "uploaded_by_email": up_email,
            "citation_count": doc.get("citation_count", 0),
        })

    if include_public_proposals and (not source or source.lower() in ("all", "internal_proposal")):
        prop_hits = proposals_faiss.search(query_vec, top_k=25)
        prop_matches = _aggregate_chunk_hits(
            prop_hits, query_kw, domain or "", None, top_k
        )
        prop_oids = []
        for pm in prop_matches:
            try:
                prop_oids.append(ObjectId(pm["_id"]))
            except Exception:
                pass
        if prop_oids:
            public_docs = {
                str(d["_id"]): d
                for d in proposals_collection.find(
                    {
                        "_id": {"$in": prop_oids},
                        "$or": [
                            {"is_public": True},
                            {"human_review.final_recommendation": "accept"},
                        ],
                    },
                    {"embedding": 0},
                )
            }
            prop_emails = {d.get("researcher_email", "") for d in public_docs.values() if d.get("researcher_email")}
            prop_uploader_map = {
                u["email"]: u.get("name", "")
                for u in users_collection.find({"email": {"$in": list(prop_emails)}}, {"email": 1, "name": 1})
                if u.get("email")
            } if prop_emails else {}

            for pm in prop_matches:
                pdoc = public_docs.get(pm["_id"])
                if not pdoc:
                    continue
                if domain and domain.lower() != "all":
                    if domain.lower() not in (pdoc.get("domain") or "").lower():
                        continue
                raw_text = pdoc.get("extracted_text") or ""
                summary = (
                    extract_abstract_from_text(raw_text)
                    or (pdoc.get("evaluation") or {}).get("summary")
                    or raw_text[:450]
                )
                up_email = pdoc.get("researcher_email", "")
                up_name = prop_uploader_map.get(up_email, "")
                paper_authors = extract_authors_from_text(raw_text) or (
                    [up_name] if up_name else ["Approved R&D Proposal"]
                )
                file_path = pdoc.get("file_path") or ""
                has_pdf = bool(file_path and Path(file_path).exists())
                enriched.append({
                    "_id": pm["_id"],
                    "title": pdoc.get("title", pm["title"]),
                    "similarity_score": pm["similarity_score"],
                    "source_type": "proposal",
                    "source": "public_proposal",
                    "domain": pdoc.get("domain", pm.get("domain", "")),
                    "year": pm.get("year"),
                    "url": "",
                    "pdf_url": "",
                    "has_pdf": has_pdf,
                    "authors": paper_authors,
                    "uploaded_by_name": up_name,
                    "uploaded_by_email": up_email,
                    "abstract": summary,
                    "matched_snippet": pm.get("matched_snippet", ""),
                    "citation_count": 0,
                })

    enriched.sort(key=lambda x: x["similarity_score"], reverse=True)
    return enriched[:top_k]
