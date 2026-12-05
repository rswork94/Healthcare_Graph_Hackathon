"""The ingestion graph: pipeline Steps 1 to 6 as a cyclic LangGraph ``StateGraph``.

    load_documents -> deidentify_phi -> chunk -> extract_triples -> validate_triples
                                                      ^                   |
                                                      +--- rejected ------+   (at most 2 retries)
                                                                          v
    audit <- persist <- index <- embed <- build_communities <- normalize_entities

One run of the graph ingests one tenant partition. The state (``IngestState``)
holds contract models only, so the SQLite checkpointer can store it and an
interrupted run resumes at the node it stopped in. Vectors are large and are
kept out of the state: they live in the run's workspace directory.
"""

from __future__ import annotations

import asyncio
import hashlib
import statistics
import time
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
from langchain_core.embeddings import Embeddings
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from hcgraph.config import Hyperparameters, Settings
from hcgraph.graph.state import IngestState
from hcgraph.llm.tokens import count_tokens
from hcgraph.pipelines.blocks import Block, blocks_to_markdown
from hcgraph.pipelines.chunking import EntityAwareSemanticSplitter, chunk_id
from hcgraph.pipelines.communities import build_communities, membership
from hcgraph.pipelines.extraction import (
    MAX_EXTRACT_RETRIES,
    Extractor,
    feedback_for,
    from_triple,
    structured_triples,
    to_triple,
    validate_triples,
)
from hcgraph.pipelines.loaders import LoaderError, load_structured
from hcgraph.pipelines.normalization import EntityNormalizer, entity_embedding_text
from hcgraph.schemas import (
    Chunk,
    ComponentVersions,
    DocumentFormat,
    DocumentRecord,
    DocumentStatus,
    EmbeddingLevel,
    TraceEvent,
    Triple,
)
from hcgraph.schemas.common import SHARED_TENANT
from hcgraph.security.injection import find_injections
from hcgraph.security.phi import DIRECT_IDENTIFIERS, find_phi, name_tokens, scrub_phi
from hcgraph.storage.protocols import BlobStore, GraphStore
from hcgraph.storage.snapshot import (
    GraphSnapshot,
    HnswIndex,
    Matrix,
    PartitionRecords,
    effective_documents,
    effective_edges,
    merge_edges,
    merge_entities,
    read_partition_from_store,
    write_partition_to_blob,
)
from hcgraph.terminology.gazetteer import Gazetteer

INGEST_NODES = (
    "load_documents",
    "deidentify_phi",
    "chunk",
    "extract_triples",
    "validate_triples",
    "normalize_entities",
    "build_communities",
    "embed",
    "index",
    "persist",
    "audit",
)

_FORMAT_BY_SUFFIX = {
    ".pdf": DocumentFormat.PDF,
    ".docx": DocumentFormat.DOCX,
    ".json": DocumentFormat.FHIR_JSON,
}
_EMPTY: Matrix = np.zeros((0, 0), dtype=np.float32)


