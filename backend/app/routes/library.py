import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.config.database import (
    bookmarks_collection,
    proposals_collection,
    reference_papers_collection,
    users_collection,
)
from app.dependencies.auth import get_current_user, require_role
from app.ml.faiss import papers_faiss, proposals_faiss
from app.services.paper_ingestion_service import (
    backfill_local_whitepaper_abstracts,
    fetch_arxiv_papers,
    fetch_openalex_papers,
    ingest_papers,
    ingest_pdf_whitepaper,
    rebuild_all_faiss_indexes,
    seed_default_papers_if_empty,
)
from app.services.preprocessing import extract_abstract_from_text, extract_authors_from_text
from app.services.similarity_service import semantic_search_library


router = APIRouter(prefix="/library", tags=["R&D Reference Library"])


def _safe_pdf_name(title: str, fallback: str = "paper.pdf") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_\- ]+", "", (title or "")).strip()
    cleaned = re.sub(r"\s+", "_", cleaned)[:80]
    return f"{cleaned}.pdf" if cleaned else fallback


def _lookup_uploader_names(emails: List[str]) -> dict:
    clean_emails = list({e for e in emails if e})
    if not clean_emails:
        return {}
    return {
        u["email"]: u.get("name", "")
        for u in users_collection.find({"email": {"$in": clean_emails}}, {"email": 1, "name": 1})
        if u.get("email")
    }


def _serialize_paper(doc: dict, uploader_names: Optional[dict] = None) -> dict:
    has_local_pdf = bool(doc.get("file_path") and Path(doc["file_path"]).exists())
    abstract = doc.get("abstract", "")
    authors = doc.get("authors", [])
    if doc.get("source") == "local_whitepaper":
        full_or_abs = doc.get("full_text", "") or abstract
        extracted = extract_abstract_from_text(full_or_abs)
        if extracted:
            abstract = extracted
        extracted_authors = extract_authors_from_text(full_or_abs)
        if extracted_authors:
            authors = extracted_authors

    uploaded_by_email = doc.get("uploaded_by", "")
    uploaded_by_name = (
        doc.get("uploaded_by_name")
        or (uploader_names or {}).get(uploaded_by_email, "")
    )
    return {
        "_id": str(doc["_id"]),
        "external_id": doc.get("external_id", ""),
        "title": doc.get("title", "Untitled"),
        "authors": authors,
        "abstract": abstract,
        "domain": doc.get("domain", "General R&D"),
        "source": doc.get("source", "openalex"),
        "source_type": "reference_paper",
        "year": doc.get("year"),
        "url": doc.get("url", ""),
        "pdf_url": doc.get("pdf_url", ""),
        "has_pdf": has_local_pdf or bool(doc.get("pdf_url")),
        "uploaded_by_name": uploaded_by_name,
        "uploaded_by_email": uploaded_by_email,
        "citation_count": int(doc.get("citation_count") or 0),
        "ingested_at": doc.get("ingested_at", ""),
    }


def _serialize_public_proposal(doc: dict, uploader_names: Optional[dict] = None) -> dict:
    uploaded_at = doc.get("uploaded_at")
    year = uploaded_at.year if isinstance(uploaded_at, datetime) else None
    evaluation = doc.get("evaluation") or {}
    raw_text = doc.get("extracted_text") or ""
    abstract = (
        extract_abstract_from_text(raw_text)
        or evaluation.get("summary")
        or raw_text[:550]
    )
    uploaded_by_email = doc.get("researcher_email", "")
    uploaded_by_name = (uploader_names or {}).get(uploaded_by_email, "")
    paper_authors = extract_authors_from_text(raw_text) or (
        [uploaded_by_name] if uploaded_by_name else ["Approved R&D Proposal"]
    )
    file_path = doc.get("file_path") or ""
    has_pdf = bool(file_path and Path(file_path).exists())
    return {
        "_id": str(doc["_id"]),
        "external_id": f"proposal:{doc['_id']}",
        "title": doc.get("title", "Untitled Proposal"),
        "authors": paper_authors,
        "abstract": abstract,
        "domain": doc.get("domain", "General R&D"),
        "source": "public_proposal",
        "source_type": "proposal",
        "year": year,
        "url": "",
        "pdf_url": "",
        "has_pdf": has_pdf,
        "uploaded_by_name": uploaded_by_name,
        "uploaded_by_email": uploaded_by_email,
        "citation_count": 0,
        "overall_score": evaluation.get("overall_score"),
        "ingested_at": uploaded_at.isoformat() if isinstance(uploaded_at, datetime) else str(uploaded_at or ""),
    }


