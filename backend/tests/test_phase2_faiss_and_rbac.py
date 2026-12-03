import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np

# Ensure backend package is importable and prevent live MongoDB connection during unit tests
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("APP_NAME", "AI-RD-Test")
os.environ.setdefault("APP_VERSION", "2.0.0")
os.environ.setdefault("DEBUG", "True")
os.environ.setdefault("HOST", "127.0.0.1")
os.environ.setdefault("PORT", "8000")
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ.setdefault("DATABASE_NAME", "ai_rd_test")
os.environ.setdefault("JWT_SECRET_KEY", "test_secret_key_for_unit_tests_only")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "60")

# Patch pymongo.MongoClient before importing app modules so tests run cleanly offline
_mock_mongo_client = MagicMock()
_mock_db = MagicMock()
_mock_mongo_client.__getitem__.return_value = _mock_db
patch("pymongo.MongoClient", return_value=_mock_mongo_client).start()

from fastapi.testclient import TestClient

from app.dependencies.auth import get_current_user, require_role, require_roles
from app.main import app
from app.ml.faiss import FAISSVectorStore
from app.models.user import User
from app.schemas.user import UserRegister
from app.services.embedding_service import chunk_text
from app.services.paper_ingestion_service import reconstruct_openalex_abstract
from app.services.preprocessing import extract_abstract_from_text, extract_authors_from_text
from app.services.similarity_service import _aggregate_chunk_hits, _extract_keywords