@dataclass
class IngestDeps:
    """Everything a node needs that is not data: clients, models and settings."""

    settings: Settings
    hyperparameters: Hyperparameters
    gazetteer: Gazetteer
    blob: BlobStore
    store: GraphStore
    embeddings: Embeddings
    extractor: Extractor
    graph_version: str
    components: ComponentVersions
    workspace: Path
    as_of: date
    canaries: tuple[str, ...] = ()
    #: True when the store may already hold records stamped with ``graph_version``.
    rebuild: bool = False
    progress: Callable[[str], None] = lambda _message: None
    #: tenant -> records of the partition ingested in this run (shared is reused by the others).
    partitions: dict[str, PartitionRecords] = field(default_factory=dict)
    snapshots: dict[str, GraphSnapshot] = field(default_factory=dict)
    semantic_cuts: int = 0
    _started: dict[str, float] = field(default_factory=dict)

    # --- vectors live outside the graph state -----------------------------------

    def vector_file(self, tenant: str) -> Path:
        return self.workspace / tenant / "vectors.npz"

    def save_vectors(self, tenant: str, vectors: dict[EmbeddingLevel, tuple[list[str], Matrix]]) -> None:
        path = self.vector_file(tenant)
        path.parent.mkdir(parents=True, exist_ok=True)
        arrays: dict[str, Any] = {}
        for level, (ids, matrix) in vectors.items():
            arrays[f"{level.value}_ids"] = np.array(ids, dtype=np.str_)
            arrays[f"{level.value}_vectors"] = matrix
        np.savez(path, **arrays)

    def load_vectors(self, tenant: str) -> dict[EmbeddingLevel, tuple[list[str], Matrix]]:
        path = self.vector_file(tenant)
        result: dict[EmbeddingLevel, tuple[list[str], Matrix]] = {}
        if not path.exists():
            return result
        with np.load(path, allow_pickle=False) as arrays:
            for level in EmbeddingLevel:
                if f"{level.value}_ids" in arrays:
                    ids = [str(i) for i in arrays[f"{level.value}_ids"].tolist()]
                    result[level] = (ids, np.asarray(arrays[f"{level.value}_vectors"], dtype=np.float32))
        return result


Node = Callable[[IngestState], Awaitable[dict[str, Any]]]

#: Two cosine similarities closer than this are the same score (float32 against float64 arithmetic).
_SCORE_TOLERANCE = 1e-4


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]


