# Nexus AI Workspace — Multi-Tenant Hybrid RAG SaaS Platform

Enterprise knowledge workspace combining **BM25 lexical search**, **256-dim hashed n-gram vector embeddings**, and **Reciprocal Rank Fusion (RRF)** with citation-grounded synthesis, multi-tenant RBAC, and scoped API keys.

## Key Engineering Features
- **Hybrid RAG Engine (`backend/app/rag.py`)**: Sliding-window paragraph/word chunker, BM25 (`k1=1.5, b=0.75`), normalized NumPy hashed unigram/bigram/char-3gram vectors, RRF (`k=60`), and a `0.22` minimum confidence gate that returns explicit insufficient-evidence responses instead of hallucinating. Optional local Ollama synthesis hook (`use_local_llm=true`) with automatic extractive fallback.
- **Multi-Tenant Auth & RBAC (`backend/app/security.py`)**: PBKDF2-HMAC-SHA256 (`120,000` iterations, per-user salt), HS256 JWT (`PyJWT`), 4-tier workspace roles (`owner > admin > member > viewer`), and SHA-256 hashed workspace API keys (`nxs_live_*`, displayed once on creation, revocable).
- **Security Controls**: Explicit CORS origin allowlist, `StrictSchema` (`extra="forbid"`), sliding-window rate limiter returning HTTP `429` + `Retry-After`, security response headers (`CSP`, `nosniff`, `DENY`), 5 MB UTF-8 upload guard, and sanitized HTTP 500 handler.
- **Full-Stack React 18 + TypeScript UI (`frontend/`)**: Grounded Chat with clickable citation pills and Source Chunk Inspector drawer, Knowledge Base ingestion & Hybrid Search Debugger showing BM25/Cosine/RRF scores, RBAC & API Key management, SVG Analytics dashboard, and Dark/Light theme toggle.

## Quick Start (Local)

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Tests
```bash
cd backend
pytest -v
```

```bash
cd frontend
npm run build
```

## Environment Variables
Copy `.env.example` to `.env` before production deployment and set a strong `APP_SECRET_KEY`.
