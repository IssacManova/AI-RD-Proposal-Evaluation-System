<div align="center">

# 🤖 AI-Based Research Proposal Evaluation & R&D Discovery System

<p align="center">
  <strong>An Intelligent Human-in-the-Loop Decision Support &amp; Semantic Literature Platform for Research Proposals</strong>
</p>

<p align="center">
  <a href="#-key-features">Key Features</a> •
  <a href="#-system-architecture">Architecture</a> •
  <a href="#-tech-stack">Tech Stack</a> •
  <a href="#-role-based-workflows">User Roles</a> •
  <a href="#-directory-structure">Directory Structure</a> •
  <a href="#-installation--getting-started">Getting Started</a> •
  <a href="#-api-endpoint-reference">API Reference</a>
</p>

---

<!-- BADGES SECTION -->
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.139+-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.8+-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-5+-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/Tailwind_CSS-3.4+-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)
<br/>
![IEEE Standard](https://img.shields.io/badge/IEEE-Standard_Validation-00629B?style=for-the-badge&logo=ieee&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-Atlas-47A248?style=for-the-badge&logo=mongodb&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Google_Gemini-Multi--Model_LLM-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-Sentence--BERT-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)
![FAISS](https://img.shields.io/badge/FAISS-Chunked_Vector_Search-00599C?style=for-the-badge&logo=facebook&logoColor=white)
![OpenAlex & arXiv](https://img.shields.io/badge/OpenAlex_%26_arXiv-Merged_Corpus-1E293B?style=for-the-badge)

---

</div>

## 📖 Project Overview

Evaluating academic and industrial research proposals is traditionally a manual, time-intensive process requiring extensive domain expertise. As submission volumes grow, peer reviewers and funding committees face bottlenecks in assessing novelty, methodological rigor, feasibility, IEEE structural compliance, and overlap with existing literature.

The **AI-Based Research Proposal Evaluation & R&D Discovery System** solves this by serving as an end-to-end **Human-in-the-Loop Decision Support & Semantic Paper Discovery Platform**. In Phase 2, the system pairs **chunked Sentence-BERT + persistent FAISS vector indexes** with a merged corpus of **OpenAlex**, **arXiv**, and **local white-paper PDFs**, adds a **4th Role-Based Access tier (`common_user`)** with a searchable **R&D Reference Library**, and provides resilient multi-model **Google Gemini** evaluation with one-click retry.

> [!IMPORTANT]  
> **Human-in-the-Loop Philosophy**: This platform assists and empowers reviewers and administrators. It does **not** replace expert human judgment or make autonomous funding decisions.

---

## 🔥 Key Features

- 📄 **Automated PDF Parsing, Author & Abstract Extraction**: Uses PyMuPDF (`fitz`) and text preprocessing (`preprocessing.py`) to extract full text, automatically isolate clean `Abstract` sections (stripping leading author/affiliation/email headers), and parse author lists from paper headers.
- 📘 **IEEE Standard Format Validation**: Validates uploaded PDF proposals against 8 required IEEE sections (Abstract, Index Terms/Keywords, Introduction, Problem Statement, Literature Review, Methodology, Expected Outcomes, and References/in-text citations).
- 🧬 **Chunked Sentence-BERT + Persistent FAISS Vector Search**:
  - Splits long documents into overlapping 180-word chunks (`all-MiniLM-L6-v2`, 384 dimensions) so semantic meaning is preserved beyond single-vector token limits.
  - Maintains two persistent disk-backed `faiss.IndexFlatIP` cosine indexes (`proposals_index.faiss` and `papers_index.faiss` in `backend/models_saved/`).
  - Combines chunk-level semantic similarity with keyword overlap and domain boosting to compare new submissions against **both** previously submitted proposals **and** published white papers.
- 📚 **Merged OpenAlex, arXiv & White-Paper Knowledge Base**:
  - Pre-seeded with a multi-domain baseline corpus (`dataset/seed_papers.json`) covering AI/ML, Healthcare, Cybersecurity, IoT, Blockchain, Quantum Computing, Energy, and Cloud.
  - Admins can import live papers from **OpenAlex** and **arXiv** APIs, upload custom **White Paper PDFs**, and rebuild FAISS indexes directly from `/admin/knowledge-base` or `backend/seed_papers.py`.
- 🔎 **R&D Reference Library & Common User Portal (`/library`)**:
  - Semantic search powered by FAISS across OpenAlex/arXiv papers, uploaded white papers, and publicly approved R&D proposals.
  - Full paper reading modal with clean abstract, extracted paper authors, **Uploaded By** name/email attribution, full content preview, one-click IEEE & BibTeX citation copy, personal **Saved Papers** reading list (`/library/bookmarks`), and PDF view/download controls.
- 💡 **Resilient Multi-Model Google Gemini Evaluator**:
  - Generates structured multi-criteria scorecards (Novelty, Methodology, Feasibility, Clarity, Strengths, Weaknesses, Suggestions, and Recommendation).
  - Reloads `GEMINI_API_KEY` dynamically from `backend/.env`, falls back across 5 active Flash / Flash-Lite models (`gemini-3.5-flash` → `gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `gemini-2.5-flash` → `gemini-2.5-flash-lite`) with 25-second timeouts on `429` quota errors, and provides an **Evaluate Again** button across all failure views.
- 📥 **Authenticated PDF Paper Access & Evaluation Reports**: Reviewers, Researchers, Admins, and Common Users (for approved/public papers) can view or download original PDFs via JWT-protected endpoints alongside client-side PDF evaluation reports (`generateReport.ts`).
- 👥 **4-Role Access Control (RBAC)**: Custom dashboards and strict backend guards for **Researchers**, **Reviewers**, **Common Users**, and **Administrators** across 28 standardized R&D domains.
- 🔔 **Real-Time Researcher Review Notifications**: Notifies researchers in the navbar bell popover as soon as expert reviewers submit evaluations.

---

## 🏗️ System Architecture

```text
[ Researcher ] ──► Upload PDF Proposal       [ Admin ] ──► Ingest OpenAlex / arXiv / White Paper PDFs
                        │                                                 │
                        ▼                                                 ▼
        ┌─────────────────────────────────────────────────────────────────────────┐
        │                      FastAPI Backend Processing                         │
        └─────────────────────────────────────────────────────────────────────────┘
                        │                                                 │
         ┌──────────────┼──────────────────────┐                          ▼
         ▼              ▼                      ▼                [ Reference Corpus ]
 [ PyMuPDF & NLP ] [ IEEE Validator ] [ Chunked Sentence-BERT ]   MongoDB + FAISS
 Text, Authors &   8-Section Check    384-d Overlapping Chunks    (papers_index.faiss)
 Clean Abstract         │                      │                          │
         │              │                      └──────────┬───────────────┘
         ▼              │                                 ▼
[ Multi-Model Gemini ]  │                      [ Dual FAISS IndexFlatIP ]
 Fallback + Retry       │                      Internal + Literature Match
         │              │                                 │
         └──────────────┴────────────────┬────────────────┘
                                         ▼
                                [ MongoDB Atlas ]
                Proposals, Reference Papers, Bookmarks, Users & Notifications
                                         │
                                         ▼
        ┌─────────────────────────────────────────────────────────────────────────┐
        │               Role-Based React + TypeScript Frontend                    │
        │  ( Researcher | Reviewer | Common User Library | Admin + KnowledgeBase ) │
        └─────────────────────────────────────────────────────────────────────────┘
```

---

## 🛠️ Tech Stack

### Backend Framework & AI Engine
| Technology | Role |
| :--- | :--- |
| **Python 3.11+** | Core Backend Programming Language |
| **FastAPI 0.139+** | Asynchronous REST API Framework |
| **Google Gemini API** | Multi-Model LLM Evaluation with Fallback & Retry |
| **Sentence-Transformers** | `all-MiniLM-L6-v2` (384-d) Chunked Semantic Embeddings |
| **FAISS (`faiss-cpu`)** | Persistent `IndexFlatIP` Cosine Vector Indexes (`proposals` & `papers`) |
| **OpenAlex & arXiv APIs** | External Multi-Domain Research & White Paper Corpus Ingestion |
| **PyMuPDF (`fitz`)** | PDF Parsing, Text, Author & Abstract Extraction |
| **IEEE Standard Engine** | Rule-Based 8-Section & Citation Compliance Validator |
| **MongoDB Atlas (`pymongo`)** | Storage for Proposals, Reference Papers, Bookmarks, Users & Notifications |
| **Passlib & Python-Jose** | Bcrypt Password Hashing & JWT Bearer Authentication |

### Frontend Application
| Technology | Role |
| :--- | :--- |
| **React 19 + TypeScript** | Type-safe Component-based UI |
| **Vite 5+** | Frontend Build Tooling & HMR |
| **Tailwind CSS 3.4+** | Responsive Styling System |
| **Recharts** | Analytics & Similarity Visualizations |
| **Lucide React** | Consistent Iconography |
| **React Hot Toast** | Real-Time Toast Notifications |
| **Axios** | HTTP Client with 60s Timeout & JWT Interceptors |

---

## 👥 Role-Based Workflows

### 🔬 1. Researcher (`/researcher`)
- **Upload Proposal**: Submit PDFs across 28 standardized R&D domains (including AI, ML, NLP, Computer Vision, Blockchain, Quantum Computing, Cybersecurity, Healthcare AI, IoT, Cloud, Renewable Energy, FinTech, and more).
- **IEEE Format & Similarity Insights**: Inspect section-level compliance alongside combined FAISS similarity matches (internal proposals + external literature).
- **Evaluate Again & Downloads**: Retry failed Gemini evaluations in one click, view/download original proposal PDFs, export full evaluation reports, and explore `/library`.

### 🧑‍⚖️ 2. Reviewer (`/reviewer`)
- **Proposals for Review**: Filter AI-evaluated proposals by status and domain (`All Domains` synchronized across all roles).
- **Original PDF Access**: View inline or download the researcher's submitted PDF directly from the review screen or table.
- **Human Assessment**: Review AI scores, similarity matches, and IEEE validation before submitting expert scores, qualitative comments, and final decisions.

### 📚 3. Common User (`/library`)
- **Semantic R&D Discovery**: Search merged OpenAlex/arXiv white papers, uploaded white-paper PDFs, and publicly approved R&D proposals using FAISS semantic search.
- **Paper Reading & Citations**: Read clean extracted abstracts, paper authors, uploader attribution, and full content previews; copy IEEE or BibTeX citations; view/download PDFs; and save items to **Saved Papers** (`/library/bookmarks`).
- **Privacy Guard**: Blocked from private, pending, or unapproved internal proposals and admin/evaluation endpoints.

### 👨‍💼 4. Administrator (`/admin`)
- **Analytics & Proposal Management**: Monitor AI/human review metrics, toggle public visibility (`Publish to Library`), recalculate FAISS similarity on existing proposals, and delete proposals/users.
- **User Management**: Filter and manage accounts across all 4 roles (`researcher`, `reviewer`, `common_user`, `admin`).
- **FAISS Knowledge Base (`/admin/knowledge-base`)**: Inspect FAISS vector/chunk counts, ingest papers live from OpenAlex or arXiv, upload local white-paper PDFs, and rebuild FAISS indexes.

---

## 📁 Directory Structure

```text
AI-RD-Evaluation-System/
├── backend/
│   ├── app/
│   │   ├── config/               # MongoDB Atlas collections & Pydantic settings
│   │   ├── dependencies/         # JWT auth guards (require_role, require_roles)
│   │   ├── ml/                   # Persistent FAISSVectorStore (faiss.py)
│   │   ├── models/               # User & Proposal models
│   │   ├── routes/               # auth, proposal, evaluation, library, users, notification
│   │   ├── schemas/              # Pydantic request/response schemas
│   │   ├── services/             # Gemini fallback evaluator, FAISS similarity, OpenAlex/arXiv ingestion, IEEE check, NLP preprocessing
│   │   └── main.py               # FastAPI entrypoint
│   ├── models_saved/             # Persisted FAISS indexes (*.faiss) & chunk metadata (*_meta.json)
│   ├── tests/                    # Unit tests (test_phase2_faiss_and_rbac.py)
│   ├── uploads/                  # Stored proposal PDFs & uploaded white-paper PDFs
│   ├── create_admin.py           # Admin account creation script
│   ├── seed_papers.py            # CLI script to seed papers & rebuild FAISS indexes
│   └── requirements.txt          # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── api/                  # Axios clients (auth, proposals, evaluations, library, notifications, users)
│   │   ├── components/           # Layout (Sidebar, Navbar), EvaluationCard, SimilarityCard, ProposalCard/Table, Modal, ErrorState
│   │   ├── constants/            # Shared RESEARCH_DOMAINS (domains.ts) & role navigation (navigation.ts)
│   │   ├── context/              # AuthContext
│   │   ├── pages/                # admin/ (incl. KnowledgeBase), researcher/, reviewer/, common/ (CommonDashboard, SavedPapers), public/, shared/
│   │   ├── routes/               # ProtectedRoute & RoleProtectedRoute
│   │   ├── types/                # Shared TypeScript interfaces
│   │   └── utils/                # Authenticated PDF downloader (downloadFile.ts), PDF report generator (generateReport.ts), JWT & format helpers
│   └── package.json
├── dataset/
│   └── seed_papers.json          # Curated multi-domain OpenAlex & arXiv baseline papers
├── documentation/                # Architecture, API, Database, SRS & Workflow docs
└── README.md
```

---

## 🚀 Installation & Getting Started

### Prerequisites
- **Python**: 3.11+
- **Node.js**: 18.x+ (with `npm`)
- **MongoDB**: Active MongoDB Atlas cluster or local MongoDB instance
- **Google Gemini API Key**: Key from [Google AI Studio](https://aistudio.google.com/apikey)

### 1. Backend Setup

1. **Navigate to `backend/` and create/activate a virtual environment**:
   ```powershell
   cd backend
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Configure `backend/.env`**:
   ```env
   APP_NAME="AI-RD Proposal Evaluation System"
   APP_VERSION="2.0.0"
   DEBUG=True
   HOST="127.0.0.1"
   PORT=8000
   MONGODB_URI="your_mongodb_connection_string"
   DATABASE_NAME="ai_rd_evaluation"
   JWT_SECRET_KEY="your_secure_jwt_secret_key"
   JWT_ALGORITHM="HS256"
   ACCESS_TOKEN_EXPIRE_MINUTES=60
   GEMINI_API_KEY="your_google_gemini_api_key"
   ```
4. **Initialize Admin & Seed Reference Papers + FAISS Indexes**:
   ```powershell
   python create_admin.py
   python seed_papers.py --rebuild
   ```
   *(Optional: ingest extra live papers immediately, e.g. `python seed_papers.py --openalex "quantum computing" --limit 20`)*
5. **Start Backend Server**:
   ```powershell
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
   Swagger docs: `http://127.0.0.1:8000/docs`
6. **Run Backend Unit Tests**:
   ```powershell
   python -m unittest discover -s tests -v
   ```

### 2. Frontend Setup

1. **Navigate to `frontend/` and install dependencies**:
   ```powershell
   cd frontend
   npm install
   ```
2. **Configure `frontend/.env`**:
   ```env
   VITE_API_BASE_URL=http://127.0.0.1:8000
   ```
3. **Start Development Server or Build**:
   ```powershell
   npm run dev
   npm run build
   ```
   Open `http://localhost:5173`.

---

## 🔌 API Endpoint Reference

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `POST` | `/auth/register` | Register user (`researcher`, `reviewer`, `common_user`, `admin`) | ❌ |
| `POST` | `/auth/login` | Authenticate user & obtain JWT token | ❌ |
| `POST` | `/auth/change-password` | Update logged-in user password | ✅ |
| `POST` | `/proposal/upload` | Upload PDF, parse text, run IEEE check, FAISS similarity & Gemini evaluation | ✅ (Researcher) |
| `GET` | `/proposal/all` | List all proposals | ✅ (Admin / Reviewer) |
| `GET` | `/proposal/my-proposals` | List logged-in researcher's proposals | ✅ (Researcher) |
| `GET` | `/proposal/{id}` | Fetch proposal details (sanitized public-only access for `common_user`) | ✅ |
| `GET` | `/proposal/{id}/download` | View (`?inline=true`) or download original proposal PDF | ✅ |
| `POST` | `/proposal/{id}/evaluate` | Retry/re-run multi-model Gemini AI evaluation | ✅ (Non-Common) |
| `POST` | `/proposal/{id}/recalculate-similarity` | Re-run chunked FAISS similarity search for an existing proposal | ✅ (Non-Common) |
| `PATCH` | `/proposal/{id}/visibility` | Publish or unpublish proposal in the R&D Reference Library | ✅ (Admin / Owner) |
| `DELETE` | `/proposal/{id}` | Delete proposal, PDF file, and remove from FAISS | ✅ (Admin) |
| `POST` | `/evaluation/{id}/review` | Submit expert review score & decision (triggers notification) | ✅ (Reviewer / Admin) |
| `GET` | `/library/papers` | List/filter OpenAlex, arXiv, local white papers & public proposals | ✅ |
| `GET` | `/library/search` | Run FAISS semantic search across merged papers & public proposals | ✅ |
| `GET` | `/library/papers/{id}` | Get paper details, clean abstract, authors, uploader & preview | ✅ |
| `GET` | `/library/papers/{id}/download` | View or download PDF for local white papers & approved proposals | ✅ |
| `GET/POST/DELETE` | `/library/bookmarks` | List, add, or remove papers in personal reading list | ✅ |
| `GET` | `/library/stats` | Get corpus counts and FAISS index statistics | ✅ |
| `POST` | `/library/ingest/openalex` | Fetch & index papers from OpenAlex API | ✅ (Admin) |
| `POST` | `/library/ingest/arxiv` | Fetch & index preprints/white papers from arXiv API | ✅ (Admin) |
| `POST` | `/library/ingest/pdf` | Upload white-paper PDF & index in MongoDB + FAISS | ✅ (Admin) |
| `POST` | `/library/reindex` | Rebuild `proposals` and `papers` FAISS indexes from MongoDB | ✅ (Admin) |
| `DELETE` | `/library/papers/{id}` | Delete reference paper from MongoDB & FAISS | ✅ (Admin) |
| `GET` | `/notifications/my-notifications` | Fetch notifications & unread count | ✅ |
| `PUT` | `/notifications/{id}/read` | Mark single notification as read | ✅ |
| `PUT` | `/notifications/mark-all-read` | Mark all notifications as read | ✅ |
| `GET/PATCH/DELETE` | `/users/` & `/users/{id}` | List, update role/status/name, or delete users | ✅ (Admin) |
| `GET` | `/health` & `/` | Server health check & root status | ❌ |

---

## 🛡️ License

Developed for educational and academic research purposes as a Final Year Project.

---

<div align="center">
  <p>Built with ❤️ using FastAPI, React, Sentence-BERT, FAISS, OpenAlex/arXiv, IEEE Validation &amp; Google Gemini AI</p>
</div>