# ── Browse & Filter R&D Papers (All authenticated users, incl. Common User) ──

@router.get("/papers")
def list_library_papers(
    q: Optional[str] = Query(default=None),
    domain: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    item_type: str = Query(default="all", alias="type"),
    limit: int = Query(default=50, ge=1, le=100),
    skip: int = Query(default=0, ge=0),
    current_user=Depends(get_current_user),
):
    """
    List merged external research/white papers and publicly approved R&D proposals
    for reference by Common Users, Researchers, Reviewers, and Admins.
    """
    seed_default_papers_if_empty()
    backfill_local_whitepaper_abstracts()

    items: List[dict] = []

    if item_type in ("all", "paper") and (not source or source.lower() != "public_proposal"):
        paper_query: dict = {}
        if domain and domain.lower() != "all":
            paper_query["domain"] = {"$regex": domain, "$options": "i"}
        if source and source.lower() != "all":
            paper_query["source"] = source.lower()
        if q and q.strip():
            paper_query["$or"] = [
                {"title": {"$regex": q.strip(), "$options": "i"}},
                {"abstract": {"$regex": q.strip(), "$options": "i"}},
                {"domain": {"$regex": q.strip(), "$options": "i"}},
            ]

        paper_docs = list(
            reference_papers_collection.find(paper_query)
            .sort([("citation_count", -1), ("year", -1), ("_id", -1)])
            .skip(skip)
            .limit(limit)
        )
        uploader_map = _lookup_uploader_names([d.get("uploaded_by", "") for d in paper_docs])
        items.extend(_serialize_paper(doc, uploader_map) for doc in paper_docs)

    if item_type in ("all", "proposal") and (not source or source.lower() in ("all", "public_proposal")):
        prop_query: dict = {
            "$or": [
                {"is_public": True},
                {"human_review.final_recommendation": "accept"},
            ]
        }
        if domain and domain.lower() != "all":
            prop_query["domain"] = {"$regex": domain, "$options": "i"}
        if q and q.strip():
            prop_query["$and"] = [
                {"$or": prop_query.pop("$or")},
                {
                    "$or": [
                        {"title": {"$regex": q.strip(), "$options": "i"}},
                        {"extracted_text": {"$regex": q.strip(), "$options": "i"}},
                    ]
                },
            ]

        prop_docs = list(
            proposals_collection.find(prop_query, {"embedding": 0})
            .sort([("uploaded_at", -1)])
            .limit(limit)
        )
        prop_uploader_map = _lookup_uploader_names([d.get("researcher_email", "") for d in prop_docs])
        items.extend(_serialize_public_proposal(doc, prop_uploader_map) for doc in prop_docs)

    domains = sorted(
        {
            d for d in reference_papers_collection.distinct("domain") if d
        }
        | {
            d
            for d in proposals_collection.distinct(
                "domain",
                {"$or": [{"is_public": True}, {"human_review.final_recommendation": "accept"}]},
            )
            if d
        }
    )

    return {
        "items": items[:limit],
        "total": len(items),
        "domains": domains,
    }


# ── FAISS Semantic Search over R&D Library ────────────────────────────────────

@router.get("/search")
def search_library(
    q: str = Query(..., min_length=2),
    domain: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    include_proposals: bool = Query(default=True),
    top_k: int = Query(default=12, ge=1, le=30),
    current_user=Depends(get_current_user),
):
    """Run FAISS semantic similarity search across merged white papers and public R&D proposals."""
    results = semantic_search_library(
        query=q,
        domain=domain,
        source=source,
        include_public_proposals=include_proposals,
        top_k=top_k,
    )
    return {"query": q, "results": results, "count": len(results)}


