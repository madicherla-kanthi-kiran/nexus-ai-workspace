# Changelog

## [1.1.0] — SSE Streaming & Retrieval Benchmark Suite
- Added `POST /api/workspaces/{ws_id}/chat/stream` emitting real-time SSE `meta`, `delta`, and `done` events.
- Added deterministic IR evaluation benchmark (`scripts/eval_rag.py`: `Recall@3 1.0`, `MRR 1.0`, `NDCG@3 1.0`).
- Added animated chat/card transitions, confidence score bars, `docs/ARCHITECTURE.md`, `docs/adr/`, `SECURITY.md`, `Makefile`, and `deploy/nginx.conf`.