class TestFAISSVectorStore(unittest.TestCase):
    def test_add_search_remove_and_persist(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = FAISSVectorStore("test_store", dimension=4, storage_dir=Path(tmpdir))

            v1 = np.array([[1.0, 0.0, 0.0, 0.0], [0.8, 0.6, 0.0, 0.0]], dtype=np.float32)
            v2 = np.array([[0.0, 1.0, 0.0, 0.0]], dtype=np.float32)

            added1 = store.add_document_chunks(
                doc_id="doc-1",
                chunks=["neural transformer attention mechanism", "cosine vector search"],
                embeddings=v1,
                doc_metadata={"title": "Doc One", "source": "arxiv", "source_type": "reference_paper"},
            )
            added2 = store.add_document_chunks(
                doc_id="doc-2",
                chunks=["blockchain supply chain provenance"],
                embeddings=v2,
                doc_metadata={"title": "Doc Two", "source": "openalex", "source_type": "reference_paper"},
            )
            self.assertEqual(added1, 2)
            self.assertEqual(added2, 1)

            q = np.array([[1.0, 0.0, 0.0, 0.0]], dtype=np.float32)
            hits = store.search(q, top_k=3)
            self.assertGreaterEqual(len(hits), 2)
            self.assertEqual(hits[0]["doc_id"], "doc-1")
            self.assertAlmostEqual(hits[0]["chunk_score"], 1.0, places=4)

            reloaded = FAISSVectorStore("test_store", dimension=4, storage_dir=Path(tmpdir))
            stats = reloaded.get_stats()
            self.assertEqual(stats["total_chunks"], 3)
            self.assertEqual(stats["total_documents"], 2)

            removed = reloaded.remove_document("doc-1")
            self.assertEqual(removed, 2)
            self.assertEqual(reloaded.get_stats()["total_documents"], 1)
            self.assertEqual(reloaded.get_stats()["total_chunks"], 1)


class TestTextAndAggregationHelpers(unittest.TestCase):
    def test_chunk_text_overlap_and_limit(self):
        words = [f"word{i}" for i in range(450)]
        chunks = chunk_text(" ".join(words), chunk_words=180, overlap_words=40, max_chunks=5)
        self.assertGreaterEqual(len(chunks), 3)
        self.assertLessEqual(len(chunks), 5)
        self.assertEqual(chunk_text(""), [])

    def test_reconstruct_openalex_abstract(self):
        inv = {"Semantic": [0], "vector": [1, 4], "search": [2], "uses": [3], "embeddings.": [5]}
        self.assertEqual(
            reconstruct_openalex_abstract(inv),
            "Semantic vector search uses vector embeddings.",
        )
        self.assertEqual(reconstruct_openalex_abstract(None), "")

    def test_extract_abstract_from_text_strips_author_header(self):
        sample = (
            "AI-BASED RESEARCH PROPOSAL EVALUATION SYSTEM 1. Dr. M. Udhayamoorthi "
            "(Corresponding Author) Department of Computer Science Engineering, Email ID: test.edu.in "
            "2. Mr. Issac Manova M, Department of CSE "
            "ABSTRACT: The proposed system is an intelligent human in the loop system that goes beyond "
            "simple keywords to evaluate research proposals accurately. "
            "Index Terms- Sentence-BERT, FAISS, Gemini AI. "
            "I. INTRODUCTION Evaluating research proposals manually is slow."
        )
        extracted = extract_abstract_from_text(sample)
        self.assertTrue(extracted.startswith("The proposed system is an intelligent"))
        self.assertIn("beyond simple keywords", extracted)
        self.assertNotIn("Udhayamoorthi", extracted)
        self.assertNotIn("Index Terms", extracted)
        self.assertNotIn("INTRODUCTION", extracted)

    def test_extract_authors_from_text_numbered_ieee_header(self):
        sample = (
            "AI-BASED RESEARCH PROPOSAL EVALUATION SYSTEM 1. Dr. M. Udhayamoorthi "
            "(Corresponding Author) Department of Computer Science Engineering, Sri Krishna College of Technology, "
            "Email id : udaya.manasugmail.com 2. Mr. Issac Manova M, Department of Computer Science Engineering, "
            "Email ID: 727823tucs115skct.edu.in 3. Mr. Karan V S J, Department of Computer Science Engineering, "
            "4. Mr. Praveen Kumar M, Department of Computer Science Engineering "
            "ABSTRACT: The proposed system is an intelligent evaluation platform."
        )
        authors = extract_authors_from_text(sample)
        self.assertEqual(
            authors,
            [
                "Dr. M. Udhayamoorthi",
                "Mr. Issac Manova M",
                "Mr. Karan V S J",
                "Mr. Praveen Kumar M",
            ],
        )


class TestEvaluationFallback(unittest.TestCase):
    def test_evaluate_proposal_falls_back_on_429(self):
        from app.services import evaluation_service

        calls = []

        def fake_model_factory(name):
            m = MagicMock()

            def fake_generate(prompt, request_options=None):
                calls.append(name)
                if len(calls) == 1:
                    raise RuntimeError("429 Quota exceeded for model")
                resp = MagicMock()
                resp.text = (
                    '{"summary":"Good proposal","novelty_score":8,"methodology_score":8,'
                    '"feasibility_score":7,"clarity_score":9,'
                    '"strengths":["Clear"],"weaknesses":["None"],"suggestions":["Expand"],'
                    '"overall_recommendation":"accept"}'
                )
                return resp

            m.generate_content.side_effect = fake_generate
            return m

        with patch.object(evaluation_service, "_get_active_api_key", return_value="fake-key"), \
             patch.object(evaluation_service.genai, "configure"), \
             patch.object(evaluation_service.genai, "GenerativeModel", side_effect=fake_model_factory):
            result = evaluation_service.evaluate_proposal("Sample proposal text")

        self.assertNotIn("error", result)
        self.assertEqual(result["overall_score"], 8.0)
        self.assertEqual(len(calls), 2)

    def test_aggregate_chunk_hits_ranks_and_excludes(self):
        hits = [
            {
                "doc_id": "self-doc",
                "title": "Self",
                "snippet": "transformer attention vector",
                "chunk_score": 0.99,
                "domain": "AI",
                "source": "internal_proposal",
                "source_type": "proposal",
            },
            {
                "doc_id": "paper-a",
                "title": "Transformer Vector Retrieval",
                "snippet": "dense retrieval using transformer vector embeddings",
                "chunk_score": 0.91,
                "domain": "Artificial Intelligence",
                "source": "arxiv",
                "source_type": "reference_paper",
                "year": 2023,
                "url": "https://arxiv.org/abs/2301.00001",
            },
            {
                "doc_id": "paper-a",
                "title": "Transformer Vector Retrieval",
                "snippet": "faiss cosine index evaluation",
                "chunk_score": 0.85,
                "domain": "Artificial Intelligence",
                "source": "arxiv",
                "source_type": "reference_paper",
            },
            {
                "doc_id": "paper-b",
                "title": "Unrelated Topic",
                "snippet": "agriculture soil sensor",
                "chunk_score": 0.40,
                "domain": "IoT",
                "source": "openalex",
                "source_type": "reference_paper",
            },
        ]
        kw = _extract_keywords("transformer vector retrieval embeddings")
        ranked = _aggregate_chunk_hits(
            hits,
            query_keywords=kw,
            query_domain="Artificial Intelligence",
            exclude_doc_id="self-doc",
            top_k=5,
        )
        self.assertEqual(len(ranked), 2)
        self.assertEqual(ranked[0]["_id"], "paper-a")
        self.assertGreater(ranked[0]["similarity_score"], ranked[1]["similarity_score"])


class TestCommonUserRBACAndRoutes(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_require_role_and_require_roles(self):
        from fastapi import HTTPException

        common_user = {"email": "reader@example.com", "role": "common_user"}
        admin_user = {"email": "admin@example.com", "role": "admin"}

        admin_fn = require_role("admin")
        with self.assertRaises(HTTPException) as ctx:
            admin_fn(user=common_user)
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertEqual(admin_fn(user=admin_user)["role"], "admin")

        multi_fn = require_roles("common_user", "researcher")
        self.assertEqual(multi_fn(user=common_user)["role"], "common_user")

    def test_user_models_accept_common_user(self):
        u = User(name="Reader", email="reader@example.com", password="secret", role="common_user")
        reg = UserRegister(name="Reader", email="reader@example.com", password="secret", role="common_user")
        self.assertEqual(u.role, "common_user")
        self.assertEqual(reg.role, "common_user")

    def test_common_user_blocked_from_admin_and_internal_proposal_endpoints(self):
        app.dependency_overrides[get_current_user] = lambda: {
            "email": "reader@example.com",
            "role": "common_user",
        }
        self.assertEqual(self.client.get("/proposal/all").status_code, 403)
        self.assertEqual(self.client.get("/users/").status_code, 403)
        self.assertEqual(self.client.post("/library/reindex").status_code, 403)
        self.assertEqual(
            self.client.post("/library/ingest/openalex", json={"query": "ai"}).status_code,
            403,
        )

    def test_common_user_cannot_view_private_proposal_but_can_view_public(self):
        from bson import ObjectId

        oid = ObjectId()
        app.dependency_overrides[get_current_user] = lambda: {
            "email": "reader@example.com",
            "role": "common_user",
        }

        with patch("app.routes.proposal.proposal_collection") as mock_coll:
            mock_coll.find_one.return_value = {
                "_id": oid,
                "title": "Private Proposal",
                "researcher_email": "secret@uni.edu",
                "file_path": "/tmp/secret.pdf",
                "is_public": False,
                "human_review": {"final_recommendation": "revise", "reviewer_email": "rev@uni.edu"},
            }
            resp_private = self.client.get(f"/proposal/{oid}")
            self.assertEqual(resp_private.status_code, 403)

            mock_coll.find_one.return_value = {
                "_id": oid,
                "title": "Public Accepted Proposal",
                "researcher_email": "secret@uni.edu",
                "file_path": "/tmp/public.pdf",
                "is_public": True,
                "human_review": {"final_recommendation": "accept", "reviewer_email": "rev@uni.edu"},
            }
            resp_public = self.client.get(f"/proposal/{oid}")
            self.assertEqual(resp_public.status_code, 200)
            prop = resp_public.json()["proposal"]
            self.assertEqual(prop["researcher_email"], "Published Author")
            self.assertEqual(prop["human_review"]["reviewer_email"], "Peer Review Panel")

    def test_reviewer_and_common_user_pdf_download_access_control(self):
        from bson import ObjectId

        oid = ObjectId()
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = Path(tmpdir) / "sample_proposal.pdf"
            pdf_path.write_bytes(b"%PDF-1.4\n%test\n")

            # 1) Reviewer can download any uploaded proposal PDF
            app.dependency_overrides[get_current_user] = lambda: {
                "email": "reviewer@uni.edu",
                "role": "reviewer",
            }
            with patch("app.routes.proposal.proposal_collection") as mock_coll:
                mock_coll.find_one.return_value = {
                    "_id": oid,
                    "title": "Sample R&D Proposal",
                    "researcher_email": "author@uni.edu",
                    "file_path": str(pdf_path),
                    "is_public": False,
                }
                resp_rev = self.client.get(f"/proposal/{oid}/download")
                self.assertEqual(resp_rev.status_code, 200)
                self.assertEqual(resp_rev.headers["content-type"], "application/pdf")
                self.assertTrue(resp_rev.content.startswith(b"%PDF-1.4"))

            # 2) Common user blocked from private proposal PDF, allowed on approved library paper PDF
            app.dependency_overrides[get_current_user] = lambda: {
                "email": "reader@example.com",
                "role": "common_user",
            }
            with patch("app.routes.proposal.proposal_collection") as mock_coll:
                mock_coll.find_one.return_value = {
                    "_id": oid,
                    "title": "Private Proposal",
                    "researcher_email": "author@uni.edu",
                    "file_path": str(pdf_path),
                    "is_public": False,
                }
                self.assertEqual(self.client.get(f"/proposal/{oid}/download").status_code, 403)

            with patch("app.routes.library.reference_papers_collection") as mock_ref, \
                 patch("app.routes.library.proposals_collection") as mock_props:
                mock_ref.find_one.return_value = None
                mock_props.find_one.return_value = {
                    "_id": oid,
                    "title": "Approved Public Proposal",
                    "file_path": str(pdf_path),
                    "is_public": True,
                }
                resp_lib = self.client.get(f"/library/papers/{oid}/download?inline=true")
                self.assertEqual(resp_lib.status_code, 200)
                self.assertEqual(resp_lib.headers["content-type"], "application/pdf")
                self.assertIn("inline", resp_lib.headers.get("content-disposition", ""))


if __name__ == "__main__":
    unittest.main()
