# Architecture — Nexus AI Workspace

```mermaid
flowchart TB
    UI[React 18 + TypeScript SPA] -->|Bearer JWT / SSE| API[FastAPI Security & Rate Limit Middleware]
    SDK[Automation Clients] -->|X-API-Key SHA-256| API
    API --> AUTH[Auth & 4-Tier Workspace RBAC]
    API --> ING[Chunker + 256-d Vectorizer]
    API --> RAG[BM25 + Cosine Vector + RRF k=60]
    RAG -->|Confidence >= 0.22| CIT[Cited Synthesis + SSE Stream / Optional Ollama]
    RAG -->|Confidence < 0.22| GUARD[Insufficient Evidence Gate]
    AUTH & ING & CIT --> DB[(SQLAlchemy 2.x · SQLite WAL / PostgreSQL)]
```

## Subsystems
1. **`backend/app/routers/`**: Tenant-scoped FastAPI routers (`auth`, `workspaces`, `documents`, `chat` including `/chat/stream` SSE, `api_keys`, `analytics`).
2. **`backend/app/rag.py`**: Deterministic hybrid lexical+vector IR pipeline, RRF rank fusion, and strict citation threshold (`0.22`) preventing ungrounded generation.
3. **`frontend/src/`**: Streaming chat workspace, clickable citation chunk drawer, hybrid score bars (`BM25`, `Cosine`, `RRF`), RBAC/API key manager, and SVG analytics charts.
