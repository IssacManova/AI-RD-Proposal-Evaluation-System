import re
from datetime import datetime
from pathlib import Path
from bson import ObjectId
from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    HTTPException,
    Depends,
    Query,
)
from fastapi.responses import FileResponse

from pydantic import BaseModel
from app.dependencies.auth import require_role, get_current_user
from app.ml.faiss import proposals_faiss
from app.services.proposal_service import save_proposal
from app.services.evaluation_service import evaluate_proposal
from app.services.similarity_service import find_similar_documents
from app.config.database import db

router = APIRouter(prefix="/proposal", tags=["Proposal"])

proposal_collection = db["proposals"]


def serialize_proposal(p: dict) -> dict:
    """Convert MongoDB document to JSON-safe dict."""
    p["_id"] = str(p["_id"])
    # Ensure uploaded_at is ISO string format
    uploaded_at = p.get("uploaded_at")
    if isinstance(uploaded_at, datetime):
        p["uploaded_at"] = uploaded_at.isoformat()
    elif not uploaded_at:
        p["uploaded_at"] = datetime.utcnow().isoformat()
    # Remove the raw embedding vector (large + not needed in UI)
    p.pop("embedding", None)
    return p


# ── Upload ────────────────────────────────────────────────────────────────────

@router.post("/upload")
def upload_proposal(
    title: str = Form(...),
    domain: str = Form(...),
    file: UploadFile = File(...),
    current_user=Depends(require_role("researcher"))
):
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    proposal = save_proposal(
        file=file,
        title=title,
        domain=domain,
        researcher_email=current_user["email"],
    )

    return {
        "message": "Proposal uploaded successfully.",
        "proposal": proposal,
    }


# ── Get all proposals (admin + reviewer) ─────────────────────────────────────

@router.get("/all")
def get_all_proposals(current_user=Depends(get_current_user)):
    if current_user["role"] not in ("admin", "reviewer"):
        raise HTTPException(status_code=403, detail="Access Denied")

    proposals = list(
        proposal_collection.find({}, {"embedding": 0}).sort(
            [("uploaded_at", -1), ("_id", -1)]
        )
    )
    return {"proposals": [serialize_proposal(p) for p in proposals]}


# ── Get researcher's own proposals ────────────────────────────────────────────

@router.get("/my-proposals")
def get_my_proposals(current_user=Depends(require_role("researcher"))):
    proposals = list(
        proposal_collection.find(
            {"researcher_email": current_user["email"]},
            {"embedding": 0}
        ).sort([("uploaded_at", -1), ("_id", -1)])
    )
    return {"proposals": [serialize_proposal(p) for p in proposals]}


# ── Re-evaluate AI for single proposal ────────────────────────────────────────