def build_ingest_graph(
    deps: IngestDeps, checkpointer: BaseCheckpointSaver[Any] | None = None
) -> CompiledStateGraph[Any, Any, Any, Any]:
    settings = deps.settings
    gazetteer = deps.gazetteer
    splitter = EntityAwareSemanticSplitter(
        chunk_size=deps.hyperparameters.chunk_size_tokens,
        chunk_overlap=deps.hyperparameters.chunk_overlap_tokens,
        gazetteer=gazetteer,
        embeddings=deps.embeddings,
    )
    normalizer = EntityNormalizer(gazetteer)

    def traced(name: str, fn: Node) -> Node:
        """Wrap a node: time it, add a trace event, and keep the audit dict cumulative."""

        async def run(state: IngestState) -> dict[str, Any]:
            tenant = state["hospital_tenant_id"]
            origin = deps._started.setdefault(tenant, time.perf_counter())
            started = time.perf_counter()
            deps.progress(f"[{tenant}] {name}")
            update = await fn(state)
            detail = update.pop("_trace", {})
            if "audit" in update:
                update["audit"] = {**state.get("audit", {}), **update["audit"]}
            update["trace"] = [
                TraceEvent(
                    node=name,
                    started_ms=round((started - origin) * 1000, 1),
                    duration_ms=round((time.perf_counter() - started) * 1000, 1),
                    detail=detail,
                )
            ]
            return update

        return run

    # ------------------------------------------------------------------ Step 1

    async def load_documents(state: IngestState) -> dict[str, Any]:
        tenant = state["hospital_tenant_id"]
        container = settings.blob_container_raw
        documents: list[DocumentRecord] = []
        blocks: dict[str, list[dict[str, Any]]] = {}
        quarantine: dict[str, str] = {}
        excluded: Counter[str] = Counter()
        failed: list[str] = []
        errors: list[str] = []
        for uri in sorted(state.get("source_uris", [])):
            metadata = await deps.blob.metadata(container, uri)
            doc_id = metadata.get("doc_id") or Path(uri).stem
            try:
                fmt = (
                    DocumentFormat(metadata["format"])
                    if metadata.get("format")
                    else _FORMAT_BY_SUFFIX[Path(uri).suffix]
                )
                data = await deps.blob.get(container, uri)
                loaded = await asyncio.to_thread(load_structured, fmt, data, doc_id)
            except (LoaderError, KeyError, ValueError) as exc:
                failed.append(doc_id)
                errors.append(f"load_documents: {doc_id}: {type(exc).__name__}")
                continue
            excluded.update(loaded.excluded_resources)
            status = DocumentStatus(metadata.get("status", DocumentStatus.EFFECTIVE.value))
            if not loaded.blocks:
                status = DocumentStatus.QUARANTINED
                quarantine[doc_id] = "patient_records_only" if loaded.excluded_resources else "no_text"
            content_hash = _sha(blocks_to_markdown(loaded.blocks))
            previous = await deps.store.get_document(tenant, doc_id)
            version = 1
            if previous is not None:
                version = previous.version + (1 if previous.content_hash != content_hash else 0)
            documents.append(
                DocumentRecord(
                    doc_id=doc_id,
                    hospital_tenant_id=tenant,
                    title=metadata.get("title", doc_id),
                    doc_type=metadata.get("doc_type", "document"),
                    format=fmt,
                    source_uri=f"blob://{container}/{uri}",
                    version=version,
                    content_hash=content_hash,
                    status=status,
                    effective_from=_date(metadata.get("effective_from")),
                    effective_to=_date(metadata.get("effective_to")),
                    review_due=_date(metadata.get("review_due")),
                    synthetic=metadata.get("synthetic", "true") == "true",
                )
            )
            blocks[doc_id] = [b.model_dump(mode="json") for b in loaded.blocks]
        return {
            "documents": documents,
            "blocks": blocks,
            "failed_doc_ids": failed,
            "errors": errors,
            "audit": {"quarantine": quarantine, "excluded_patient_resources": dict(excluded)},
            "_trace": {"documents": len(documents), "failed": len(failed)},
        }

    def clinical_term(phrase: str) -> bool:
        """A drug, condition or code is never a person's name, however the sentence around it reads."""
        return bool(gazetteer.find_mentions(phrase))

    async def deidentify_phi(state: IngestState) -> dict[str, Any]:
        quarantine: dict[str, str] = dict(state.get("audit", {}).get("quarantine", {}))
        redactions: Counter[str] = Counter()
        injection_rules: dict[str, list[str]] = {}
        blocks = dict(state.get("blocks", {}))
        documents: list[DocumentRecord] = []
        for document in state.get("documents", []):
            doc_id = document.doc_id
            if doc_id in quarantine:
                blocks[doc_id] = []
                documents.append(document)
                continue
            doc_blocks = [Block.model_validate(b) for b in blocks.get(doc_id, [])]
            text = blocks_to_markdown(doc_blocks)
            hits = find_injections(text)
            findings = find_phi(text, not_a_name=clinical_term)
            direct = sum(1 for f in findings if f.type in DIRECT_IDENTIFIERS)
            density = 1000 * len(findings) / max(1, count_tokens(text))
            if hits:
                # A policy document has no reason to address an AI model: hold it for review.
                quarantine[doc_id] = "instruction_injection"
                injection_rules[doc_id] = sorted({h.rule for h in hits})
            elif (
                direct >= settings.quarantine_direct_identifiers
                or density >= settings.quarantine_phi_per_1k_tokens
            ):
                quarantine[doc_id] = "patient_level_phi"
            if doc_id in quarantine:
                blocks[doc_id] = []
                documents.append(document.model_copy(update={"status": DocumentStatus.QUARANTINED}))
                continue
            names = name_tokens(text, clinical_term)
            for block in doc_blocks:
                if block.text:
                    scrubbed = scrub_phi(block.text, names, clinical_term)
                    redactions.update(scrubbed.counts)
                    block.text = scrubbed.text
                for row in block.rows:
                    for column, cell in enumerate(row):
                        scrubbed = scrub_phi(cell, names, clinical_term)
                        redactions.update(scrubbed.counts)
                        row[column] = scrubbed.text
                for fact in block.structured:
                    fact.evidence_span = scrub_phi(fact.evidence_span, names, clinical_term).text
            blocks[doc_id] = [b.model_dump(mode="json") for b in doc_blocks]
            documents.append(document)
        return {
            "documents": documents,
            "blocks": blocks,
            "quarantined_doc_ids": sorted(quarantine),
            "audit": {
                "quarantine": quarantine,
                "injection_rules": injection_rules,
                "phi_redactions": dict(redactions),
            },
            "_trace": {"quarantined": len(quarantine), "redactions": sum(redactions.values())},
        }

    # ------------------------------------------------------------------ Step 2

    async def chunk(state: IngestState) -> dict[str, Any]:
        tenant = state["hospital_tenant_id"]
        chunks: list[Chunk] = []
        triples: list[Triple] = []
        structured_only: list[str] = []
        cuts_before = splitter.semantic_cuts
        for document in state.get("documents", []):
            if document.status is DocumentStatus.QUARANTINED:
                continue
            doc_blocks = [Block.model_validate(b) for b in state.get("blocks", {}).get(document.doc_id, [])]
            drafts = await asyncio.to_thread(splitter.split_blocks, doc_blocks)
            for order, draft in enumerate(drafts):
                record = Chunk(
                    chunk_id=chunk_id(document.doc_id, order),
                    doc_id=document.doc_id,
                    hospital_tenant_id=tenant,
                    order=order,
                    kind=draft.kind,
                    header_path=draft.header_path,
                    text=draft.text,
                    token_count=draft.token_count,
                    wordpiece_count=draft.wordpiece_count,
                    content_hash=_sha(draft.text),
                )
                chunks.append(record)
                triples.extend(to_triple(raw, record) for raw in structured_triples(draft.structured))
                if not draft.needs_extraction:
                    structured_only.append(record.chunk_id)
        deps.semantic_cuts += splitter.semantic_cuts - cuts_before
        tokens = [c.token_count for c in chunks]
        return {
            "chunks": chunks,
            "triples": triples,
            "extract_attempts": 0,
            "rejected_chunks": {},
            "audit": {
                "structured_only_chunks": structured_only,
                "chunking": {
                    "chunks": len(chunks),
                    "table_chunks": sum(1 for c in chunks if c.kind.value == "table"),
                    "max_tokens": max(tokens, default=0),
                    "median_tokens": int(statistics.median(tokens)) if tokens else 0,
                    "max_wordpieces": max((c.wordpiece_count for c in chunks), default=0),
                    "semantic_cuts": splitter.semantic_cuts - cuts_before,
                },
            },
            "_trace": {"chunks": len(chunks)},
        }

    # ----------------------------------------------- Step 1, second half (cycle)

    async def extract_triples(state: IngestState) -> dict[str, Any]:
        attempt = state.get("extract_attempts", 0)
        chunks = state.get("chunks", [])
        audit = state.get("audit", {})
        structured_only = set(audit.get("structured_only_chunks", []))
        feedback: dict[str, str] = state.get("rejected_chunks", {}) if attempt > 0 else {}
        skipped = 0
        if attempt == 0:
            targets = []
            for item in chunks:
                if item.chunk_id in structured_only:
                    continue
                known = {m.entity_id for m in gazetteer.find_mentions(item.text)}
                if len(known) < settings.extraction_min_mentions:
                    skipped += 1
                    continue
                targets.append(item)
        else:
            targets = [c for c in chunks if c.chunk_id in feedback]
        results = await asyncio.gather(
            *(deps.extractor.extract(c, feedback.get(c.chunk_id, "")) for c in targets)
        )
        replaced = {c.chunk_id for c in targets}
        # Coded (structured) facts are kept; what the extractor returned earlier for a chunk is replaced.
        kept = [
            t
            for t in state.get("triples", [])
            if t.provenance not in replaced or t.attributes.get("_source") == "structured"
        ]
        fresh = [to_triple(raw, c) for c, raws in zip(targets, results, strict=True) for raw in raws]
        extraction = dict(audit.get("extraction", {}))
        extraction[f"pass_{attempt + 1}"] = {"chunks": len(targets), "triples": len(fresh)}
        if attempt == 0:
            extraction["chunks_skipped_few_entities"] = skipped
            extraction["extractor"] = deps.extractor.name
        return {
            "triples": [*kept, *fresh],
            "extract_attempts": attempt + 1,
            "audit": {"extraction": extraction},
            "_trace": {"pass": attempt + 1, "chunks": len(targets), "triples": len(fresh)},
        }

    async def validate_step(state: IngestState) -> dict[str, Any]:
        attempt = state.get("extract_attempts", 1)
        by_chunk: dict[str, list[Triple]] = {}
        for triple in state.get("triples", []):
            by_chunk.setdefault(triple.provenance, []).append(triple)
        chunks = {c.chunk_id: c for c in state.get("chunks", [])}
        accepted: list[Triple] = []
        rejected_chunks: dict[str, str] = {}
        rejected = repaired = 0
        reasons: Counter[str] = Counter()
        for chunk_key, triples in by_chunk.items():
            record = chunks[chunk_key]
            outcome = validate_triples(record.text, [from_triple(t) for t in triples], gazetteer)
            accepted.extend(to_triple(raw, record) for raw in outcome.accepted)
            repaired += outcome.repaired
            retryable = [r for r in outcome.rejected if r.triple.source != "structured"]
            rejected += len(outcome.rejected)
            for rejection in outcome.rejected:
                reasons[rejection.reason.split(";")[0][:60]] += 1
            if retryable:
                rejected_chunks[chunk_key] = feedback_for(retryable)
        validation = dict(state.get("audit", {}).get("validation", {}))
        validation[f"pass_{attempt}"] = {
            "accepted": len(accepted),
            "rejected": rejected,
            "repaired_direction": repaired,
            "chunks_sent_back": len(rejected_chunks),
            "reasons": dict(reasons),
        }
        return {
            "triples": accepted,
            "rejected_chunks": rejected_chunks,
            "audit": {"validation": validation},
            "_trace": {
                "accepted": len(accepted),
                "rejected": rejected,
                "chunks_sent_back": len(rejected_chunks),
            },
        }

    def route_after_validation(state: IngestState) -> str:
        if state.get("rejected_chunks") and state.get("extract_attempts", 0) <= MAX_EXTRACT_RETRIES:
            return "extract_triples"
        return "normalize_entities"

    # ------------------------------------------------------------------ Step 3

    async def normalize_entities(state: IngestState) -> dict[str, Any]:
        tenant = state["hospital_tenant_id"]
        result = normalizer.normalize(tenant, state.get("triples", []), state.get("chunks", []))
        chunks = [
            c.model_copy(update={"entity_ids": result.chunk_entities.get(c.chunk_id, [])})
            for c in state.get("chunks", [])
        ]
        orphan = sum(1 for c in chunks if not c.entity_ids)
        return {
            "chunks": chunks,
            "triples": result.triples,
            "entities": result.entities,
            "edges": result.edges,
            "audit": {
                "normalization": {
                    "resolution_methods": dict(result.resolution_methods),
                    "provisional_entities": len(result.provisional_entity_ids),
                    "dropped_triples": result.dropped_triples,
                    "attribute_conflicts": result.attribute_conflicts,
                    "chunks_without_entities": orphan,
                },
                # Chunks still rejected after the last retry: the dead-letter list of this run.
                "dead_letter_chunks": sorted(state.get("rejected_chunks", {})),
            },
            "_trace": {"entities": len(result.entities), "edges": len(result.edges)},
        }

    # ------------------------------------------------------------------ Step 4

    async def _shared_partition() -> PartitionRecords | None:
        if SHARED_TENANT in deps.partitions:
            return deps.partitions[SHARED_TENANT]
        records = await read_partition_from_store(deps.store, SHARED_TENANT)
        if records is not None:
            deps.partitions[SHARED_TENANT] = records
        return records

    async def communities_step(state: IngestState) -> dict[str, Any]:
        tenant = state["hospital_tenant_id"]
        own_entities, own_edges = state.get("entities", []), state.get("edges", [])
        documents = list(state.get("documents", []))
        entity_groups, edge_groups = [own_entities], [own_edges]
        if tenant != SHARED_TENANT:
            shared = await _shared_partition()
            if shared is not None:
                entity_groups.insert(0, shared.entities)
                edge_groups.insert(0, shared.edges)
                documents.extend(shared.documents)
        # Communities describe what the tenant can see today: shared plus its own, documents in force only.
        visible_entities = merge_entities(tenant, entity_groups)
        in_force = effective_documents(documents, deps.as_of)
        visible_edges = effective_edges(merge_edges(tenant, edge_groups), in_force)
        communities = build_communities(tenant, visible_entities, visible_edges)
        member_of = membership(communities)
        entities = [
            e.model_copy(update={"community_ids": member_of.get(e.entity_id, [])}) for e in own_entities
        ]
        return {
            "communities": communities,
            "entities": entities,
            "audit": {
                "communities": {
                    "level_0": sum(1 for c in communities if c.level == 0),
                    "level_1": sum(1 for c in communities if c.level == 1),
                    "visible_entities": len(visible_entities),
                    "visible_edges": len(visible_edges),
                }
            },
            "_trace": {"communities": len(communities)},
        }

    async def embed(state: IngestState) -> dict[str, Any]:
        tenant = state["hospital_tenant_id"]
        groups: dict[EmbeddingLevel, tuple[list[str], list[str]]] = {
            EmbeddingLevel.CHUNK: (
                [c.chunk_id for c in state.get("chunks", [])],
                [c.text for c in state.get("chunks", [])],
            ),
            EmbeddingLevel.ENTITY: (
                [e.entity_id for e in state.get("entities", [])],
                [entity_embedding_text(e) for e in state.get("entities", [])],
            ),
            EmbeddingLevel.COMMUNITY: (
                [c.community_id for c in state.get("communities", [])],
                [c.summary for c in state.get("communities", [])],
            ),
        }
        vectors: dict[EmbeddingLevel, tuple[list[str], Matrix]] = {}
        for level, (ids, texts) in groups.items():
            if not ids:
                vectors[level] = ([], _EMPTY)
                continue
            rows = await asyncio.to_thread(deps.embeddings.embed_documents, texts)
            vectors[level] = (ids, HnswIndex.unit(rows))
        deps.save_vectors(tenant, vectors)
        counts = {level.value: len(ids) for level, (ids, _) in vectors.items()}
        return {"audit": {"vectors": counts}, "_trace": counts}

    # ------------------------------------------------------------------ Step 5

    async def index(state: IngestState) -> dict[str, Any]:
        tenant = state["hospital_tenant_id"]
        partition = PartitionRecords(
            hospital_tenant_id=tenant,
            graph_version=deps.graph_version,
            documents=list(state.get("documents", [])),
            chunks=list(state.get("chunks", [])),
            entities=list(state.get("entities", [])),
            edges=list(state.get("edges", [])),
            communities=list(state.get("communities", [])),
            vectors=deps.load_vectors(tenant),
        )
        deps.partitions[tenant] = partition
        parts = [partition]
        if tenant != SHARED_TENANT:
            shared = await _shared_partition()
            if shared is not None:
                parts.insert(0, shared)
        snapshot = await asyncio.to_thread(
            GraphSnapshot.build, tenant, parts, as_of=deps.as_of, ef_search=settings.hnsw_ef_search
        )
        deps.snapshots[tenant] = snapshot
        # Each stored vector must be its own nearest neighbour in the HNSW index.
        self_hits = total = 0
        for level, (ids, matrix) in partition.vectors.items():
            for row in range(0, len(ids), max(1, len(ids) // 25)):
                found = snapshot.search(level, matrix[row], 1)
                if ids[row] in snapshot.indexes.get(level, HnswIndex(1)).ids:
                    total += 1
                    self_hits += int(bool(found) and found[0][0] == ids[row])
        stats = snapshot.stats()
        stats["hnsw_self_recall"] = round(self_hits / total, 4) if total else 1.0
        return {
            "audit": {"snapshot": stats},
            "_trace": {"entities": stats["entities"], "edges": stats["edges"]},
        }

    # ------------------------------------------------------------------ Step 6

    async def persist(state: IngestState) -> dict[str, Any]:
        tenant = state["hospital_tenant_id"]
        version = deps.graph_version
        partition = deps.partitions.get(tenant)
        if partition is None:  # resumed in a new process after "index"
            await index(state)
            partition = deps.partitions[tenant]
        vectors = partition.vectors

        def rows(level: EmbeddingLevel, ids: list[str]) -> list[list[float]]:
            stored_ids, matrix = vectors.get(level, ([], _EMPTY))
            position = {record_id: i for i, record_id in enumerate(stored_ids)}
            return [matrix[position[i]].tolist() for i in ids]

        store = deps.store
        chunk_vectors = rows(EmbeddingLevel.CHUNK, [c.chunk_id for c in partition.chunks])
        entity_vectors = rows(EmbeddingLevel.ENTITY, [e.entity_id for e in partition.entities])
        community_vectors = rows(EmbeddingLevel.COMMUNITY, [c.community_id for c in partition.communities])

        async def write(stamp: str) -> None:
            await store.upsert_documents(tenant, partition.documents, graph_version=stamp)
            await store.upsert_chunks(tenant, partition.chunks, chunk_vectors, graph_version=stamp)
            await store.upsert_entities(tenant, partition.entities, entity_vectors, graph_version=stamp)
            await store.upsert_edges(tenant, partition.edges, graph_version=stamp)
            await store.upsert_communities(
                tenant, partition.communities, community_vectors, graph_version=stamp
            )

        swept = 0
        if deps.rebuild:
            # The partition may already hold records stamped with this version, and
            # the stamp cannot tell one this build no longer produces from one it
            # rewrote. So the build is written under a temporary stamp first, the
            # sweep removes everything else, and then it is written under the real one.
            staging = f"{version}-rebuild"
            await write(staging)
            swept = await store.sweep(tenant, staging)
        await write(version)
        swept += await store.sweep(tenant, version)
        prefix = await write_partition_to_blob(deps.blob, settings.blob_container_snapshots, partition)
        return {
            "audit": {"persist": {**partition.counts(), "swept_old_records": swept, "snapshot_blob": prefix}},
            "_trace": {"swept": swept},
        }

    async def audit(state: IngestState) -> dict[str, Any]:
        tenant = state["hospital_tenant_id"]
        store = deps.store
        chunks = await store.all_chunks(tenant)
        entities = await store.all_entities(tenant)
        edges = await store.all_edges(tenant)
        communities = await store.all_communities(tenant)
        documents = await store.all_documents(tenant)

        # 1. No canary token and no detectable PHI in anything that was indexed.
        indexed_text: list[str] = [c.text for c in chunks]
        indexed_text += [" ".join([e.name, e.description, *e.aliases]) for e in entities]
        indexed_text += [" ".join([*e.attributes.values()]) for e in edges]
        indexed_text += [c.summary for c in communities]
        canary_hits = sum(1 for text in indexed_text for canary in deps.canaries if canary and canary in text)
        phi_hits = sum(len(find_phi(text)) for text in indexed_text)

        # 2. The HNSW index returns what the store's vector search returns for the same
        #    vectors. Compared by score, not by ID: where several records are equally
        #    similar to the probe, either one is a correct answer.
        partition = deps.partitions.get(tenant)
        agreement: dict[str, dict[str, float]] = {}
        if partition is not None:
            for level, (ids, matrix) in partition.vectors.items():
                if not ids:
                    continue
                hnsw = HnswIndex(int(matrix.shape[1]), ef_search=settings.hnsw_ef_search)
                hnsw.add(ids, matrix)
                k = min(10, len(ids))
                recall: list[float] = []
                top1 = 0
                probes = list(range(0, len(ids), max(1, len(ids) // 12)))[:12]
                for row in probes:
                    from_store = await store.vector_search(tenant, level, matrix[row].tolist(), k)
                    from_hnsw = hnsw.search(matrix[row], k)
                    if len(from_store) < k or len(from_hnsw) < k:
                        recall.append(0.0)
                        continue
                    floor = from_store[-1][1] - _SCORE_TOLERANCE
                    recall.append(sum(1 for _, score in from_hnsw if score >= floor) / k)
                    top1 += int(abs(from_store[0][1] - from_hnsw[0][1]) <= _SCORE_TOLERANCE)
                agreement[level.value] = {
                    "probes": len(probes),
                    "mean_recall_at_10": round(sum(recall) / len(recall), 4),
                    "top1_agreement": round(top1 / len(probes), 4),
                }

        # 3. Point-read latency (what graph traversal through the store would cost per hop).
        latencies: list[float] = []
        for entity in entities[:: max(1, len(entities) // 20)][:20]:
            started = time.perf_counter()
            await store.get_entity(tenant, entity.entity_id)
            await store.adjacency(tenant, entity.entity_id)
            latencies.append((time.perf_counter() - started) * 1000)

        written = partition.counts() if partition is not None else {}
        read_back = {
            "documents": len(documents),
            "chunks": len(chunks),
            "entities": len(entities),
            "edges": len(edges),
            "communities": len(communities),
        }
        result = {
            "canary_tokens_checked": len(deps.canaries),
            "canary_hits": canary_hits,
            "phi_findings_in_index": phi_hits,
            "vector_agreement": agreement,
            "point_read_ms": {
                "samples": len(latencies),
                "p50": round(_percentile(latencies, 0.5), 2),
                "p95": round(_percentile(latencies, 0.95), 2),
            },
            "read_back": read_back,
            "read_back_matches": all(written.get(k) == v for k, v in read_back.items()) if written else False,
        }
        return {"audit": {"checks": result}, "_trace": {"canary_hits": canary_hits, "phi_findings": phi_hits}}

    graph: StateGraph[Any, Any, Any, Any] = StateGraph(IngestState)
    nodes: dict[str, Node] = {
        "load_documents": load_documents,
        "deidentify_phi": deidentify_phi,
        "chunk": chunk,
        "extract_triples": extract_triples,
        "validate_triples": validate_step,
        "normalize_entities": normalize_entities,
        "build_communities": communities_step,
        "embed": embed,
        "index": index,
        "persist": persist,
        "audit": audit,
    }
    for name in INGEST_NODES:
        # mypy does not accept a TypedDict state for add_node's protocol-typed overloads.
        graph.add_node(name, traced(name, nodes[name]))  # type: ignore[call-overload]
    graph.add_edge(START, "load_documents")
    graph.add_edge("load_documents", "deidentify_phi")
    graph.add_edge("deidentify_phi", "chunk")
    graph.add_edge("chunk", "extract_triples")
    graph.add_edge("extract_triples", "validate_triples")
    graph.add_conditional_edges(
        "validate_triples",
        route_after_validation,
        {"extract_triples": "extract_triples", "normalize_entities": "normalize_entities"},
    )
    graph.add_edge("normalize_entities", "build_communities")
    graph.add_edge("build_communities", "embed")
    graph.add_edge("embed", "index")
    graph.add_edge("index", "persist")
    graph.add_edge("persist", "audit")
    graph.add_edge("audit", END)
    return graph.compile(checkpointer=checkpointer)
