# Benchmarks

Measured locally on 2026-12-21 (Python 3.12, single machine, synthetic/local workloads). These are reproducibility checks, not production capacity claims; rerun the command on your hardware before quoting a number.

`python scripts/eval_rag.py`

```json
{"indexed_chunks": 3, "queries": 3, "recall_at_3": 1.0, "mrr": 1.0, "ndcg_at_3": 1.0, "hallucination_guard": "verified_insufficient_evidence", "avg_latency_ms": 0.572}
```

Three chunks and three queries prove the pipeline and the insufficient-evidence gate, not retrieval quality at scale. Backend test suite: `9 passed in 1.77s` (`python -m pytest backend/tests -q`).
