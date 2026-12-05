"""Spike 1: bge-base-en-v1.5 through fastembed (ONNX), token counting, and faiss HNSW.

Questions:
- Does fastembed serve BAAI/bge-base-en-v1.5 at 768 dimensions, normalized, on this laptop?
- What is single-query latency? (It decides whether embedding may sit on the hot path.)
- Can we count bge WordPieces to guarantee no chunk is truncated at 512?
- Does faiss IndexHNSWFlat work from a wheel, with IDs, persistence and good recall?
"""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

import faiss
import numpy as np
import tiktoken
from _common import REPO_ROOT, percentiles, timed_ms, write_result
from fastembed import TextEmbedding
from tokenizers import Tokenizer

MODEL = "BAAI/bge-base-en-v1.5"
CACHE = REPO_ROOT / ".cache" / "fastembed"

PASSAGES = [
    "Clarithromycin is a strong CYP3A4 inhibitor and raises simvastatin exposure; the combination is contraindicated.",
    "Apixaban dose is reduced to 2.5 mg twice daily when two of: age 80 or over, weight 60 kg or less, creatinine 1.5 mg/dL or more.",
    "Metformin is contraindicated when eGFR falls below 30 mL/min/1.73m2 and requires review below 45.",
    "Prior authorization is required for PCSK9 inhibitors after documented failure of maximally tolerated statin plus ezetimibe.",
    "ICD-10 code N18.3 denotes chronic kidney disease stage 3; CPT 80053 is a comprehensive metabolic panel.",
    "Under HIPAA Safe Harbor, eighteen identifier types must be removed before data is considered de-identified.",
    "Warfarin with amiodarone raises INR; reduce the warfarin dose by a third to a half and monitor INR weekly.",
    "Step therapy: SGLT2 inhibitors are covered at tier 2 after a trial of metformin unless contraindicated.",
]


def main() -> None:
    result: dict[str, object] = {"model": MODEL}

    load_start = time.perf_counter()
    model = TextEmbedding(model_name=MODEL, cache_dir=str(CACHE), threads=4)
    result["load_s"] = round(time.perf_counter() - load_start, 2)

    info = next(m for m in TextEmbedding.list_supported_models() if m["model"] == MODEL)
    result["artifact"] = {k: info.get(k) for k in ("sources", "model_file", "size_in_GB", "dim")}

    vectors = np.array(list(model.embed(PASSAGES)), dtype=np.float32)
    result["dim"] = int(vectors.shape[1])
    result["norms_min_max"] = [
        round(float(x), 4)
        for x in (np.linalg.norm(vectors, axis=1).min(), np.linalg.norm(vectors, axis=1).max())
    ]

    # Query embedding: does fastembed add the bge retrieval instruction?
    q = "Which statin interacts with clarithromycin?"
    q_vec = np.array(next(iter(model.query_embed(q))), dtype=np.float32)
    p_vec = np.array(next(iter(model.embed([q]))), dtype=np.float32)
    result["query_embed_differs_from_passage_embed"] = bool(not np.allclose(q_vec, p_vec, atol=1e-5))
    sims = vectors @ q_vec
    result["top_passage_for_query"] = PASSAGES[int(np.argmax(sims))][:60]
    result["top_similarity"] = round(float(sims.max()), 4)

    # Latency: single query (hot path) and a batch (ingest)
    samples = [timed_ms(lambda: next(iter(model.query_embed(q + " " + str(i)))))[1] for i in range(60)]
    result["single_query_latency"] = percentiles(samples[10:])
    batch = (PASSAGES * 16)[:128]
    _, batch_ms = timed_ms(lambda: list(model.embed(batch, batch_size=32)))
    result["batch_128_passages_ms"] = round(batch_ms, 1)
    result["passages_per_second"] = round(128 / (batch_ms / 1000), 1)

    # Token counting: tiktoken for context budgets, bge WordPieces for the 512 limit
    enc = tiktoken.get_encoding("cl100k_base")
    tokenizer = model.model.tokenizer
    # The model's own tokenizer truncates at 512, so counting needs an untruncated copy.
    counter = Tokenizer.from_str(tokenizer.to_str())
    counter.no_truncation()
    counter.no_padding()
    long_text = " ".join(PASSAGES) * 3
    result["token_counts"] = {
        "tiktoken_cl100k": len(enc.encode(long_text)),
        "bge_wordpiece_truncated": len(tokenizer.encode(long_text, add_special_tokens=True).ids),
        "bge_wordpiece_untruncated_copy": len(counter.encode(long_text, add_special_tokens=True).ids),
        "tokenizer_truncation": str(tokenizer.truncation),
        "model_tokenizer_still_truncates": tokenizer.truncation is not None,
    }

    # faiss HNSW: IDs, recall versus exact search, persistence
    rng = np.random.default_rng(7)
    n, d = 5000, int(vectors.shape[1])
    base = rng.standard_normal((n, d)).astype(np.float32)
    base /= np.linalg.norm(base, axis=1, keepdims=True)
    queries = base[:200] + 0.05 * rng.standard_normal((200, d)).astype(np.float32)
    queries /= np.linalg.norm(queries, axis=1, keepdims=True)

    hnsw = faiss.IndexHNSWFlat(d, 32, faiss.METRIC_INNER_PRODUCT)
    hnsw.hnsw.efConstruction = 200
    hnsw.hnsw.efSearch = 64
    index = faiss.IndexIDMap2(hnsw)
    ids = np.arange(100_000, 100_000 + n, dtype=np.int64)
    _, build_ms = timed_ms(lambda: index.add_with_ids(base, ids))
    exact = faiss.IndexFlatIP(d)
    exact.add(base)
    k = 10
    _, exact_idx = exact.search(queries, k)

    def recall_at(ef: int) -> float:
        hnsw.hnsw.efSearch = ef
        _, found = index.search(queries, k)
        return round(
            float(np.mean([len(set(a) & set(ids[e])) / k for a, e in zip(found, exact_idx, strict=True)])), 4
        )

    # Random unit vectors in 768-d are the worst case for HNSW (distances concentrate).
    recall_by_ef = {ef: recall_at(ef) for ef in (64, 256, 1024)}
    hnsw.hnsw.efSearch = 256
    _, approx_ids = index.search(queries, k)
    recall = recall_by_ef[256]
    search_samples = [timed_ms(lambda i=i: index.search(queries[i : i + 1], k))[1] for i in range(200)]

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "hnsw.faiss"
        faiss.write_index(index, str(path))
        reloaded = faiss.read_index(str(path))
        _, again = reloaded.search(queries[:5], k)
        persisted_ok = bool((again == approx_ids[:5]).all())
        size_mb = round(path.stat().st_size / 1e6, 2)

    result["faiss_hnsw"] = {
        "version": faiss.__version__,
        "vectors": n,
        "build_ms": round(build_ms, 1),
        "recall_at_10_vs_exact_ef256": recall,
        "recall_at_10_by_efSearch_random_vectors": recall_by_ef,
        "search_latency": percentiles(search_samples),
        "ids_preserved": bool(approx_ids.min() >= 100_000),
        "persist_roundtrip_ok": persisted_ok,
        "index_file_mb": size_mb,
    }
    write_result("s01_embeddings_hnsw", result)


if __name__ == "__main__":
    main()
