"""Deterministic Hybrid RAG retrieval & citation gate benchmark for Nexus AI Workspace."""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import numpy as np
from app.rag import ChunkRecord, SAMPLE_DOCUMENTS, chunk_text, compute_embedding, hybrid_search, synthesize_grounded_answer


BENCHMARK_QUERIES = [
    ("Reciprocal Rank Fusion confidence gate 0.22", "Hybrid RAG Retrieval Architecture"),
    ("SHA-256 hash nxs_live_ API key PBKDF2", "Enterprise RBAC & API Key Security Spec"),
    ("sliding-window rate limiter 429 5 MB SQLite WAL", "Production Deployment & Rate Limiting Runbook"),
]


def main() -> None:
    records: list[ChunkRecord] = []
    cid = 1
    for did, doc in enumerate(SAMPLE_DOCUMENTS, start=1):
        for cidx, chunk in enumerate(chunk_text(doc["content"])):
            emb = np.array(compute_embedding(chunk), dtype=np.float32)
            records.append(
                ChunkRecord(
                    chunk_id=cid,
                    document_id=did,
                    document_title=doc["title"],
                    chunk_index=cidx,
                    content=chunk,
                    embedding=emb,
                )
            )
            cid += 1

    mrr_sum = 0.0
    hits_at_3 = 0
    ndcg_sum = 0.0
    latencies: list[float] = []

    for query, expected_title in BENCHMARK_QUERIES:
        t0 = time.perf_counter()
        hits = hybrid_search(query, records, top_k=3)
        _ans, _cites, grounded, _mode = synthesize_grounded_answer(query, hits)
        latencies.append((time.perf_counter() - t0) * 1000.0)
        assert grounded is True

        seen_titles: list[str] = []
        for h in hits:
            if h.document_title not in seen_titles:
                seen_titles.append(h.document_title)

        if expected_title in seen_titles:
            rank = seen_titles.index(expected_title) + 1
            mrr_sum += 1.0 / rank
            if rank <= 3:
                hits_at_3 += 1
                ndcg_sum += 1.0 / math.log2(rank + 1)

    # Off-topic query must refuse to hallucinate
    off_hits = hybrid_search("sourdough bread oven temperature recipe", records, top_k=3)
    _, _, off_grounded, off_mode = synthesize_grounded_answer("sourdough bread oven temperature recipe", off_hits)
    assert off_grounded is False and off_mode == "insufficient_evidence"

    n = len(BENCHMARK_QUERIES)
    report = {
        "indexed_chunks": len(records),
        "queries": n,
        "recall_at_3": round(hits_at_3 / n, 4),
        "mrr": round(mrr_sum / n, 4),
        "ndcg_at_3": round(ndcg_sum / n, 4),
        "hallucination_guard": "verified_insufficient_evidence",
        "avg_latency_ms": round(sum(latencies) / n, 3),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
