# Failure Modes

Known limits, stated plainly. Each entry says what breaks, why, and what to do instead.

## Retrieval and answers

- **Confidence gate can refuse answerable questions.** Below the 0.22 citation threshold the workspace returns insufficient-evidence instead of synthesising. That is deliberate; lower the threshold only with labelled queries showing precision holds.
- **256-d deterministic vectorizer is lexical.** Synonym-only matches are missed unless BM25 terms overlap. Swap in a hosted embedding model behind the same chunk interface for semantic recall.
- **Small-corpus metrics flatter.** Recall@3/MRR/NDCG of 1.0 on 3 chunks prove plumbing, not quality (see docs/BENCHMARKS.md).

## Runtime

- **SQLite WAL is single-writer.** Concurrent document ingestion serialises; use the PostgreSQL option before multi-instance deployment.
- **SSE streams hold a connection per chat.** Behind a proxy, disable response buffering or deltas arrive in bursts.
- **API keys are bearer secrets.** They are stored SHA-256 hashed, but a leaked key works until revoked from the RBAC/API-key manager.
