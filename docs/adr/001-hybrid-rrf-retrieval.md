# ADR-001: Hybrid BM25 + Hashed Vector Retrieval with RRF Citation Gate

- **Status**: Accepted
- **Context**: Pure dense embeddings require external paid API keys or heavy local model weights that exceed constrained laptop/CI budgets, while pure keyword search fails on morphological variants and phrasing shifts.
- **Decision**: Pair Okapi BM25 (`k1=1.5, b=0.75`) with deterministic `256`-dim signed hashed unigram+bigram+char-3gram vectors and combine rankings via Reciprocal Rank Fusion (`RRF, k=60`), gated behind a `0.22` confidence threshold before citation synthesis.
- **Consequences**: Zero external embedding cost, reproducible CI evaluation (`MRR = 1.0`), and explicit `insufficient_evidence` refusal instead of hallucinations.
