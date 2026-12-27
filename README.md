<div align="center">

![Project Chimera — Autonomous Scientific Replication Engine](assets/chimera-hero.png)

**An agentic AI system built to tackle the scientific replication crisis — from raw research PDF to causal DAG to empirical p-value.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-SSE%20Streaming-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19%20%2B%20TypeScript-61DAFB?style=flat-square&logo=react&logoColor=black)
![Gemini](https://img.shields.io/badge/Gemini-Vision%20%26%20Reasoning-818cf8?style=flat-square)
![Supabase](https://img.shields.io/badge/Supabase-Postgres%20%2B%20Storage-34d399?style=flat-square&logo=supabase&logoColor=black)
![License](https://img.shields.io/badge/license-MIT-64748b?style=flat-square)

</div>

---

## Why Project Chimera?

Most "chat with your PDF" apps summarize abstracts — which is exactly how bad science slips through. Abstracts often overstate results that the paper's own tables, charts, or unmodeled confounders contradict.

**Project Chimera flips the workflow:**

1. **Reads what's actually in the figures & tables** using hybrid PyMuPDF + Gemini Vision parsing — not just plain extracted text.
2. **Adversarially audits every claim** via NLI-style logical entailment against grounded ChromaDB citations, catching abstract-vs-table contradictions.
3. **Models causal assumptions explicitly** by constructing Directed Acyclic Graphs (DAGs) to flag missing confounders before designing replication tests.
4. **Computes real statistics** — generating and executing `scipy` / `statsmodels` Python verification scripts on raw CSV data to produce empirical p-values.

---

## System Architecture

![Project Chimera System Architecture](assets/chimera-architecture.png)

```mermaid
sequenceDiagram
    actor User
    participant UI as React Dashboard (client/)
    participant API as FastAPI + SSE (main.py)
    participant Ing as Ingestion + ChromaDB
    participant Reas as Reasoning & Synthesis
    participant Lab as Analysis Sandbox (SciPy)

    User->>UI: Upload Research PDF / Raw CSV
    UI->>API: POST /analyze (SSE stream)
    API->>Ing: Hybrid PyMuPDF + Gemini Vision parse & index
    Ing-->>UI: live page & chunk logs
    API->>Reas: Extract claims → NLI entailment → Causal DAG
    Reas-->>UI: validated claims, confounders & blueprint
    API->>Lab: Execute statistical verification script
    Lab-->>UI: p-value, plots & replication report
```

---

## Core Modules

| Module | What It Does |
| :--- | :--- |
| `chimera_backend/ingestion/` | Cost-aware hybrid PDF parsing (PyMuPDF text + Gemini Vision for charts/tables) & ChromaDB indexing |
| `chimera_backend/reasoning/` | Claim extraction, NLI entailment validation, conflict adjudication & causal discovery (`causal_service.py`) |
| `chimera_backend/synthesis/` | Generates structured hypotheses, confounder-aware causal DAGs & experimental blueprints |
| `chimera_backend/analysis/` | Generates and executes statistical verification scripts (`scipy`, `statsmodels`, `pandas`) |
| `chimera_backend/api/` | FastAPI routers for `projects`, `papers`, `ingestion`, and `analysis` |
| `chimera_backend/corpus/` & `database/` | Multi-paper corpus management & Supabase PostgreSQL + Storage persistence |
| `chimera_backend/workflow/` | Async DAG orchestration layer |
| `client/` | React 19 + Vite + TypeScript UI with live SSE logs and interactive **ReactFlow** causal graph viewer |

---

## Tech Stack

- **Backend:** Python 3.10+, FastAPI, Uvicorn, Pydantic, SQLAlchemy, psycopg2
- **AI & Retrieval:** Google Gemini (`google-genai` / `google-generativeai`), ChromaDB, PyMuPDF
- **Statistics:** `scipy`, `statsmodels`, `pandas`, `matplotlib`
- **Persistence:** Supabase (PostgreSQL + Object Storage)
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Framer Motion, ReactFlow
- **Infra:** Docker, Docker Compose, Google Cloud Run (see [DEPLOYMENT.md](DEPLOYMENT.md))

---

## Quick Start

### 1. Configure Environment Variables

```bash
cp .env.example .env
cp client/.env.example client/.env
```

### 2. Run the Backend

```bash
pip install -r requirements.txt
python run_schema.py   # applies supabase_schema.sql using DATABASE_URL
python main.py         # starts FastAPI on http://localhost:8080
```

Or spin up Postgres, ChromaDB, Prefect, and the backend locally:

```bash
docker compose up --build
```

### 3. Run the Frontend Dashboard

```bash
cd client
npm install
npm run dev
```

### 4. Smoke-Test the Pipeline

```bash
python test_backend_full.py
```

---

## Repository Layout

```text
.
├── assets/                      # README hero banner & system architecture diagram
├── chimera_backend/
│   ├── api/                     # FastAPI REST routers
│   ├── analysis/                # Sandboxed statistical execution ("Wet Lab")
│   ├── common/                  # LLM provider abstraction & schemas
│   ├── corpus/                  # Multi-paper corpus logic
│   ├── database/                # Supabase persistence layer
│   ├── ingestion/               # Hybrid PDF + Vision ingestion
│   ├── reasoning/               # NLI entailment & causal discovery
│   ├── synthesis/               # Blueprint & DAG generation
│   └── workflow/                # Async DAG orchestration
├── client/                      # React 19 + Vite + ReactFlow frontend
├── supabase/migrations/         # Database migrations
├── main.py                      # FastAPI entrypoint & SSE pipeline
├── Dockerfile                   # Cloud Run container
├── docker-compose.yml           # Local multi-service stack
└── DEPLOYMENT.md                # Static frontend hosting guide
```

---

## License

[MIT](LICENSE)
