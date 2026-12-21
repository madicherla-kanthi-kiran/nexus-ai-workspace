# Nexus AI Workspace — Multi-Tenant Hybrid RAG SaaS Platform

<p>
  <a href="https://github.com/madicherla-kanthi-kiran/nexus-ai-workspace/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/madicherla-kanthi-kiran/nexus-ai-workspace/ci.yml?branch=main&style=flat-square&logo=github" alt="CI Status"></a>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-18%20TypeScript-3178C6?style=flat-square&logo=react&logoColor=white" alt="React TS">
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=flat-square" alt="License MIT">
</p>

Enterprise multi-tenant AI knowledge platform uniting **Okapi BM25 lexical scoring**, **256-dim signed hashed vectors**, and **Reciprocal Rank Fusion (`RRF, k=60`)** with **SSE token streaming**, clickable grounded citations, 4-tier workspace RBAC, SHA-256 `X-API-Key` automation auth, and telemetry analytics.

## Key Engineering Capabilities
- **Hybrid RAG & SSE Streaming (`backend/app/rag.py`, `routers/chat.py`)**: Sliding-window chunker, BM25 + normalized NumPy vectors + RRF fusion, `0.22` minimum confidence gate (`insufficient_evidence` hallucination guard), `POST /chat/stream` Server-Sent Events streaming, and optional localhost Ollama synthesis hook.
- **Enterprise Auth & RBAC (`backend/app/security.py`)**: PBKDF2-HMAC-SHA256 (`120k` rounds), HS256 JWT (`PyJWT`), 4-tier roles (`owner > admin > member > viewer`), and single-reveal revocable `nxs_live_*` SHA-256 API keys.
- **Hardened API Boundaries**: Pydantic v2 `StrictSchema` (`extra="forbid"`), sliding-window HTTP `429` + `Retry-After` limiter, 5 MB UTF-8 upload check, strict CSP headers, and sanitized 500 handler.
- **Interactive React 18 + TS UI (`frontend/`)**: Streaming chat, clickable citation pills with Source Chunk Inspector drawer, Hybrid Search Debugger with score bars, RBAC & API Key management, SVG Analytics, and Dark/Light themes.

## Architecture & Docs
- [Architecture Overview & Mermaid Diagram](docs/ARCHITECTURE.md)
- [ADR-001: Hybrid BM25 + Hashed Vector Retrieval](docs/adr/001-hybrid-rrf-retrieval.md)
- [Security Policy](SECURITY.md)

## Architecture

```mermaid
flowchart LR
    UI[React 18 + TypeScript] -->|JWT / API key| API[FastAPI]
    API --> RBAC[Workspace RBAC]
    API --> RAG[BM25 + hashed vectors + RRF]
    RAG --> Gate{Confidence gate}
    Gate -->|grounded| Stream[SSE streaming + citations]
    Gate -->|weak evidence| Refuse[insufficient_evidence]
    API --> DB[(SQLAlchemy store)]
```

## Quick Start & Verification
```bash
# Backend tests (JWT, RBAC, RAG, SSE streaming, API keys, rate limiter)
cd backend && pip install -r requirements.txt && pytest -v

# Retrieval accuracy benchmark (Recall@3, MRR, NDCG@3, hallucination gate)
python scripts/eval_rag.py

# Frontend TypeScript check & Vite bundle
cd frontend && npm install && npm run build
```

## Repository layout

```text
backend/    FastAPI app (auth, RBAC, hybrid RAG, SSE chat) + pytest suite
frontend/   React 18 + TypeScript workspace UI (Vite)
scripts/    retrieval evaluation (Recall@k, MRR, NDCG)
deploy/     nginx configuration
docs/       architecture overview and ADRs
```
