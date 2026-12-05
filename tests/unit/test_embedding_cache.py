"""The content-hash cache in front of the embedding model (used by ingest)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from langchain_core.embeddings import Embeddings

from hcgraph.llm.embeddings import CachedEmbeddings, HashEmbeddings


class Counting(Embeddings):
    """Hashed vectors, with a record of every text the model was asked to embed."""

    def __init__(self) -> None:
        self._inner = HashEmbeddings(32)
        self.documents: list[str] = []
        self.queries: list[str] = []

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.documents.extend(texts)
        return self._inner.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        self.queries.append(text)
        return self._inner.embed_query(text)


def test_only_new_text_reaches_the_model(tmp_path: Path) -> None:
    model = Counting()
    cached = CachedEmbeddings(model, tmp_path / "cache" / "vectors.npz", "model-a")
    first = cached.embed_documents(["warfarin", "amiodarone", "warfarin"])
    assert model.documents == ["warfarin", "amiodarone"]
    assert first[0] == first[2]
    assert (cached.computed, cached.reused) == (2, 1)

    second = cached.embed_documents(["amiodarone", "digoxin"])
    assert model.documents == ["warfarin", "amiodarone", "digoxin"]
    assert second[0] == first[1]
    assert (cached.computed, cached.reused) == (3, 2)


def test_vectors_match_the_model_and_survive_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "vectors.npz"
    texts = ["metformin is contraindicated in severe renal impairment", "apixaban"]
    expected = np.asarray(HashEmbeddings(32).embed_documents(texts), dtype=np.float32)

    CachedEmbeddings(Counting(), path, "model-a").embed_documents(texts)
    model = Counting()
    reopened = CachedEmbeddings(model, path, "model-a")
    # Asked in the other order, to show rows are looked up by content and not by position.
    rows = reopened.embed_documents(list(reversed(texts)))
    assert model.documents == []
    assert (reopened.computed, reopened.reused) == (0, 2)
    np.testing.assert_array_equal(np.asarray(rows, dtype=np.float32), expected[::-1])


def test_another_model_does_not_reuse_the_vectors(tmp_path: Path) -> None:
    path = tmp_path / "vectors.npz"
    CachedEmbeddings(Counting(), path, "model-a").embed_documents(["warfarin"])
    model = Counting()
    other = CachedEmbeddings(model, path, "model-b")
    other.embed_documents(["warfarin"])
    assert model.documents == ["warfarin"]
    assert (other.computed, other.reused) == (1, 0)


def test_queries_are_never_written_to_disk(tmp_path: Path) -> None:
    path = tmp_path / "vectors.npz"
    model = Counting()
    cached = CachedEmbeddings(model, path, "model-a")
    cached.embed_query("does this patient need a dose change")
    cached.embed_query("does this patient need a dose change")
    assert model.queries == ["does this patient need a dose change"] * 2
    assert not path.exists()
    assert (cached.computed, cached.reused) == (0, 0)


def test_an_unreadable_cache_file_is_rebuilt(tmp_path: Path) -> None:
    path = tmp_path / "vectors.npz"
    path.write_bytes(b"not an archive")
    model = Counting()
    cached = CachedEmbeddings(model, path, "model-a")
    rows = cached.embed_documents(["warfarin"])
    assert model.documents == ["warfarin"]
    assert rows == HashEmbeddings(32).embed_documents(["warfarin"])
    # The rebuilt file is readable again.
    again = Counting()
    CachedEmbeddings(again, path, "model-a").embed_documents(["warfarin"])
    assert again.documents == []