# ── Single Paper Detail ───────────────────────────────────────────────────────

@router.get("/papers/{paper_id}")
def get_library_paper(paper_id: str, current_user=Depends(get_current_user)):
    try:
        oid = ObjectId(paper_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid paper ID.")

    paper = reference_papers_collection.find_one({"_id": oid})
    if paper:
        uploader_map = _lookup_uploader_names([paper.get("uploaded_by", "")])
        data = _serialize_paper(paper, uploader_map)
        data["full_text_preview"] = (paper.get("full_text") or "")[:8000]
        return {"paper": data}

    proposal = proposals_collection.find_one(
        {
            "_id": oid,
            "$or": [
                {"is_public": True},
                {"human_review.final_recommendation": "accept"},
            ],
        },
        {"embedding": 0},
    )
    if proposal:
        uploader_map = _lookup_uploader_names([proposal.get("researcher_email", "")])
        data = _serialize_public_proposal(proposal, uploader_map)
        data["full_text_preview"] = (proposal.get("extracted_text") or "")[:8000]
        return {"paper": data}

    raise HTTPException(status_code=404, detail="Paper not found.")


@router.get("/papers/{paper_id}/download")
def download_library_paper_pdf(
    paper_id: str,
    inline: bool = Query(default=False),
    current_user=Depends(get_current_user),
):
    """
    Download or inline-view the PDF for a local white paper or an approved/public R&D proposal.
    """
    try:
        oid = ObjectId(paper_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid paper ID.")

    paper = reference_papers_collection.find_one({"_id": oid})
    if paper:
        file_path_str = paper.get("file_path") or ""
        file_path = Path(file_path_str) if file_path_str else None
        if file_path and file_path.exists() and file_path.is_file():
            return FileResponse(
                path=str(file_path),
                media_type="application/pdf",
                filename=_safe_pdf_name(paper.get("title", ""), fallback=file_path.name),
                content_disposition_type="inline" if inline else "attachment",
            )
        raise HTTPException(
            status_code=404,
            detail="No local PDF stored for this reference paper; use its external link.",
        )

    proposal = proposals_collection.find_one(
        {
            "_id": oid,
            "$or": [
                {"is_public": True},
                {"human_review.final_recommendation": "accept"},
            ],
        },
        {"embedding": 0},
    )
    if not proposal:
        raise HTTPException(status_code=404, detail="Approved paper not found.")

    file_path_str = proposal.get("file_path") or ""
    file_path = Path(file_path_str) if file_path_str else None
    if not file_path or not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="PDF file not found on server for this proposal.")

    return FileResponse(
        path=str(file_path),
        media_type="application/pdf",
        filename=_safe_pdf_name(proposal.get("title", ""), fallback=file_path.name),
        content_disposition_type="inline" if inline else "attachment",
    )


# ── User Bookmarks / Reading List ─────────────────────────────────────────────

class BookmarkPayload(BaseModel):
    title: str
    source_type: str = "reference_paper"
    source: str = "openalex"
    domain: str = ""
    year: Optional[int] = None
    url: str = ""


@router.get("/bookmarks")
def list_bookmarks(current_user=Depends(get_current_user)):
    docs = list(
        bookmarks_collection.find({"user_email": current_user["email"]}).sort("saved_at", -1)
    )
    items = []
    for d in docs:
        d["_id"] = str(d["_id"])
        items.append(d)
    return {"bookmarks": items}


@router.post("/bookmarks/{item_id}")
def add_bookmark(
    item_id: str,
    payload: BookmarkPayload,
    current_user=Depends(get_current_user),
):
    existing = bookmarks_collection.find_one({
        "user_email": current_user["email"],
        "item_id": item_id,
    })
    if existing:
        return {"message": "Already bookmarked.", "item_id": item_id}

    bookmarks_collection.insert_one({
        "user_email": current_user["email"],
        "item_id": item_id,
        "title": payload.title,
        "source_type": payload.source_type,
        "source": payload.source,
        "domain": payload.domain,
        "year": payload.year,
        "url": payload.url,
        "saved_at": datetime.now(timezone.utc).isoformat(),
    })
    return {"message": "Added to reading list.", "item_id": item_id}


@router.delete("/bookmarks/{item_id}")
def remove_bookmark(item_id: str, current_user=Depends(get_current_user)):
    res = bookmarks_collection.delete_one({
        "user_email": current_user["email"],
        "item_id": item_id,
    })
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Bookmark not found.")
    return {"message": "Removed from reading list.", "item_id": item_id}


# ── Corpus & FAISS Stats ──────────────────────────────────────────────────────

@router.get("/stats")
def library_stats(current_user=Depends(get_current_user)):
    seed_default_papers_if_empty()
    backfill_local_whitepaper_abstracts()

    pipeline = [
        {"$group": {"_id": "$source", "count": {"$sum": 1}}},
    ]
    source_counts = {
        (row["_id"] or "unknown"): row["count"]
        for row in reference_papers_collection.aggregate(pipeline)
    }
    public_proposals_count = proposals_collection.count_documents({
        "$or": [{"is_public": True}, {"human_review.final_recommendation": "accept"}]
    })

    return {
        "total_reference_papers": reference_papers_collection.count_documents({}),
        "public_proposals_count": public_proposals_count,
        "sources": source_counts,
        "faiss_papers": papers_faiss.get_stats(),
        "faiss_proposals": proposals_faiss.get_stats(),
    }


# ── Admin: Live Ingestion & FAISS Rebuild ─────────────────────────────────────

class IngestQueryRequest(BaseModel):
    query: str = Field(..., min_length=2)
    domain: Optional[str] = None
    limit: int = Field(default=20, ge=1, le=50)


@router.post("/ingest/openalex")
def ingest_from_openalex(
    data: IngestQueryRequest,
    current_user=Depends(require_role("admin")),
):
    try:
        fetched = fetch_openalex_papers(
            query=data.query,
            domain=data.domain,
            limit=data.limit,
        )
        summary = ingest_papers(fetched)
        return {
            "message": f"Ingested {summary['inserted']} new OpenAlex papers into MongoDB & FAISS.",
            **summary,
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"OpenAlex fetch failed: {exc}")


@router.post("/ingest/arxiv")
def ingest_from_arxiv(
    data: IngestQueryRequest,
    current_user=Depends(require_role("admin")),
):
    try:
        fetched = fetch_arxiv_papers(
            query=data.query,
            domain=data.domain,
            limit=data.limit,
        )
        summary = ingest_papers(fetched)
        return {
            "message": f"Ingested {summary['inserted']} new arXiv papers into MongoDB & FAISS.",
            **summary,
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"arXiv fetch failed: {exc}")


@router.post("/ingest/pdf")
def ingest_whitepaper_pdf(
    title: str = Form(...),
    domain: str = Form(...),
    authors: str = Form(default=""),
    year: Optional[int] = Form(default=None),
    file: UploadFile = File(...),
    current_user=Depends(require_role("admin")),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    author_list = [a.strip() for a in authors.split(",") if a.strip()]
    try:
        paper = ingest_pdf_whitepaper(
            file=file,
            title=title,
            domain=domain,
            authors=author_list,
            year=year,
            uploaded_by=current_user["email"],
        )
        return {
            "message": "White paper PDF ingested and indexed in FAISS.",
            "paper": paper,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/reindex")
def reindex_faiss(current_user=Depends(require_role("admin"))):
    stats = rebuild_all_faiss_indexes()
    return {
        "message": "FAISS vector indexes rebuilt successfully.",
        **stats,
    }


@router.delete("/papers/{paper_id}")
def delete_reference_paper(
    paper_id: str,
    current_user=Depends(require_role("admin")),
):
    try:
        oid = ObjectId(paper_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid paper ID.")

    res = reference_papers_collection.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Reference paper not found.")

    papers_faiss.remove_document(paper_id)
    return {"message": "Reference paper deleted and removed from FAISS."}
