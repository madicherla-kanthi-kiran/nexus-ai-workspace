import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Iterable

import httpx
import numpy as np

from app.config import get_settings

EMBED_DIM = 256
INSUFFICIENT_EVIDENCE_CONFIDENCE = 0.22
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "he",
    "in", "is", "it", "its", "of", "on", "or", "that", "the", "to", "was", "were",
    "will", "with", "what", "when", "where", "which", "who", "why", "how", "does",
    "do", "can", "could", "should", "would", "about", "this", "these", "those",
}

TOKEN_RE = re.compile(r"[a-z0-9_+-]+")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass
class ChunkRecord:
    chunk_id: int
    document_id: int
    document_title: str
    chunk_index: int
    content: str
    embedding: np.ndarray


@dataclass
class RetrievalHit:
    chunk_id: int
    document_id: int
    document_title: str
    chunk_index: int
    content: str
    bm25_score: float
    vector_score: float
    rrf_score: float
    confidence: float


def tokenize(text: str, remove_stopwords: bool = True) -> list[str]:
    tokens = TOKEN_RE.findall(text.lower())
    if not remove_stopwords:
        return tokens
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def clean_document_text(raw_text: str) -> str:
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in normalized.split("\n")]
    return "\n".join(lines).strip()


def chunk_text(text: str, max_words: int = 110, overlap_words: int = 24) -> list[str]:
    cleaned = clean_document_text(text)
    if not cleaned:
        return []
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    units: list[str] = []
    for para in paragraphs:
        words = para.split()
        if len(words) <= max_words:
            units.append(para)
        else:
            step = max(1, max_words - overlap_words)
            for idx in range(0, len(words), step):
                slice_words = words[idx : idx + max_words]
                units.append(" ".join(slice_words))
                if idx + max_words >= len(words):
                    break

    chunks: list[str] = []
    current_words: list[str] = []
    for unit in units:
        unit_words = unit.split()
        if current_words and len(current_words) + len(unit_words) > max_words:
            chunks.append(" ".join(current_words))
            tail = current_words[-overlap_words:] if overlap_words > 0 else []
            current_words = tail + unit_words
        else:
            current_words.extend(unit_words)
    if current_words:
        chunks.append(" ".join(current_words))
    return chunks


def _stable_bucket(feature: str) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest[:4], "little")
    sign = 1.0 if (digest[4] & 1) == 0 else -1.0
    return val % EMBED_DIM, sign


def compute_embedding(text: str) -> list[float]:
    vec = np.zeros(EMBED_DIM, dtype=np.float32)
    words = tokenize(text, remove_stopwords=False)
    for word in words:
        idx, sign = _stable_bucket(f"w:{word}")
        vec[idx] += sign * (1.2 if word not in STOPWORDS else 0.35)
        padded = f"^{word}$"
        if len(padded) >= 3:
            for i in range(len(padded) - 2):
                tri = padded[i : i + 3]
                t_idx, t_sign = _stable_bucket(f"c3:{tri}")
                vec[t_idx] += t_sign * 0.45
    for i in range(len(words) - 1):
        bi = f"{words[i]}_{words[i + 1]}"
        b_idx, b_sign = _stable_bucket(f"b:{bi}")
        vec[b_idx] += b_sign * 0.9
    norm = float(np.linalg.norm(vec))
    if norm > 1e-8:
        vec /= norm
    return [round(float(x), 6) for x in vec]


