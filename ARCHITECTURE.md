# Architecture — Nexus AI Workspace

## System Overview
1. **API Layer (`backend/app/routers/`)**: FastAPI routers enforce role checks via `assert_workspace_role()` or workspace-scoped `X-API-Key` validation via `resolve_chat_actor()`.
2. **Persistence (`backend/app/db.py`, `models.py`)**: SQLAlchemy 2.x targeting SQLite WAL (`PRAGMA foreign_keys=ON`) by default for zero-dependency portability, and compatible with PostgreSQL via `DATABASE_URL`.
3. **Retrieval Pipeline (`backend/app/rag.py`)**:
   - Ingest -> clean -> overlap chunk (`110` words / `24` overlap) -> `256`-d float32 vector embedding stored per chunk.
   - Query -> parallel BM25 + cosine vector scoring -> RRF (`k=60`) rank fusion -> `0.22` evidence gate -> numbered `[1][2][3]` grounded citations.
4. **Frontend (`frontend/src/`)**: Single-page React 18 + Vite + TypeScript dashboard communicating strictly over `/api/*` with Bearer JWT.
