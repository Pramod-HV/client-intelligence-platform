# Client Intelligence & Proposal Automation Platform (CIP)

> AI-powered system for consulting agencies to automatically receive client project requirements, analyse risk, generate structured proposals, and email them — with zero manual effort.

[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688.svg)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-14-black.svg)](https://nextjs.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.1-blue.svg)](https://github.com/langchain-ai/langgraph)
[![Ollama](https://img.shields.io/badge/Ollama-llama3.2-FF6B35.svg)](https://ollama.com)
[![SQLite](https://img.shields.io/badge/DB-SQLite-003B57.svg)](https://sqlite.org)

---

## Overview

The **Client Intelligence & Proposal Automation Platform (CIP)** is a production system built for small agencies and consulting teams. A client emails their project requirements → the system fully automates the rest:

1. **Watches** Gmail inbox via IMAP every 60 seconds
2. **Parses** requirements from email body or attached PDF
3. **Analyses** scope, risk, and architecture via a 6-agent AI pipeline
4. **Generates** a professional proposal PDF
5. **Emails** the proposal back to the client automatically
6. **Notifies** the agency owner if risk is HIGH (no auto-send)
7. **Logs** everything to SQLite and shows it on the dashboard

All LLM inference runs **locally via Ollama** — no data leaves your machine.

---

## What's Actually Working (Current State)

| Feature | Status |
|---|---|
| Gmail IMAP watcher (polls every 60s) | ✅ Live |
| Email body parsing — Budget, Timeline, Team, Tech stack | ✅ Fixed (finditer last-match) |
| PDF attachment parsing | ✅ Fixed (same regex fix) |
| Quoted reply stripping (On ... wrote:) | ✅ Fixed |
| Auto intake reply to new inquiries | ✅ Working |
| 6-agent LangGraph pipeline | ✅ Working |
| ML risk scoring (RandomForest) | ✅ Working |
| Retrain ML model from real DB data | ✅ Working (via Analytics page) |
| Auto proposal PDF generation (reportlab) | ✅ Working |
| Auto proposal email to client | ✅ Working |
| HIGH risk → owner notification, no auto-send | ✅ Working |
| Confidence score shown in proposal email | ✅ Working |
| RAG similar project retrieval (ChromaDB) | ✅ Working |
| Market benchmarking (rate cards) | ✅ Working |
| SQLite project database | ✅ Working |
| Dashboard — project list, stats, accept/reject | ✅ Working |
| Analytics page — charts, win rate, budget by industry | ✅ Working |
| Ollama LLM (llama3.2:1b local) | ✅ Working |

---

## Architecture

```
Client Email / PDF Upload
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│              Gmail IMAP Watcher (every 60s)              │
│         email_automation.py — _check_inbox()            │
└────────────────────┬────────────────────────────────────┘
                     │  parse body + PDF attachments
                     ▼
┌─────────────────────────────────────────────────────────┐
│           LangGraph 6-Agent Pipeline                     │
│                                                         │
│  1. ScopeAnalyzer     → complexity, deliverables        │
│  2. RiskEvaluator     → ML score + risk factors         │
│  3. HighRiskReview    → block if score > 65%            │
│  4. ArchitectPlanner  → RAG + architecture pattern      │
│  5. ProposalStrategist → Ollama LLM → executive summary │
│  6. MarketBenchmarking → rate card comparison           │
└────────────────────┬────────────────────────────────────┘
                     │
          ┌──────────┴──────────┐
          ▼                     ▼
   LOW / MEDIUM risk         HIGH risk
          │                     │
   Generate PDF             Notify owner
   Email to client          No auto-send
   Save to SQLite           Save to SQLite
          │
          ▼
   Dashboard + Analytics
```

### Multi-Agent Flow (LangGraph)

```
Input (email body or PDF)
         │
         ▼
┌─────────────────┐
│  ScopeAnalyzer  │  heuristic scoring → complexity LOW/MEDIUM/HIGH
└────────┬────────┘
         ▼
┌─────────────────┐
│  RiskEvaluator  │  RandomForestClassifier → risk_score, risk_label, confidence
└────────┬────────┘
         ▼  (conditional edge)
    ┌────┴────┐
    │         │
HIGH risk   LOW/MEDIUM
    │         │
    ▼         ▼
HighRisk   ArchitectPlanner  → RAG retrieval + architecture pattern
Review     └────────┬────────┘
    │               ▼
    │      ProposalStrategist  → single Ollama call → executive summary + milestones
    │               │
    └───────┬───────┘
            ▼
     Structured JSON → PDF → Email
```

---

## Project Structure (Current)

```
cip-fixed/
│
├── backend/
│   ├── app/
│   │   ├── router.py              # /analyze-project, /risk-score, /generate-proposal
│   │   ├── dashboard_router.py    # /dashboard/*, /projects/save, /dashboard/charts
│   │   ├── stream_router.py       # SSE streaming for live pipeline updates
│   │   └── pdf_upload_router.py   # PDF drag-and-drop upload endpoint
│   │
│   ├── agents/
│   │   └── orchestrator.py        # LangGraph StateGraph — 6 agent nodes
│   │
│   ├── services/
│   │   ├── email_automation.py    # Gmail IMAP watcher + full email pipeline
│   │   ├── gmail_service.py       # SMTP send — proposals + intake replies
│   │   ├── pdf_service.py         # reportlab proposal PDF generation
│   │   ├── pdf_parser_service.py  # Extract fields from uploaded PDFs
│   │   ├── db_service.py          # SQLite CRUD + dashboard stats + chart data
│   │   ├── benchmark_service.py   # Market rate card benchmarking
│   │   ├── analysis_service.py    # Pipeline orchestration service
│   │   ├── risk_service.py        # Standalone risk scoring endpoint
│   │   ├── proposal_service.py    # Standalone proposal generation endpoint
│   │   └── ollama_service.py      # Ollama HTTP client
│   │
│   ├── ml/
│   │   └── risk_model.py          # RandomForest train/infer + retrain_from_db()
│   │
│   ├── rag/
│   │   ├── retriever.py           # ChromaDB semantic search
│   │   └── ingest.py              # Ingest past project docs into ChromaDB
│   │
│   ├── fine_tuning/
│   │   └── train.py               # QLoRA fine-tuning (optional, GPU only)
│   │
│   ├── schemas/
│   │   ├── project.py             # Request schemas (Pydantic v2)
│   │   └── response.py            # Response schemas
│   │
│   ├── utils/
│   │   └── logger.py              # Centralised logging
│   │
│   ├── data/
│   │   └── cip.db                 # SQLite database (auto-created)
│   │
│   ├── models/
│   │   └── risk_model.joblib      # Trained ML model (auto-created)
│   │
│   ├── .env                       # Gmail + Ollama config (see below)
│   └── main.py                    # FastAPI entry point + startup
│
├── frontend/
│   ├── pages/
│   │   ├── index.tsx              # Project input form + PDF upload
│   │   ├── results.tsx            # Full analysis results (6 tabs)
│   │   ├── dashboard.tsx          # Project list + stats + accept/reject
│   │   └── analytics.tsx          # Charts — risk, win rate, budget by industry
│   ├── styles/
│   │   └── globals.css
│   ├── package.json               # includes: recharts, lucide-react, tailwind
│   └── next.config.js
│
├── k8s/                           # Kubernetes manifests (Rancher/k3s)
├── helm/                          # Helm chart
├── Dockerfile.backend
├── Dockerfile.frontend
├── requirements.txt
└── README.md
```

---

## Tech Stack

| Layer | Technology | Notes |
|---|---|---|
| Frontend | Next.js 14, TypeScript, Tailwind CSS, Recharts | 4 pages |
| Backend | FastAPI, Python 3.11–3.13, Pydantic v2, Uvicorn | |
| Agent Pipeline | LangGraph (StateGraph), LangChain | 6 nodes |
| LLM | Ollama — llama3.2:1b (local) | upgrade to mistral for better quality |
| RAG | ChromaDB (local), sentence-transformers all-MiniLM-L6-v2 | |
| ML Risk Model | scikit-learn RandomForestClassifier | retrains from real DB data |
| PDF Generation | reportlab | branded proposal PDF |
| PDF Parsing | pdfplumber + pypdf | extracts Budget/Timeline/Team from client PDFs |
| Email | Gmail IMAP (imaplib) + SMTP (smtplib) | app password auth |
| Database | SQLite (via db_service.py) | zero setup |
| Benchmarking | Hardcoded Gartner rate cards | 6 industries |
| Containers | Docker CLI / nerdctl | |
| Orchestration | Kubernetes (Rancher / k3s) | optional |

---

## Setup

### Prerequisites

- Python 3.11 or 3.13
- Node.js 20+
- Ollama installed: https://ollama.com/download
- Gmail account with App Password enabled (2FA required)

### Local Development

```bash
# 1. Clone repository
git clone https://github.com/yourorg/cip.git
cd cip

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Pull Ollama model
ollama pull llama3.2:1b     # fast, ~1GB (current)
# ollama pull mistral       # recommended for better proposal quality (~4GB)

# 4. Populate RAG knowledge base
cd backend
python rag/ingest.py --sample

# 5. Train ML risk model
python ml/risk_model.py

# 6. Configure environment (see below)

# 7. Start FastAPI backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# 8. Start Next.js frontend (new terminal)
cd ../frontend
npm install
npm run dev
# → http://localhost:3000
```

### Environment Variables

`backend/.env`:

```env
# Ollama
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.2:1b
OLLAMA_ENABLED=true

# ChromaDB
CHROMA_HOST=localhost
CHROMA_PORT=8000
EMBEDDING_MODEL=all-MiniLM-L6-v2

# ML Model
ML_MODEL_PATH=./models/risk_model.joblib

# Gmail Automation
GMAIL_ADDRESS=youragency@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
AGENCY_NAME=YourAgency
OWNER_EMAIL=you@gmail.com

# Email polling interval (seconds) — 60 recommended to avoid Gmail rate limits
EMAIL_POLL_INTERVAL=60
```

`frontend/.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## Email Automation Flow

How the Gmail watcher works end-to-end:

```
1. Client sends inquiry email to youragency@gmail.com
        ↓
2. Watcher detects it (within 60s) — classifies as INQUIRY
        ↓
3. Auto-sends intake reply with requirements form template
        ↓
4. Client replies with filled requirements (or attaches PDF)
        ↓
5. Watcher detects reply — classifies as REQUIREMENTS
        ↓
6. Strips quoted original email, extracts:
   Budget (USD), Timeline (weeks), Team Size,
   Project Title, Description, Industry, Tech Stack
        ↓
7. Runs 6-agent pipeline (~10–30s)
        ↓
   ┌─────────────────────────────────┐
   │  LOW / MEDIUM risk (<65%)       │  → Generate PDF → Email to client
   │  HIGH risk (≥65%)               │  → Notify owner → Manual review
   └─────────────────────────────────┘
        ↓
8. Project saved to SQLite
9. Visible on Dashboard + Analytics
```

### Email Format (Client Requirements)

Clients fill this in when replying:

```
Project Title: Your Project Name
Client / Company Name: Company Ltd
Project Description: Detailed description of what you need...
Industry: Healthcare / Finance / Retail / Technology / etc.
Budget (USD): 150000
Timeline (weeks): 20
Team Size: 6
Additional Notes: Any constraints or special requirements
Technology Stack — click these: React FastAPI PostgreSQL Docker AWS
```

Budget and Timeline also work on the same line:
```
Budget (USD): 150000 Timeline (weeks): 20
```

---

## Pages

| URL | Description |
|---|---|
| `http://localhost:3000` | Manual project input form + PDF upload |
| `http://localhost:3000/results` | Full analysis results (6 tabs) |
| `http://localhost:3000/dashboard` | Project list, stats, accept/reject actions |
| `http://localhost:3000/analytics` | Charts — risk distribution, win rate, budget by industry, AI retrain |
| `http://localhost:8000/docs` | FastAPI Swagger UI |

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/analyze-project` | Full 6-agent pipeline |
| POST | `/api/v1/risk-score` | Standalone ML risk score |
| POST | `/api/v1/generate-proposal` | Standalone proposal generation |
| GET | `/api/v1/retrieve-similar-projects` | RAG vector search |
| POST | `/api/v1/projects/save` | Save + auto-send proposal |
| GET | `/api/v1/dashboard/stats` | Summary stats |
| GET | `/api/v1/dashboard/projects` | Project list |
| GET | `/api/v1/dashboard/charts` | Chart data for analytics page |
| POST | `/api/v1/dashboard/retrain-risk-model` | Retrain ML on real DB data |
| POST | `/api/v1/dashboard/projects/{id}/accept` | Accept + send proposal |
| POST | `/api/v1/dashboard/projects/{id}/reject` | Reject project |
| POST | `/api/v1/upload-pdf` | Upload client requirements PDF |

---

## Key Bug Fixes (v5.1)

These were fixed during development — documented here so they don't regress:

**Budget/Timeline always showing $50,000 / 12 weeks**
- Root cause: `re.search()` finds the FIRST match — our intake template contains `Budget (USD):` labels too, so it matched the template defaults before the client's real values
- Fix: `re.finditer()` + take the **last** match — client values always appear last in the email body

**Quoted reply stripping deleting all content**
- Root cause: Old code dropped every line starting with `>` — Gmail wraps the entire reply in `>` prefixes
- Fix: Strip `>` prefix from lines but keep content; hard-cut only at `On ... wrote:` boundary

**Multi-line project description only capturing first line**
- Fix: Lookahead regex stops at next labelled field instead of newline

**PDF parser using old `re.search` (not fixed from email)**
- Fix: Same `finditer` last-match applied to `pdf_parser_service.py`

---

## AI vs Heuristic Breakdown

| Output | Method | Accuracy |
|---|---|---|
| Risk score + confidence | RandomForestClassifier (3000 samples + real DB data) | Real ML |
| Executive summary text | Ollama llama3.2:1b (local LLM) | Real LLM |
| Similar projects (RAG) | ChromaDB cosine similarity | Real vector search |
| Complexity label | Rule-based scoring (budget/timeline/team thresholds) | Heuristic |
| Architecture pattern | Lookup table (HIGH→Microservices, etc.) | Heuristic |
| Risk factor bullets | if/else keyword matching | Heuristic |
| Milestone durations | `timeline ÷ phases` | Formula |
| Market benchmarking | Hardcoded Gartner rate cards | Hardcoded |

---

## Known Limitations

- **LLM quality**: llama3.2:1b produces generic proposal text. Upgrade to `mistral` or `llama3.1:8b` for production-quality proposals
- **Benchmarking rates**: Hardcoded for US/global market — not adjusted for regional pricing (e.g. Kerala-based agencies)
- **Architecture recommendation**: Always maps HIGH→Microservices regardless of actual project type
- **Gmail rate limiting**: `[Errno 54] Connection reset` errors occur occasionally — auto-recovers, set `EMAIL_POLL_INTERVAL=60` to reduce frequency
- **Single inbox**: Watches one Gmail account only

---

## Future Enhancements

- [ ] **Better LLM**: Switch to `mistral` or `llama3.1:8b` for better proposal quality
- [ ] **LLM-generated milestones**: Replace formula-based phase durations with LLM reasoning
- [ ] **Regional benchmarking**: Rate cards per country/region, not just global
- [ ] **Client follow-up tracker**: Auto re-ping if no reply in X days
- [ ] **Proposal negotiation**: Client clicks counter-offer → system re-analyses
- [ ] **WhatsApp/Telegram alerts**: Notify owner on HIGH risk via messaging
- [ ] **CRM Integration**: Sync to HubSpot / Salesforce
- [ ] **Multi-language**: Detect client language, reply in same language
- [ ] **Authentication**: JWT-based multi-user support
- [ ] **GPU auto-scaling**: K8s GPU node pool for Ollama under high load

---

## Kubernetes Deployment (Rancher)

```bash
# Apply all manifests in order
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/vector-db-deployment.yaml   # ChromaDB + Ollama
kubectl apply -f k8s/backend-deployment.yaml
kubectl apply -f k8s/frontend-deployment.yaml
kubectl apply -f k8s/ingress.yaml

# Ingest sample RAG data
kubectl exec -n cip deployment/cip-backend -- python rag/ingest.py --sample

# Monitor
kubectl get pods -n cip
kubectl logs -f deployment/cip-backend -n cip
```

---

## License

MIT License — see [LICENSE](LICENSE) for details.