def hybrid_search(query: str, records: Iterable[ChunkRecord], top_k: int = 5) -> list[RetrievalHit]:
    record_list = list(records)
    if not record_list or not query.strip():
        return []

    query_tokens = tokenize(query, remove_stopwords=True)
    if not query_tokens:
        query_tokens = tokenize(query, remove_stopwords=False)
    if not query_tokens:
        return []

    query_vec = np.array(compute_embedding(query), dtype=np.float32)
    doc_tokens_list = [tokenize(rec.content, remove_stopwords=True) for rec in record_list]
    n_docs = len(record_list)
    avgdl = sum(len(dt) for dt in doc_tokens_list) / max(1, n_docs)

    df: Counter[str] = Counter()
    for dt in doc_tokens_list:
        for tok in set(dt):
            df[tok] += 1

    k1 = 1.5
    b = 0.75
    bm25_scores: list[float] = []
    vec_scores: list[float] = []
    overlap_ratios: list[float] = []

    query_lower = query.strip().lower()
    unique_q = set(query_tokens)

    for rec, doc_tokens in zip(record_list, doc_tokens_list):
        tf = Counter(doc_tokens)
        dl = max(1, len(doc_tokens))
        bm25 = 0.0
        for qt in query_tokens:
            freq = tf.get(qt, 0)
            if freq == 0:
                continue
            idf = math.log((n_docs - df[qt] + 0.5) / (df[qt] + 0.5) + 1.0)
            denom = freq + k1 * (1.0 - b + b * (dl / max(1.0, avgdl)))
            bm25 += idf * ((freq * (k1 + 1.0)) / max(1e-8, denom))
        if query_lower in rec.content.lower():
            bm25 += 1.5
        bm25_scores.append(bm25)

        cos = float(np.dot(query_vec, rec.embedding)) if rec.embedding.size == EMBED_DIM else 0.0
        vec_scores.append(max(0.0, cos))

        matched = len(unique_q.intersection(doc_tokens))
        overlap_ratios.append(matched / max(1, len(unique_q)))

    bm25_order = sorted(range(n_docs), key=lambda i: bm25_scores[i], reverse=True)
    vec_order = sorted(range(n_docs), key=lambda i: vec_scores[i], reverse=True)
    bm25_rank = {idx: rank + 1 for rank, idx in enumerate(bm25_order)}
    vec_rank = {idx: rank + 1 for rank, idx in enumerate(vec_order)}

    max_bm25 = max(bm25_scores) if bm25_scores else 0.0
    rrf_k = 60.0
    hits: list[RetrievalHit] = []
    for i, rec in enumerate(record_list):
        rrf = (1.0 / (rrf_k + bm25_rank[i])) + (1.0 / (rrf_k + vec_rank[i]))
        norm_bm25 = (bm25_scores[i] / max_bm25) if max_bm25 > 0 else 0.0
        confidence = min(
            1.0,
            0.45 * overlap_ratios[i] + 0.35 * vec_scores[i] + 0.20 * min(1.0, bm25_scores[i] / 2.5),
        )
        if bm25_scores[i] == 0.0 and overlap_ratios[i] == 0.0 and vec_scores[i] < 0.25:
            confidence *= 0.35
        hits.append(
            RetrievalHit(
                chunk_id=rec.chunk_id,
                document_id=rec.document_id,
                document_title=rec.document_title,
                chunk_index=rec.chunk_index,
                content=rec.content,
                bm25_score=round(bm25_scores[i], 4),
                vector_score=round(vec_scores[i], 4),
                rrf_score=round(rrf + 0.005 * norm_bm25, 5),
                confidence=round(confidence, 4),
            )
        )

    hits.sort(key=lambda h: (h.confidence > 0.15, h.rrf_score, h.confidence), reverse=True)
    return hits[:top_k]


def _pick_relevant_sentences(query: str, text: str, max_sentences: int = 2) -> str:
    q_terms = set(tokenize(query, remove_stopwords=True))
    sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]
    if not sentences:
        return text[:240]
    scored = []
    for idx, sent in enumerate(sentences):
        s_terms = set(tokenize(sent, remove_stopwords=True))
        overlap = len(q_terms.intersection(s_terms))
        scored.append((overlap, -idx, sent))
    scored.sort(reverse=True)
    chosen = [item[2] for item in scored[:max_sentences]]
    return " ".join(chosen)


def _try_ollama_synthesis(query: str, context_blocks: list[str]) -> str | None:
    settings = get_settings()
    prompt = (
        "Answer strictly using ONLY the numbered sources below. Cite claims inline as [1], [2]. "
        "If the sources do not contain the answer, state that clearly.\n\n"
        + "\n\n".join(context_blocks)
        + f"\n\nQuestion: {query}\nAnswer:"
    )
    try:
        resp = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/generate",
            json={"model": settings.ollama_model, "prompt": prompt, "stream": False},
            timeout=3.5,
        )
        if resp.status_code == 200:
            data = resp.json()
            text = (data.get("response") or "").strip()
            if text:
                return text
    except httpx.HTTPError:
        return None
    return None


