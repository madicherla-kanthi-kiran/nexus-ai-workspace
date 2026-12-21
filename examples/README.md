# Examples

- `python scripts/eval_rag.py` — deterministic retrieval evaluation (Recall@3, MRR, NDCG@3, insufficient-evidence gate); results in docs/BENCHMARKS.md.
- Backend: `python -m pytest backend/tests -q` — auth/RBAC, chat API keys, hybrid RAG, rate limiting and SSE streaming.
- Full stack: see docker-compose.yml and the README quickstart.
