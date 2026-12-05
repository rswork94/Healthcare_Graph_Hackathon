"""Spike 4: Cosmos DB vNext emulator, Azurite Blob, and Redis 8, through the real client SDKs.

Questions:
- Cosmos: container partitioned by /hospital_tenant_id with a 768-d cosine DiskANN vector
  index; does VectorDistance work and agree with exact search? Point-read latency?
  Is a request charge (RU) reported? Does the async client work?
- Azurite: container create, upload, download, list, with the current azure-storage-blob.
- Redis 8: HNSW vector index with a tenant TAG filter (semantic cache), plus plain GET/SET latency.

Needs `make up` (docker compose) first.
"""

from __future__ import annotations

import asyncio
import importlib.util
import time
from typing import Any

import numpy as np
import redis
from _common import percentiles, write_result
from azure.cosmos import CosmosClient, PartitionKey
from azure.storage.blob import BlobServiceClient
from redis.commands.search.field import TagField, TextField, VectorField
from redis.commands.search.query import Query

from hcgraph.config import AZURITE_CONNECTION_STRING, COSMOS_EMULATOR_KEY

COSMOS_URL = "http://127.0.0.1:8081"
DIM = 768
N = 600


def unit_vectors(n: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    v = rng.standard_normal((n, DIM)).astype(np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def cosmos_spike() -> dict[str, Any]:
    out: dict[str, Any] = {}
    client = CosmosClient(COSMOS_URL, credential=COSMOS_EMULATOR_KEY)
    db = client.create_database_if_not_exists("hcgraph_spike")
    try:
        db.delete_container("entities")
    except Exception:
        pass
    container = db.create_container(
        id="entities",
        partition_key=PartitionKey(path="/hospital_tenant_id"),
        indexing_policy={
            "indexingMode": "consistent",
            "includedPaths": [{"path": "/*"}],
            "excludedPaths": [{"path": "/embedding/*"}, {"path": '/"_etag"/?'}],
            "vectorIndexes": [{"path": "/embedding", "type": "diskANN"}],
        },
        vector_embedding_policy={
            "vectorEmbeddings": [
                {"path": "/embedding", "dataType": "float32", "distanceFunction": "cosine", "dimensions": DIM}
            ]
        },
    )
    props = container.read()
    out["vector_policy_stored"] = props.get("vectorEmbeddingPolicy", {}).get("vectorEmbeddings", [{}])[0]
    out["vector_index_stored"] = props.get("indexingPolicy", {}).get("vectorIndexes")

    vectors = unit_vectors(N, 11)
    tenants = ["hosp_alpha", "hosp_beta"]
    start = time.perf_counter()
    for i, vec in enumerate(vectors):
        container.upsert_item(
            {
                "id": f"drug:rxnorm:{i}",
                "hospital_tenant_id": tenants[i % 2],
                "type": "Drug",
                "name": f"drug-{i}",
                "adjacency": [
                    {
                        "edge_id": f"e{i}",
                        "relation": "INTERACTS_WITH",
                        "tail_id": f"drug:rxnorm:{(i + 2) % N}",
                        "weight": 0.9,
                    }
                ],
                "chunk_ids": [f"c{i}"],
                "embedding": vec.tolist(),
            }
        )
    out["upsert_600_items_s"] = round(time.perf_counter() - start, 2)

    query_vec = vectors[4] + 0.02 * unit_vectors(1, 99)[0]
    query_vec /= np.linalg.norm(query_vec)
    sql = (
        "SELECT TOP @k c.id, VectorDistance(c.embedding, @v) AS score FROM c "
        "WHERE c.hospital_tenant_id = @t ORDER BY VectorDistance(c.embedding, @v)"
    )
    params = [
        {"name": "@k", "value": 5},
        {"name": "@v", "value": query_vec.tolist()},
        {"name": "@t", "value": "hosp_alpha"},
    ]

    def run() -> list[dict[str, Any]]:
        return list(container.query_items(sql, parameters=params, partition_key="hosp_alpha"))

    rows = run()
    headers = container.client_connection.last_response_headers
    alpha_idx = [i for i in range(N) if i % 2 == 0]
    exact = sorted(alpha_idx, key=lambda i: -float(vectors[i] @ query_vec))[:5]
    out["vector_query"] = {
        "top_ids": [r["id"] for r in rows],
        "top_scores": [round(r["score"], 4) for r in rows],
        "exact_top_ids": [f"drug:rxnorm:{i}" for i in exact],
        "agrees_with_exact": [r["id"] for r in rows] == [f"drug:rxnorm:{i}" for i in exact],
        "only_requested_tenant": all(int(r["id"].rsplit(":", 1)[1]) % 2 == 0 for r in rows),
        "request_charge_header": headers.get("x-ms-request-charge"),
    }
    samples = []
    for _ in range(40):
        s = time.perf_counter()
        run()
        samples.append((time.perf_counter() - s) * 1000)
    out["vector_query_latency"] = percentiles(samples[5:])

    samples = []
    for i in range(0, 200, 2):
        s = time.perf_counter()
        container.read_item(item=f"drug:rxnorm:{i}", partition_key="hosp_alpha")
        samples.append((time.perf_counter() - s) * 1000)
    out["point_read_latency"] = percentiles(samples[5:])
    out["point_read_request_charge_header"] = container.client_connection.last_response_headers.get(
        "x-ms-request-charge"
    )

    # Cross-partition guard: asking for alpha's item under beta's partition key must fail.
    try:
        container.read_item(item="drug:rxnorm:0", partition_key="hosp_beta")
        out["cross_tenant_point_read"] = "RETURNED (bad)"
    except Exception as exc:
        out["cross_tenant_point_read"] = f"not found: {type(exc).__name__}"

    client.delete_database("hcgraph_spike")
    return out


async def cosmos_async_spike() -> dict[str, Any]:
    if importlib.util.find_spec("aiohttp") is None:
        return {
            "available": False,
            "reason": "aiohttp is not installed; azure-core's async transport needs it",
        }
    from azure.cosmos.aio import CosmosClient as AsyncCosmosClient

    async with AsyncCosmosClient(COSMOS_URL, credential=COSMOS_EMULATOR_KEY) as client:
        db = await client.create_database_if_not_exists("hcgraph_spike_async")
        container = await db.create_container_if_not_exists(
            "kv", partition_key=PartitionKey(path="/hospital_tenant_id")
        )
        await container.upsert_item({"id": "a", "hospital_tenant_id": "hosp_alpha", "v": 1})

        async def read() -> float:
            s = time.perf_counter()
            await container.read_item("a", partition_key="hosp_alpha")
            return (time.perf_counter() - s) * 1000

        serial = [await read() for _ in range(40)]
        s = time.perf_counter()
        await asyncio.gather(*(read() for _ in range(200)))
        concurrent_s = time.perf_counter() - s
        await client.delete_database("hcgraph_spike_async")
    return {
        "available": True,
        "point_read_latency": percentiles(serial[5:]),
        "200_concurrent_reads_s": round(concurrent_s, 3),
    }


def blob_spike() -> dict[str, Any]:
    service = BlobServiceClient.from_connection_string(AZURITE_CONNECTION_STRING)
    name = "spike-raw-docs"
    try:
        service.delete_container(name)
    except Exception:
        pass
    container = service.create_container(name)
    data = b"%PDF-1.4 synthetic formulary" * 2000
    s = time.perf_counter()
    container.upload_blob(
        "hosp_alpha/formulary_v1.pdf", data, metadata={"doc_id": "DOC-FORM-A", "version": "1"}
    )
    upload_ms = (time.perf_counter() - s) * 1000
    s = time.perf_counter()
    back = container.download_blob("hosp_alpha/formulary_v1.pdf").readall()
    download_ms = (time.perf_counter() - s) * 1000
    listed = [b.name for b in container.list_blobs(name_starts_with="hosp_alpha/")]
    meta = container.get_blob_client("hosp_alpha/formulary_v1.pdf").get_blob_properties().metadata
    service.delete_container(name)
    return {
        "roundtrip_ok": back == data,
        "bytes": len(data),
        "upload_ms": round(upload_ms, 1),
        "download_ms": round(download_ms, 1),
        "listed": listed,
        "metadata": meta,
    }


def redis_spike() -> dict[str, Any]:
    out: dict[str, Any] = {}
    r = redis.Redis.from_url("redis://127.0.0.1:6379/0")
    out["server_version"] = r.info("server")["redis_version"]
    index = "spike_semcache"
    try:
        r.ft(index).dropindex(delete_documents=True)
    except Exception:
        pass
    try:
        from redis.commands.search.index_definition import IndexDefinition, IndexType
    except ImportError:
        from redis.commands.search.indexDefinition import IndexDefinition, IndexType  # type: ignore[no-redef]

    r.ft(index).create_index(
        [
            TagField("tenant"),
            TagField("entity_key"),
            TextField("answer"),
            VectorField(
                "vec",
                "HNSW",
                {"TYPE": "FLOAT32", "DIM": DIM, "DISTANCE_METRIC": "COSINE", "M": 16, "EF_CONSTRUCTION": 200},
            ),
        ],
        definition=IndexDefinition(prefix=["spike:sc:"], index_type=IndexType.HASH),
    )
    vectors = unit_vectors(400, 5)
    pipe = r.pipeline()
    for i, vec in enumerate(vectors):
        pipe.hset(
            f"spike:sc:{i}",
            mapping={
                "tenant": "hosp_alpha" if i % 2 == 0 else "hosp_beta",
                "entity_key": f"k{i % 20}",
                "answer": f"answer {i}",
                "vec": vec.tobytes(),
            },
        )
        pipe.expire(f"spike:sc:{i}", 600)
    pipe.execute()

    probe = vectors[10] + 0.02 * unit_vectors(1, 3)[0]
    probe = (probe / np.linalg.norm(probe)).astype(np.float32)
    q = (
        Query("(@tenant:{hosp_alpha} @entity_key:{k10})=>[KNN 3 @vec $v AS dist]")
        .sort_by("dist")
        .return_fields("answer", "dist", "tenant")
        .dialect(2)
    )
    res = r.ft(index).search(q, query_params={"v": probe.tobytes()})
    out["knn_with_tenant_filter"] = {
        "hits": [(d.answer, round(1 - float(d.dist), 4), d.tenant) for d in res.docs],
        "top_is_expected": bool(res.docs and res.docs[0].answer == "answer 10"),
        "cosine_similarity_top": round(1 - float(res.docs[0].dist), 4) if res.docs else None,
    }
    wrong_tenant = r.ft(index).search(
        Query("(@tenant:{hosp_beta} @entity_key:{k10})=>[KNN 3 @vec $v AS dist]")
        .sort_by("dist")
        .return_fields("answer", "dist")
        .dialect(2),
        query_params={"v": probe.tobytes()},
    )
    out["other_tenant_cannot_see_it"] = all(d.answer != "answer 10" for d in wrong_tenant.docs)

    samples = []
    for _ in range(220):
        s = time.perf_counter()
        r.ft(index).search(q, query_params={"v": probe.tobytes()})
        samples.append((time.perf_counter() - s) * 1000)
    out["knn_latency"] = percentiles(samples[20:])

    r.set("spike:kv", "x" * 2000, ex=60)
    samples = []
    for _ in range(220):
        s = time.perf_counter()
        r.get("spike:kv")
        samples.append((time.perf_counter() - s) * 1000)
    out["get_latency"] = percentiles(samples[20:])
    r.ft(index).dropindex(delete_documents=True)
    r.delete("spike:kv")
    return out


def main() -> None:
    result: dict[str, Any] = {}
    result["cosmos"] = cosmos_spike()
    result["cosmos_async"] = asyncio.run(cosmos_async_spike())
    result["blob"] = blob_spike()
    result["redis"] = redis_spike()
    write_result("s04_storage", result)


if __name__ == "__main__":
    main()