@router.post("/{proposal_id}/evaluate")
def evaluate_single_proposal(proposal_id: str, current_user=Depends(get_current_user)):
    if current_user["role"] == "common_user":
        raise HTTPException(status_code=403, detail="Access Denied")
    try:
        obj_id = ObjectId(proposal_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid proposal ID.")

    proposal = proposal_collection.find_one({"_id": obj_id})
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    if (
        current_user["role"] == "researcher"
        and proposal.get("researcher_email") != current_user["email"]
    ):
        raise HTTPException(status_code=403, detail="Access Denied")

    extracted_text = proposal.get("extracted_text", "")
    if not extracted_text:
        raise HTTPException(status_code=400, detail="No extracted text found in proposal.")

    evaluation = evaluate_proposal(extracted_text)

    proposal_collection.update_one(
        {"_id": obj_id},
        {"$set": {"evaluation": evaluation}}
    )

    updated = proposal_collection.find_one({"_id": obj_id}, {"embedding": 0})
    return {
        "message": "Proposal re-evaluated successfully.",
        "proposal": serialize_proposal(updated)
    }


# ── Recalculate FAISS similarity for a single proposal ───────────────────────

@router.post("/{proposal_id}/recalculate-similarity")
def recalculate_similarity(proposal_id: str, current_user=Depends(get_current_user)):
    if current_user["role"] == "common_user":
        raise HTTPException(status_code=403, detail="Access Denied")
    try:
        obj_id = ObjectId(proposal_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid proposal ID.")

    proposal = proposal_collection.find_one({"_id": obj_id})
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    if (
        current_user["role"] == "researcher"
        and proposal.get("researcher_email") != current_user["email"]
    ):
        raise HTTPException(status_code=403, detail="Access Denied")

    extracted_text = proposal.get("extracted_text", "")
    if not extracted_text:
        raise HTTPException(status_code=400, detail="No extracted text found in proposal.")

    sim_output = find_similar_documents(
        query_text=extracted_text,
        title=proposal.get("title", ""),
        domain=proposal.get("domain", ""),
        exclude_doc_id=proposal_id,
        top_k_proposals=5,
        top_k_papers=5,
    )

    proposal_collection.update_one(
        {"_id": obj_id},
        {
            "$set": {
                "similarity": sim_output["combined_matches"][:8],
                "internal_similarity": sim_output["internal_matches"],
                "literature_similarity": sim_output["literature_matches"],
                "similarity_score": sim_output["highest_score"],
            }
        },
    )

    updated = proposal_collection.find_one({"_id": obj_id}, {"embedding": 0})
    return {
        "message": "FAISS similarity recalculated successfully.",
        "proposal": serialize_proposal(updated),
    }


# ── Toggle public visibility for Common User Library ─────────────────────────

class VisibilityRequest(BaseModel):
    is_public: bool


@router.patch("/{proposal_id}/visibility")
def update_proposal_visibility(
    proposal_id: str,
    data: VisibilityRequest,
    current_user=Depends(get_current_user),
):
    if current_user["role"] not in ("admin", "researcher"):
        raise HTTPException(status_code=403, detail="Access Denied")
    try:
        obj_id = ObjectId(proposal_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid proposal ID.")

    proposal = proposal_collection.find_one({"_id": obj_id})
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    if (
        current_user["role"] == "researcher"
        and proposal.get("researcher_email") != current_user["email"]
    ):
        raise HTTPException(status_code=403, detail="Access Denied")

    proposal_collection.update_one({"_id": obj_id}, {"$set": {"is_public": data.is_public}})
    return {"message": "Visibility updated.", "is_public": data.is_public}


# ── Download / View original proposal PDF ────────────────────────────────────

def _safe_pdf_filename(title: str, fallback: str = "proposal.pdf") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_\- ]+", "", (title or "")).strip()
    cleaned = re.sub(r"\s+", "_", cleaned)[:80]
    return f"{cleaned}.pdf" if cleaned else fallback


@router.get("/{proposal_id}/download")
def download_proposal_pdf(
    proposal_id: str,
    inline: bool = Query(default=False),
    current_user=Depends(get_current_user),
):
    """
    Download or inline-view the original uploaded PDF for a proposal.
    Accessible to reviewers, admins, the owning researcher, and common_user
    (only if the proposal is public or accepted).
    """
    try:
        obj_id = ObjectId(proposal_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid proposal ID.")

    proposal = proposal_collection.find_one({"_id": obj_id}, {"embedding": 0})
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    role = current_user.get("role")
    if role == "researcher" and proposal.get("researcher_email") != current_user.get("email"):
        raise HTTPException(status_code=403, detail="Access Denied")
    elif role == "common_user":
        is_accepted = (proposal.get("human_review") or {}).get("final_recommendation") == "accept"
        if not (proposal.get("is_public") is True or is_accepted):
            raise HTTPException(status_code=403, detail="Access Denied")
    elif role not in ("reviewer", "admin", "researcher", "common_user"):
        raise HTTPException(status_code=403, detail="Access Denied")

    file_path_str = proposal.get("file_path")
    if not file_path_str:
        raise HTTPException(status_code=404, detail="No PDF file attached to this proposal.")

    file_path = Path(file_path_str)
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Uploaded PDF file not found on server.")

    filename = _safe_pdf_filename(proposal.get("title", ""), fallback=file_path.name)
    return FileResponse(
        path=str(file_path),
        media_type="application/pdf",
        filename=filename,
        content_disposition_type="inline" if inline else "attachment",
    )


# ── Get single proposal by ID ─────────────────────────────────────────────────

@router.get("/{proposal_id}")
def get_proposal(proposal_id: str, current_user=Depends(get_current_user)):
    try:
        obj_id = ObjectId(proposal_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid proposal ID.")

    proposal = proposal_collection.find_one({"_id": obj_id}, {"embedding": 0})

    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    # Researchers can only access their own proposals
    if (
        current_user["role"] == "researcher"
        and proposal.get("researcher_email") != current_user["email"]
    ):
        raise HTTPException(status_code=403, detail="Access Denied")

    # Common users can only view public/accepted proposals (sanitized)
    if current_user["role"] == "common_user":
        is_accepted = (proposal.get("human_review") or {}).get("final_recommendation") == "accept"
        if not (proposal.get("is_public") is True or is_accepted):
            raise HTTPException(status_code=403, detail="Access Denied")
        serialized = serialize_proposal(proposal)
        serialized["researcher_email"] = "Published Author"
        serialized["file_path"] = ""
        if isinstance(serialized.get("human_review"), dict):
            serialized["human_review"]["reviewer_email"] = "Peer Review Panel"
        return {"proposal": serialized}

    return {"proposal": serialize_proposal(proposal)}


# ── Delete proposal (admin only) ──────────────────────────────────────────────

@router.delete("/{proposal_id}")
def delete_proposal(proposal_id: str, current_user=Depends(require_role("admin"))):
    try:
        obj_id = ObjectId(proposal_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid proposal ID.")

    proposal = proposal_collection.find_one({"_id": obj_id})
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")

    # Remove physical PDF file if present
    file_path = proposal.get("file_path")
    if file_path:
        try:
            p_path = Path(file_path)
            if p_path.exists():
                p_path.unlink()
        except Exception:
            pass

    proposal_collection.delete_one({"_id": obj_id})
    proposals_faiss.remove_document(proposal_id)
    return {"message": "Proposal deleted successfully."}