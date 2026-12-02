"""On-disk index files: chunk metadata (JSON) + normalized embedding matrix (NumPy).

These files are the persistent output of ingestion. At query time they are loaded into a
Qdrant collection (see retrieval.py).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np


@dataclass
class Chunk:
    id: str
    text: str        # body text shown to the LLM
    source: str      # file name, e.g. 03_fee_structure.md
    title: str       # document title
    section: str     # section heading
    category: str    # undergraduate | graduate | fees_scholarships | admission_tests | general

    @property
    def label(self) -> str:
        return f"{self.title} › {self.section}"


class VectorStore:
    def __init__(self, chunks: list[Chunk], embeddings, meta: dict | None = None):
        matrix = np.asarray(embeddings, dtype=np.float32)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        self.matrix = matrix / norms
        self.chunks = chunks
        self.meta = meta or {}

    def __len__(self) -> int:
        return len(self.chunks)

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        np.save(directory / "embeddings.npy", self.matrix)
        payload = {"meta": self.meta, "chunks": [asdict(c) for c in self.chunks]}
        (directory / "chunks.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> "VectorStore":
        payload = json.loads((directory / "chunks.json").read_text(encoding="utf-8"))
        chunks = [Chunk(**c) for c in payload["chunks"]]
        return cls(chunks, np.load(directory / "embeddings.npy"), payload.get("meta"))

    @staticmethod
    def exists(directory: Path) -> bool:
        return (directory / "chunks.json").exists() and (directory / "embeddings.npy").exists()
