"""RAG Retrieval Engine: hybrid search (Qdrant dense + BM25 keyword) fused with
reciprocal rank fusion, then reranked.

Pipeline for one query:
  1. Query processing  - tokenize for BM25; the caller supplies the query embedding.
  2. Hybrid search     - top-N from Qdrant (cosine) and top-N from BM25, merged with RRF.
  3. Reranking         - candidates re-scored with dense similarity + normalized BM25
                         + a small boost for the calling agent's document categories.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

import numpy as np
from qdrant_client import QdrantClient, models

from . import config
from .vector_store import Chunk, VectorStore

COLLECTION = "admissions_kb"
CANDIDATES = 12   # per search method, before fusion
RRF_K = 60

_STOPWORDS = set("""a an the and or of to in on for at by with from is are was were be been do does
did what which who whom when where why how can could i my me we our you your it its this that these
those there their they he she his her as if than then so not no yes about into per any all each will
would should may might must shall have has had get got""".split())


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())
    return [t for t in tokens if t not in _STOPWORDS]


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.docs = [Counter(d) for d in docs]
        self.lengths = [len(d) for d in docs]
        self.avg_len = sum(self.lengths) / max(len(docs), 1)
        df = Counter(term for d in docs for term in set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.k1, self.b = k1, b

    def scores(self, query: list[str]) -> np.ndarray:
        out = np.zeros(len(self.docs), dtype=np.float32)
        for i, (tf, length) in enumerate(zip(self.docs, self.lengths)):
            s = 0.0
            for term in query:
                if term in tf:
                    f = tf[term]
                    s += self.idf[term] * f * (self.k1 + 1) / (
                        f + self.k1 * (1 - self.b + self.b * length / self.avg_len))
            out[i] = s
        return out


@dataclass
class SearchResult:
    chunk: Chunk
    similarity: float   # dense cosine similarity (0-1)
    bm25: float         # BM25 score normalized to 0-1 within this query
    score: float        # final rerank score


class HybridRetriever:
    def __init__(self, store: VectorStore):
        self.store = store
        self.chunks = store.chunks
        self.client = QdrantClient(":memory:")  # embedded Qdrant; files on disk are the source
        self.client.create_collection(
            COLLECTION,
            vectors_config=models.VectorParams(size=store.matrix.shape[1],
                                               distance=models.Distance.COSINE))
        self.client.upsert(COLLECTION, points=[
            models.PointStruct(id=i, vector=store.matrix[i].tolist(),
                               payload={"source": c.source, "section": c.section,
                                        "category": c.category})
            for i, c in enumerate(self.chunks)])
        self.bm25 = BM25([tokenize(f"{c.title} {c.section} {c.text}") for c in self.chunks])

    def search(self, query_text: str, query_vector: list[float], top_k: int = config.TOP_K,
               boost_categories: set[str] | None = None) -> list[SearchResult]:
        # --- dense search (Qdrant) ---
        dense_hits = self.client.query_points(COLLECTION, query=query_vector,
                                              limit=CANDIDATES).points
        dense_rank = [h.id for h in dense_hits]
        q = np.asarray(query_vector, dtype=np.float32)
        q /= (np.linalg.norm(q) or 1.0)
        dense_sims = self.store.matrix @ q   # cheap: lets every candidate get a similarity

        # --- keyword search (BM25) ---
        bm25_scores = self.bm25.scores(tokenize(query_text))
        bm25_rank = [int(i) for i in np.argsort(-bm25_scores)[:CANDIDATES] if bm25_scores[i] > 0]
        bm25_max = float(bm25_scores.max()) or 1.0

        # --- reciprocal rank fusion -> candidate set ---
        rrf: dict[int, float] = {}
        for ranking in (dense_rank, bm25_rank):
            for rank, idx in enumerate(ranking):
                rrf[idx] = rrf.get(idx, 0.0) + 1.0 / (RRF_K + rank + 1)
        candidates = sorted(rrf, key=rrf.get, reverse=True)[:CANDIDATES]

        # --- rerank ---
        results = []
        for idx in candidates:
            chunk = self.chunks[idx]
            sim = float(dense_sims[idx])
            kw = float(bm25_scores[idx]) / bm25_max
            score = sim + 0.15 * kw
            if boost_categories and chunk.category in boost_categories:
                score += config.CATEGORY_BOOST
            results.append(SearchResult(chunk, sim, kw, score))
        results.sort(key=lambda r: r.score, reverse=True)
        return results[:top_k]
