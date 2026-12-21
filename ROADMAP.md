# Roadmap

Multi-tenant RAG workspace: hybrid BM25 + vector search with rank fusion,
role-based access, API keys and streaming answers. FastAPI, SQLAlchemy,
React/TypeScript, 9 tests.

## Now
- Tenant-isolation tests: one tenant must never retrieve another tenant's
  documents, including through search, chat and API keys.
- API key rotation without downtime.

## Next
- Retrieval evaluation set with recall@k reported per release.
- Document ingestion progress and failure reporting in the UI.

## Later
- Per-tenant usage limits and audit export.

## Not planned
- Single-tenant shortcuts that weaken the isolation model.
