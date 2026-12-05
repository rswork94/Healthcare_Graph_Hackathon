"""Embedding models behind LangChain's ``Embeddings`` interface (Step 4).

``fastembed`` serves ``BAAI/bge-base-en-v1.5`` from ONNX: 768 dimensions,
unit-normalized, no PyTorch. ``hash`` is a deterministic stand-in for tests and
mock mode: no download, and texts that share words get similar vectors, which is
enough to exercise retrieval logic without pretending to be a real model.
"""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
import threading
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
from langchain_core.embeddings import Embeddings

from hcgraph.config import Settings, get_settings

_WORD = re.compile(r"[a-z0-9]+(?:[.\-/][a-z0-9]+)*")


class HashEmbeddings(Embeddings):
    """Hashed bag of words and word pairs, L2-normalized. Deterministic across runs and machines."""

    model_id = "hash-bow-v1"

    def __init__(self, dim: int = 768) -> None:
        self.dim = dim

    def _bucket(self, token: str) -> tuple[int, float]:
        digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        return value % self.dim, 1.0 if (value >> 63) & 1 else -1.0

    def _embed(self, text: str) -> list[float]:
        vector = np.zeros(self.dim, dtype=np.float32)
        words = _WORD.findall(text.lower())
        for word in words:
            index, sign = self._bucket(word)
            vector[index] += sign
        for first, second in pairwise(words):
            index, sign = self._bucket(first + " " + second)
            vector[index] += 0.5 * sign
        norm = float(np.linalg.norm(vector))
        if norm == 0.0:
            vector[0] = 1.0
            norm = 1.0
        return [float(x) for x in vector / norm]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class FastEmbedEmbeddings(Embeddings):
    """bge-base-en-v1.5 through fastembed. The model loads on first use and is shared."""

    def __init__(self, model_name: str, cache_dir: str, threads: int, dim: int) -> None:
        self.model_name = model_name
        self.model_id = model_name
        self.dim = dim
        self._cache_dir = cache_dir
        self._threads = threads
        self._model: Any = None
        self._lock = threading.Lock()

    def _load(self) -> Any:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from fastembed import TextEmbedding

                    self._model = TextEmbedding(
                        model_name=self.model_name, cache_dir=self._cache_dir, threads=self._threads
                    )
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = list(self._load().embed(texts, batch_size=16))
        return [[float(x) for x in v] for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        # Spike 1: fastembed's query_embed adds no instruction for this model, so
        # queries and passages share one path. The M4 ablation decides whether to
        # prepend the bge retrieval instruction.
        return self.embed_documents([text])[0]


class CachedEmbeddings(Embeddings):
    """Document vectors remembered on disk by content hash, so unchanged text is not embedded again.

    For ingest: a second run over a corpus that changed in one document embeds
    only what changed. ``embed_query`` goes straight to the model and nothing
    derived from a query is written to disk.
    """

    def __init__(self, inner: Embeddings, path: Path, model_id: str) -> None:
        self._inner = inner
        self._path = path
        self._model_id = model_id
        self._vectors: dict[str, np.ndarray[Any, np.dtype[np.float32]]] | None = None
        self._lock = threading.Lock()
        self.computed = 0
        self.reused = 0

    def _key(self, text: str) -> str:
        return hashlib.sha256(f"{self._model_id}\n{text}".encode()).hexdigest()

    def _load(self) -> dict[str, np.ndarray[Any, np.dtype[np.float32]]]:
        if self._vectors is None:
            self._vectors = {}
            if self._path.exists():
                try:
                    with np.load(self._path, allow_pickle=False) as arrays:
                        keys = [str(k) for k in arrays["keys"].tolist()]
                        matrix = np.asarray(arrays["vectors"], dtype=np.float32)
                    self._vectors = dict(zip(keys, matrix, strict=True))
                except (OSError, ValueError, KeyError):
                    # An unreadable cache costs time, not correctness: start again.
                    self._vectors = {}
        return self._vectors

    def _save(self, vectors: dict[str, np.ndarray[Any, np.dtype[np.float32]]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=self._path.parent, suffix=".npz")
        os.close(handle)
        keys = sorted(vectors)
        np.savez(temporary, keys=np.array(keys, dtype=np.str_), vectors=np.stack([vectors[k] for k in keys]))
        os.replace(temporary, self._path)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        with self._lock:
            known = self._load()
            keys = [self._key(text) for text in texts]
            missing: dict[str, str] = {k: t for k, t in zip(keys, texts, strict=True) if k not in known}
            if missing:
                rows = self._inner.embed_documents(list(missing.values()))
                for key, row in zip(missing, rows, strict=True):
                    known[key] = np.asarray(row, dtype=np.float32)
                self._save(known)
            self.computed += len(missing)
            self.reused += len(texts) - len(missing)
            return [known[key].tolist() for key in keys]

    def embed_query(self, text: str) -> list[float]:
        return self._inner.embed_query(text)


_instances: dict[tuple[str, str, int], Embeddings] = {}


def build_embeddings(settings: Settings | None = None) -> Embeddings:
    """The configured embedding model (one shared instance per configuration)."""
    cfg = settings or get_settings()
    key = (cfg.embedding_backend, cfg.embedding_model, cfg.embedding_dim)
    if key not in _instances:
        if cfg.embedding_backend == "hash":
            _instances[key] = HashEmbeddings(cfg.embedding_dim)
        else:
            _instances[key] = FastEmbedEmbeddings(
                cfg.embedding_model, str(cfg.embedding_cache_dir), cfg.embedding_threads, cfg.embedding_dim
            )
    return _instances[key]


def embedding_model_id(settings: Settings | None = None) -> str:
    """Stamped on every index: an index refuses to load under a different model."""
    cfg = settings or get_settings()
    return HashEmbeddings.model_id if cfg.embedding_backend == "hash" else cfg.embedding_model
