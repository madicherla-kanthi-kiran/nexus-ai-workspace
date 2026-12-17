# Contributing & Engineering Standards

1. Create a feature branch from `main`.
2. Verify backend tests (`cd backend && pytest -v`), retrieval benchmark (`python scripts/eval_rag.py`), and frontend build (`cd frontend && npm run build`).
3. Update `docs/adr/` for retrieval, auth, or schema changes.
