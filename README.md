# 🚨 AI DevOps Incident Copilot

[![CI/CD Pipeline](https://github.com/Moiz-Ali-Moomin/sre-copilot-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/Moiz-Ali-Moomin/sre-copilot-engine/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/Python-3.11-blue)
![Next.js 14](https://img.shields.io/badge/Next.js-14-black)
![FastAPI 0.110](https://img.shields.io/badge/FastAPI-0.110-009688)
![Docker Ready](https://img.shields.io/badge/Docker-Ready-2496ED)
![LangGraph Agents](https://img.shields.io/badge/LangGraph-Agents-orange)

An enterprise-grade, RAG-powered, multi-agent AI system designed to accelerate incident response. By augmenting Site Reliability Engineers (SREs) and DevOps teams, the Copilot rapidly diagnoses Kubernetes and infrastructure incidents using logs, YAML manifests, and an indexed runbook knowledge base.

---

## 📖 Table of Contents
- [System Architecture](#-system-architecture)
- [Production Capabilities (Phase 2 Hardened)](#-production-capabilities-phase-2-hardened)
- [AI Agent Workflow](#-ai-agent-workflow)
- [Quick Start Guide](#-quick-start-guide)
- [Environment Variables](#-environment-variables)
- [Project Structure](#-project-structure)
- [Local Development](#-local-development)
- [Operational Runbooks](#-operational-runbooks-knowledge-base)
- [CI/CD & Deployment](#-cicd--deployment)
- [License](#-license)

---

## 🏛️ System Architecture

The AI DevOps Incident Copilot utilizes a decoupled Next.js & FastAPI architecture. The intelligence layer is powered by LangGraph, routing context to five specialized tools before synthesizing a Final Root Cause Analysis.

```mermaid
graph TD
    subgraph Client Tier
        UI[Next.js App Router]
    end

    subgraph API Gateway & Middleware
        API[FastAPI Gateway]
        RateLimit[Redis Rate Limiter]
        Auth[API Key Validator]
        Logger[Structured JSON Logger]
        
        API --> RateLimit
        API --> Auth
        API --> Logger
    end

    subgraph AI Orchestration Layer
        Agent[LangGraph Orchestrator]
        LLM[OpenAI GPT-4o]
        
        Agent <--> LLM
    end

    subgraph Specialized Tools
        LogAnalyzer[Log Analyzer Tool]
        K8sValidator[K8s YAML Validator Tool]
        RunbookRetrieval[Runbook Retriever]
        SeverityClassifier[Severity Classifier]
        RootCauseSynth[Root Cause Synthesizer]
    end

    subgraph Data Tier
        VectorDB[(ChromaDB)]
        RedisCache[(Redis)]
        Runbooks[/Markdown Runbooks/]
    end

    UI -- "SSE (Streaming)" --> API
    API --> Agent
    
    Agent --> LogAnalyzer
    Agent --> K8sValidator
    Agent --> RunbookRetrieval
    Agent --> SeverityClassifier
    Agent --> RootCauseSynth
    
    RunbookRetrieval <--> VectorDB
    Runbooks -- "Auto-indexed at startup" --> VectorDB
    RateLimit <--> RedisCache
```

---

## 🛡️ Production Capabilities (Phase 2 Hardened)

This application has been meticulously hardened for enterprise production environments:

### 1. Reliability & Resilience
* **Distributed Rate Limiting:** Backed by Redis via `slowapi`, enforcing per-IP rate limits evenly across multiple Uvicorn worker nodes. Fails open/closed gracefully.
* **LLM Fault Tolerance:** OpenAI integrations are wrapped with `tenacity` retry logic. Transient errors (timeouts, rate limits, 5xx) are automatically retried with exponential backoff.
* **Graceful Degradation:** Real-time client disconnects via Server-Sent Events (SSE) immediately halt upstream LLM background processing to prevent resource exhaustion.
* **Agent Loop Prevention:** Deterministic circuit breakers intercept and halt LLM infinite tool-calling loops.

### 2. Security
* **Least Privilege:** Docker environments drop root privileges, running both backend and frontend under restrictive `copilot`/`nextjs` service users.
* **Payload Protection:** Strict file-size constraints (1MB max), filename path-traversal sanitization, and explicit YAML-Bomb (Billion Laughs) anchor thresholding protect the parsers.
* **Edge Authentication:** Lightweight layer-7 `X-API-Key` middleware protects critical `/api/*` routes.

### 3. Observability
* **Structured Telemetry:** Exhaustive `python-json-logger` emitting machine-readable logs. Every request is painted with an `X-Correlation-ID` and precise `latency_ms` metrics.

### 4. RAG Correctness
* **Semantic Thresholding:** Vector search utilizes cosine similarity cutoffs (`> 0.7 distance` rejection) ensuring the AI doesn't hallucinate based on low-relevance runbooks.
* **Structured Output Enforcement:** Late-stage fallback repair prompts ensure the LLM strictly adheres to predefined `IncidentAnalysis` schemas even when initially failing.

---

## 🧠 AI Agent Workflow

The LangGraph Agent dynamically routes execution through a suite of deterministic and non-deterministic tools:

1. **Log Analyzer:** Extracts stack traces, error markers (`OOMKilled`, `CrashLoopBackOff`), and generates error-frequency histograms.
2. **K8s YAML Validator:** Performs static analysis on Kubernetes manifests (identifying missing readiness probes, missing limits, privileged security contexts).
3. **Runbook Retriever:** Executes semantic vector searches against ChromaDB to map the active symptom to historical/curated remediations.
4. **Severity Classifier:** Analyzes signal density to formally classify the incident (`Low`, `Medium`, `High`, `Critical`).
5. **Root Cause Synthesizer:** The LLM consumes the collective context from the above tools and renders an executive, structured JSON output (Root Cause, Confidence Score, Remediation Steps).

---

## 🚀 Quick Start Guide

### Prerequisites
* Docker & Docker Compose (`v2+`)
* OpenAI API Key (Must have access to `gpt-4o` and `text-embedding-3-small`)
* Node.js 20+ & Python 3.11+ (For local development only)

### 1. Bootstrap Environment
```bash
git clone https://github.com/Moiz-Ali-Moomin/sre-copilot-engine.git
cd ai-devops-copilot

# Initialize configuration
cp .env.example.example .env

# MANDATORY: Add your OpenAI Key. The backend will fail to start fully without this.
nano .env
```

### 2. Launch Stack (Docker Compose)
```bash
# Builds images and spins up Next.js, FastAPI, Redis, and ChromaDB persistent volumes
docker-compose up --build -d

# Follow logs to watch the auto-indexer run
docker-compose logs -f backend
```

### 3. Access Services
* **Copilot UI:** [http://localhost:3000](http://localhost:3000)
* **API Gateway:** [http://localhost:8000/docs](http://localhost:8000/docs) (Swagger UI)
* **Liveness Probe:** [http://localhost:8000/api/health](http://localhost:8000/api/health)

---

## ⚙️ Environment Variables

Located in the `.env` file.

| Variable | Default Value | Description |
|----------|---------------|-------------|
| `OPENAI_API_KEY` | *None* | **[REQUIRED]** API Key for reasoning and embeddings. |
| `OPENAI_MODEL` | `gpt-4o` | Main reasoning model. |
| `API_KEY` | *None* | If set, secures the API requiring an `X-API-Key` header. |
| `REDIS_URL` | `redis://redis:6379` | Distributed backing store for Rate Limiting. |
| `LOG_LEVEL` | `INFO` | Dictates JSON log verbosity (`DEBUG`, `INFO`, `WARNING`). |
| `RATE_LIMIT_PER_MINUTE` | `30` | Requests permitted per IP per minute. |

---

## 📂 Project Structure

```text
ai-devops-copilot/
├── backend/                  # FastAPI Application Domain
│   ├── agents/               # LangGraph Orchestration & LLM Prompts
│   ├── config/               # Pydantic Settings & Environment Loading
│   ├── middleware/           # Security, Logging, Rate Limiting
│   ├── models/               # Pydantic Input/Output Schemas
│   ├── rag/                  # ChromaDB Integration, Indexing, Embeddings
│   ├── routes/               # API Controllers (Chat, Upload, Health, Index)
│   ├── tools/                # Specialized LLM-Accessible Tools (Log Parser, etc.)
│   ├── main.py               # Uvicorn ASGI Entrypoint
│   └── Dockerfile            # Multi-stage optimized Python runtime
├── frontend/                 # Next.js Application Domain
│   ├── src/
│   │   ├── app/              # Next.js App Router (Pages, Layouts)
│   │   ├── components/       # Interface (ChatBubble, FileUpload, etc.)
│   │   ├── hooks/            # Custom React Hooks (Streaming Chat logic)
│   │   └── lib/              # Types, API Fetch wrappers
│   ├── next.config.js        # API Proxy & Standalone compilation configs
│   └── Dockerfile            # Multi-stage optimized Node runtime
├── runbooks/                 # Knowledge Base (.md files consumed at startup)
├── .github/workflows/        # Automated CI/CD (Ruff, ESLint, Tests)
└── docker-compose.yml        # Local/Test Deployment topology
```

---

## 💻 Local Development

For contributing to the application without Docker, you will need two terminal sessions.

### Backend Setup
```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Start with hot-reloading
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend Setup
```bash
cd frontend
npm ci

# Start the Next.js dev server
npm run dev
```

---

## 📚 Operational Runbooks (Knowledge Base)

The application utilizes **RAG (Retrieval-Augmented Generation)** to contextualize its answers. It auto-indexes Markdown files at startup.

### Adding New Runbooks
1. Write a markdown file containing the incident symptom and resolution.
2. Place it in the `/runbooks` directory.
3. If the application is already running, trigger a hot-reload by curling the index endpoint:

```bash
curl -X POST http://localhost:8000/api/index
```

*Note: For highest semantic retrieval accuracy, organize your runbooks with clear H1/H2 markdown headers indicating the symptom name and context.*

---

## 🚢 CI/CD & Deployment

This repository utilizes GitHub Actions (`.github/workflows/ci.yml`) ensuring high code-quality gates are passed prior to any merges:
- **Backend:** `ruff` statically analyzes styling, linting, and unused imports.
- **Frontend:** `eslint` and `tsc` (TypeScript compiler) ensure type-safety.
- **Builds:** Dual Docker images (`copilot-backend:ci` and `copilot-frontend:ci`) are built and cache-verified on every PR.

**Production Deployment Recommendation:**
It is highly recommended to deploy the resulting Docker images using Kubernetes or a managed container service (AWS ECS/EKS, GCP Cloud Run/GKE). Mount `/app/chroma_data` to a persistent volume (EBS, PVC) so the vector database survives pod rescheduling.

## 📜 License
This project is licensed under the MIT License - see the LICENSE file for details.
