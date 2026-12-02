import shutil
from uuid import uuid4
from pathlib import Path

from app.services.pdf_service import extract_text
from app.services.preprocessing import preprocess_text
from app.services.embedding_service import generate_embedding
from app.services.evaluation_service import evaluate_proposal
from app.services.similarity_service import find_similar_documents, index_proposal_in_faiss
from app.services.format_check_service import check_format

from app.config.database import db
from app.models.proposal import Proposal


BASE_DIR = Path(__file__).resolve().parent.parent.parent

UPLOAD_FOLDER = BASE_DIR / "uploads" / "proposals"

UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

proposal_collection = db["proposals"]


def save_proposal(file, title, domain, researcher_email):

    extension = file.filename.split(".")[-1]

    filename = f"{uuid4()}.{extension}"

    file_path = UPLOAD_FOLDER / filename

    # Save uploaded PDF
    with open(str(file_path), "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Extract text from PDF
    raw_text = extract_text(str(file_path))

    # Run format/structure check on raw text (before preprocessing)
    format_check = check_format(raw_text)

    # Preprocess extracted text
    clean_text = preprocess_text(raw_text)

    # Generate Sentence-BERT embedding (retained for legacy document record)
    embedding = generate_embedding(clean_text)

    # Chunked FAISS similarity search across internal proposals + merged white papers
    sim_output = find_similar_documents(
        query_text=clean_text,
        title=title,
        domain=domain,
        top_k_proposals=5,
        top_k_papers=5,
    )
    similarity_results = sim_output["combined_matches"][:8]

    # Generate Gemini AI evaluation
    evaluation = evaluate_proposal(clean_text)

    # Create proposal object
    proposal = Proposal(
        title=title,
        domain=domain,
        filename=filename,
        file_path=str(file_path),
        researcher_email=researcher_email,
        extracted_text=clean_text
    )

    # Convert proposal to dictionary
    proposal_data = proposal.to_dict()

    # Public visibility defaults to False; admin or accepted status exposes to library
    proposal_data["is_public"] = False

    # Add AI evaluation
    proposal_data["evaluation"] = evaluation

    # Add Sentence-BERT embedding
    proposal_data["embedding"] = embedding

    # Add similarity results (combined + separate internal/literature views)
    proposal_data["similarity"] = similarity_results
    proposal_data["internal_similarity"] = sim_output["internal_matches"]
    proposal_data["literature_similarity"] = sim_output["literature_matches"]
    proposal_data["similarity_score"] = sim_output["highest_score"]

    # Add format/structure check result
    proposal_data["format_check"] = format_check

    # Store proposal in MongoDB
    result = proposal_collection.insert_one(proposal_data)

    proposal_data["_id"] = str(result.inserted_id)

    # Index newly uploaded proposal chunks into FAISS immediately
    index_proposal_in_faiss(proposal_data)

    return proposal_data