def synthesize_grounded_answer(
    query: str,
    hits: list[RetrievalHit],
    use_local_llm: bool = False,
) -> tuple[str, list[dict], bool, str]:
    strong_hits = [h for h in hits if h.confidence >= INSUFFICIENT_EVIDENCE_CONFIDENCE]
    if not strong_hits:
        return (
            "Insufficient evidence in the active workspace knowledge base to answer this reliably. "
            "Upload relevant documentation or adjust your query terms.",
            [],
            False,
            "insufficient_evidence",
        )

    top_hits = strong_hits[:3]
    citations: list[dict] = []
    context_blocks: list[str] = []
    summary_parts: list[str] = []

    for idx, hit in enumerate(top_hits, start=1):
        snippet = _pick_relevant_sentences(query, hit.content, max_sentences=2)
        citations.append(
            {
                "citation_index": idx,
                "chunk_id": hit.chunk_id,
                "document_id": hit.document_id,
                "document_title": hit.document_title,
                "score": hit.confidence,
                "snippet": snippet,
            }
        )
        context_blocks.append(f"[{idx}] ({hit.document_title}): {hit.content}")
        summary_parts.append(f"[{idx}] From **{hit.document_title}**: {snippet}")

    if use_local_llm:
        ollama_answer = _try_ollama_synthesis(query, context_blocks)
        if ollama_answer:
            return ollama_answer, citations, True, "ollama_local"

    answer = (
        f"Based on {len(citations)} grounded source chunk(s) in your workspace:\n\n"
        + "\n\n".join(summary_parts)
    )
    return answer, citations, True, "extractive_grounded"


def parse_embedding(embedding_json: str) -> np.ndarray:
    try:
        return np.array(json.loads(embedding_json), dtype=np.float32)
    except (json.JSONDecodeError, TypeError, ValueError):
        return np.zeros(EMBED_DIM, dtype=np.float32)


SAMPLE_DOCUMENTS = [
    {
        "title": "Hybrid RAG Retrieval Architecture",
        "source_type": "markdown",
        "content": (
            "# Hybrid RAG Retrieval Architecture\n\n"
            "Nexus AI Workspace combines BM25 lexical scoring with 256-dimensional hashed n-gram vector embeddings "
            "and fuses candidate rankings via Reciprocal Rank Fusion (RRF, k=60).\n\n"
            "To prevent unsupported claims, the synthesis gate requires a minimum confidence score of 0.22 before "
            "producing an answer. Every generated statement includes numbered citations such as [1] linked to the exact "
            "document chunk ID stored in SQLite WAL or PostgreSQL."
        ),
    },
    {
        "title": "Enterprise RBAC & API Key Security Spec",
        "source_type": "markdown",
        "content": (
            "# Enterprise RBAC & API Key Security\n\n"
            "Access control is scoped per workspace using four hierarchical roles: owner, admin, member, and viewer. "
            "Owners and admins can invite teammates, change workspace roles, and mint or revoke programmatic API keys.\n\n"
            "API keys use the nxs_live_ prefix, return the raw secret exactly once upon creation, and persist only "
            "a SHA-256 hash in the database. Passwords use PBKDF2-HMAC-SHA256 with 120,000 iterations and per-user salts."
        ),
    },
    {
        "title": "Production Deployment & Rate Limiting Runbook",
        "source_type": "markdown",
        "content": (
            "# Production Deployment & Rate Limiting\n\n"
            "All workspace API endpoints enforce a sliding-window rate limiter returning HTTP 429 with a Retry-After "
            "header when limits are exceeded. Uploads are strictly bounded at 5 MB and validated for UTF-8 encoding.\n\n"
            "SQLite runs in WAL mode with foreign keys enabled by default, and can be switched to PostgreSQL via the "
            "DATABASE_URL environment variable without code changes."
        ),
    },
]
