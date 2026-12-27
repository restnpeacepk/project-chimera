# Project Chimera — Autonomous Scientific Replication Engine

> **"From PDF to P-Value"**

Project Chimera is a full-stack agentic AI system built to address the scientific replication crisis. It ingests research papers (text, tables, charts, and figures), checks claims via logical entailment, constructs causal DAGs to surface hidden confounders, generates experimental blueprints, and runs statistical verification scripts against raw CSV data.

---

## Architecture

```
PDF Upload ──► Ingestion Service (PyMuPDF + Gemini Vision) ──► ChromaDB Vector Store
                                                                        │
                                                                        ▼
Empirical Analysis (scipy/statsmodels) ◄── Causal DAG & Blueprint ◄── NLI Claim Validation
             │                                (Synthesis Service)       (Reasoning Service)
             ▼
   FastAPI SSE Stream ──► React + Vite + ReactFlow Dashboard (client/)
```

### Key Capabilities

1. **Multimodal Ingestion (`chimera_backend/ingestion/`)** — Hybrid PyMuPDF text extraction plus Gemini Vision parsing for figures, charts, and tables, indexed into ChromaDB.
2. **Logic & Reasoning (`chimera_backend/reasoning/`)** — NLI-style claim extraction, citation entailment checking, conflict adjudication, and causal discovery (`causal_service.py`).
3. **Synthesis (`chimera_backend/synthesis/`)** — Generates structured hypotheses, causal DAGs, and experimental blueprints designed to control for confounders.
4. **Empirical Analysis ("Wet Lab", `chimera_backend/analysis/`)** — Generates and executes Python statistical analysis (`scipy`, `statsmodels`, `pandas`) to compute p-values from uploaded CSV datasets.
5. **Multi-Paper API & Corpus (`chimera_backend/api/`, `corpus/`, `database/`)** — FastAPI REST endpoints + SSE streaming backed by Supabase PostgreSQL and Storage.
6. **Frontend Dashboard (`client/`)** — React 19, TypeScript, Tailwind CSS, Framer Motion, and ReactFlow interactive causal graph viewer.

---

## Tech Stack

- **Backend:** Python 3.10+, FastAPI, Uvicorn, Pydantic, SQLAlchemy, psycopg2
- **AI & Vector DB:** Google Gemini (`google-genai` / `google-generativeai`), ChromaDB, PyMuPDF
- **Statistics:** `scipy`, `statsmodels`, `pandas`, `matplotlib`
- **Database & Storage:** Supabase (PostgreSQL + Storage)
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, ReactFlow
- **Deployment:** Docker, Docker Compose, Google Cloud Run (see [DEPLOYMENT.md](DEPLOYMENT.md))

---

## Quick Start

### 1. Environment Variables

Copy the example env files and fill in your credentials:

```bash
cp .env.example .env
cp client/.env.example client/.env
```

### 2. Backend Setup

```bash
pip install -r requirements.txt
python run_schema.py   # initializes Supabase schema using DATABASE_URL
python main.py         # starts FastAPI server on http://localhost:8080
```

Or run the local stack (Postgres, ChromaDB, Prefect, backend) with Docker Compose:

```bash
docker compose up --build
```

### 3. Frontend Setup

```bash
cd client
npm install
npm run dev
```

### 4. End-to-End Verification

```bash
python test_backend_full.py
```

---

## Project Structure

```
.
├── main.py                      # FastAPI entrypoint & SSE streaming pipeline
├── chimera_backend/
│   ├── api/                     # Projects, papers, ingestion & analysis routers
│   ├── analysis/                # Statistical code generation & execution service
│   ├── common/                  # LLM provider abstraction & Pydantic schemas
│   ├── corpus/                  # Multi-paper corpus management
│   ├── database/                # Supabase persistence layer
│   ├── ingestion/               # Multimodal PDF parsing & ChromaDB indexing
│   ├── reasoning/               # NLI validation & causal discovery services
│   ├── synthesis/               # Blueprint & causal DAG generation
│   └── workflow/                # Async DAG orchestration
├── client/                      # React + Vite + ReactFlow frontend
├── supabase/migrations/         # SQL migrations
├── supabase_schema.sql          # Base database schema
├── Dockerfile                   # Cloud Run container definition
├── docker-compose.yml           # Local multi-service development stack
├── DEPLOYMENT.md                # Frontend deployment options
└── requirements.txt
```

---

## License

[MIT](LICENSE)
