"""Runs the ingestion graph for every tenant partition, then writes the manifest and the report.

    hcgraph ingest --source data/raw            # or: python -m hcgraph.pipelines.ingest ...

What a run does:
1. Uploads the source documents to Blob Storage (skipped for a blob that is already there).
2. Derives the graph version from the documents and the component versions. If
   the store already holds that version, there is nothing to do.
3. Runs each tenant's graph as far as chunking, so the cost of the model calls
   still to make can be estimated and printed before any of them is made.
4. Resumes each graph to the end: ``shared`` first, because the other tenants'
   communities are computed over the shared graph plus their own.
5. Writes the run manifest, scores extraction against the gold triples (when
   given), exports the bundled snapshot and writes the report.

Incremental: recorded extraction answers are replayed for unchanged chunks, so
only changed text is sent to the model. Resumable: every node is checkpointed in
``var/ingest/checkpoints.sqlite``; ``--resume <run id>`` continues a stopped run.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import secrets
import sys
from collections import Counter
from collections.abc import Awaitable, Callable
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver

from hcgraph.audit import AuditLog
from hcgraph.config import Settings, get_settings, load_hyperparameters
from hcgraph.graph.checkpoints import (
    checkpoint_serializer,
    drop_threads,
    other_threads,
    sqlite_checkpointer,
)
from hcgraph.graph.state import IngestState
from hcgraph.llm.embeddings import CachedEmbeddings, build_embeddings, embedding_model_id
from hcgraph.llm.factory import has_live_key
from hcgraph.llm.spend import SpendLedger
from hcgraph.pipelines.chunking import CHUNKER_VERSION
from hcgraph.pipelines.communities import COMMUNITY_VERSION
from hcgraph.pipelines.extraction import (
    EXTRACTOR_VERSION,
    ExtractionCache,
    Extractor,
    LlmExtractor,
    RuleBasedExtractor,
)
from hcgraph.pipelines.ingest_graph import IngestDeps, build_ingest_graph
from hcgraph.pipelines.loaders import LOADER_VERSION
from hcgraph.pipelines.normalization import NORMALIZER_VERSION
from hcgraph.pipelines.quality import graph_metrics, load_gold, score_extraction
from hcgraph.schemas import Chunk, ComponentVersions, DocumentStatus, IngestManifest, Triple
from hcgraph.schemas.common import SHARED_TENANT
from hcgraph.storage.factory import build_blob_store, build_graph_store
from hcgraph.storage.protocols import BlobStore, GraphStore
from hcgraph.storage.snapshot import in_force, read_partition_from_store
from hcgraph.terminology.gazetteer import Gazetteer, load_gazetteer

ExtractorChoice = Literal["auto", "rules", "llm", "replay"]

_SUFFIX_FORMAT = {".pdf": "pdf", ".docx": "docx", ".json": "fhir_json"}


@dataclass
class IngestOptions:
    source_dir: Path | None = None
    tenants: list[str] | None = None
    extractor: ExtractorChoice = "auto"
    force: bool = False
    resume_run_id: str | None = None
    gold_path: Path | None = None
    canaries_path: Path | None = None
    export_dir: Path | None = None
    report_path: Path | None = None
    checkpoint: bool = True
    #: Stop after printing the estimate when it is above this many dollars.
    max_cost_usd: float | None = None
    estimate_only: bool = False
    as_of: date | None = None


@dataclass
class IngestReport:
    run_id: str
    graph_version: str
    status: str
    extractor: str = ""
    started_at: str = ""
    finished_at: str = ""
    estimate: dict[str, float] = field(default_factory=dict)
    cost: dict[str, float | int] = field(default_factory=dict)
    delta: dict[str, int] = field(default_factory=dict)
    totals: dict[str, int] = field(default_factory=dict)
    tenants: dict[str, dict[str, Any]] = field(default_factory=dict)
    quality: dict[str, Any] = field(default_factory=dict)
    gate: dict[str, bool] = field(default_factory=dict)
    quarantined: dict[str, str] = field(default_factory=dict)
    failed_doc_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)

    @property
    def passed(self) -> bool:
        return self.status in ("completed", "up_to_date") and all(self.gate.values())


# ----------------------------------------------------------------------------
# Staging and versioning
# ----------------------------------------------------------------------------


def _ascii(value: Any) -> str:
    return str(value).encode("ascii", "ignore").decode().strip()


async def stage_corpus(blob: BlobStore, container: str, source_dir: Path) -> int:
    """Upload ``source_dir`` (documents and ``manifest.json``) to Blob Storage. Returns how many were sent."""
    manifest_path = source_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"{manifest_path} is missing; run scripts/generate_corpus.py")
    entries = json.loads(manifest_path.read_text(encoding="utf-8"))["documents"]
    wanted = {entry["path"] for entry in entries}
    uploaded = 0
    for entry in entries:
        data = (source_dir / entry["path"]).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if await blob.exists(container, entry["path"]):
            current = await blob.metadata(container, entry["path"])
            if current.get("sha256") == digest and current.get("status") == entry.get("status", "effective"):
                continue
        metadata = {
            "doc_id": _ascii(entry["doc_id"]),
            "title": _ascii(entry["title"]),
            "doc_type": _ascii(entry["doc_type"]),
            "format": _ascii(entry["format"]),
            "status": _ascii(entry.get("status", "effective")),
            "synthetic": "true" if entry.get("synthetic", True) else "false",
            "sha256": digest,
        }
        for key in ("effective_from", "effective_to", "review_due"):
            if entry.get(key):
                metadata[key] = _ascii(entry[key])
        await blob.put(container, entry["path"], data, metadata)
        uploaded += 1
    # A document removed from the source is removed from the staging container too.
    for name in await blob.list(container):
        if name not in wanted:
            await blob.delete(container, name)
    return uploaded


async def list_sources(blob: BlobStore, container: str) -> dict[str, list[str]]:
    """tenant -> blob names, from the ``<tenant>/<file>`` layout of the raw container."""
    by_tenant: dict[str, list[str]] = {}
    for name in sorted(await blob.list(container)):
        tenant, _, rest = name.partition("/")
        if rest and Path(name).suffix in _SUFFIX_FORMAT:
            by_tenant.setdefault(tenant, []).append(name)
    return by_tenant


def choose_extractor(
    choice: ExtractorChoice,
    settings: Settings,
    gazetteer: Gazetteer,
    requested_temperature: float,
    progress: Callable[[str], None],
) -> tuple[Extractor, SpendLedger | None]:
    if choice == "replay":
        # The recorded answers of the configured model and prompt: no key, no call, no cost.
        replay = LlmExtractor(
            settings=settings,
            gazetteer=gazetteer,
            cache=ExtractionCache(settings.extraction_cache_file),
            requested_temperature=requested_temperature,
            replay_only=True,
        )
        return replay, None
    live = not settings.mock_llm and has_live_key(settings)
    if choice == "rules" or (choice == "auto" and not live):
        return RuleBasedExtractor(gazetteer), None
    if not live:
        raise RuntimeError(
            "the LLM extractor needs live mode and a key "
            "(HCGRAPH_ANTHROPIC_API_KEY or HCGRAPH_OPENROUTER_API_KEY)"
        )
    ledger = SpendLedger(settings.var_dir / "spend_ledger.jsonl", settings.llm_budget_usd_per_hour)
    extractor = LlmExtractor(
        settings=settings,
        gazetteer=gazetteer,
        cache=ExtractionCache(settings.extraction_cache_file),
        ledger=ledger,
        requested_temperature=requested_temperature,
        concurrency=settings.extraction_concurrency,
        on_wait=lambda seconds: progress(
            f"hourly spend cap of USD {settings.llm_budget_usd_per_hour:.2f} reached; waiting {seconds:.0f} s"
        ),
    )
    return extractor, ledger


def graph_version_of(
    document_hashes: dict[str, str],
    statuses: dict[str, str],
    components: ComponentVersions,
    parameters: dict[str, Any],
) -> str:
    payload = json.dumps(
        {
            "documents": sorted(document_hashes.items()),
            "statuses": sorted(statuses.items()),
            "components": components.model_dump(mode="json"),
            "parameters": parameters,
        },
        sort_keys=True,
    )
    return "g-" + hashlib.sha256(payload.encode()).hexdigest()[:12]


# ----------------------------------------------------------------------------
# The run
# ----------------------------------------------------------------------------


async def run_ingest(
    options: IngestOptions,
    *,
    settings: Settings | None = None,
    blob: BlobStore | None = None,
    store: GraphStore | None = None,
    extractor: Extractor | None = None,
    progress: Callable[[str], None] = lambda _message: None,
) -> IngestReport:
    cfg = settings or get_settings()
    hyperparameters = load_hyperparameters(cfg.hyperparameters_file)
    gazetteer = load_gazetteer(cfg.gazetteer_file)
    own_blob, own_store = blob is None, store is None
    blob = blob or build_blob_store(cfg)
    store = store or build_graph_store(cfg)
    started = datetime.now(UTC)
    try:
        if options.source_dir is not None:
            uploaded = await stage_corpus(blob, cfg.blob_container_raw, options.source_dir)
            progress(f"staged {uploaded} new or changed documents in Blob Storage")
        all_sources = await list_sources(blob, cfg.blob_container_raw)
        sources = all_sources
        if options.tenants:
            sources = {t: uris for t, uris in all_sources.items() if t in options.tenants}
        if not sources:
            raise RuntimeError("no source documents found; pass --source or stage the corpus first")
        tenants = sorted(sources, key=lambda t: (t != SHARED_TENANT, t))

        if extractor is None:
            extractor, _ledger = choose_extractor(
                options.extractor, cfg, gazetteer, hyperparameters.extraction_temperature, progress
            )
        llm = extractor if isinstance(extractor, LlmExtractor) else None
        components = ComponentVersions(
            chunker=CHUNKER_VERSION,
            extractor=f"{EXTRACTOR_VERSION}/{extractor.name}",
            normalizer=f"{NORMALIZER_VERSION}/{gazetteer.version}",
            embedding_model=embedding_model_id(cfg),
            embedding_dim=cfg.embedding_dim,
            extraction_prompt=llm.prompt_identity if llm else "none",
            extraction_model=llm.model_id if llm else "rules",
        )
        as_of = options.as_of or date.today()
        document_hashes: dict[str, str] = {}
        statuses: dict[str, str] = {}
        tenant_of: dict[str, str] = {}
        # The version covers every staged document, also when --tenant limits what is rebuilt.
        for owner, uris in all_sources.items():
            for uri in uris:
                metadata = await blob.metadata(cfg.blob_container_raw, uri)
                digest = (
                    metadata.get("sha256")
                    or hashlib.sha256(await blob.get(cfg.blob_container_raw, uri)).hexdigest()
                )
                doc_id = metadata.get("doc_id") or Path(uri).stem
                document_hashes[doc_id] = digest
                tenant_of[doc_id] = owner
                status, start, end = (
                    metadata.get(k, "") for k in ("status", "effective_from", "effective_to")
                )
                # Whether the document is in force today is part of the version: the day a
                # document expires, the communities built from it are out of date.
                current = in_force(
                    DocumentStatus(status or DocumentStatus.EFFECTIVE.value),
                    date.fromisoformat(start) if start else None,
                    date.fromisoformat(end) if end else None,
                    as_of,
                )
                statuses[doc_id] = f"{status}|{start}|{end}|{'in force' if current else 'not in force'}"
        parameters = {
            "chunk_size_tokens": hyperparameters.chunk_size_tokens,
            "chunk_overlap_tokens": hyperparameters.chunk_overlap_tokens,
            "loader": LOADER_VERSION,
            "communities": COMMUNITY_VERSION,
            "min_mentions": cfg.extraction_min_mentions,
        }
        graph_version = graph_version_of(document_hashes, statuses, components, parameters)
        previous = await store.latest_manifest()
        delta = _delta(previous.document_hashes if previous else {}, document_hashes)
        run_id = options.resume_run_id or f"ing-{started:%Y%m%d%H%M%S}-{secrets.token_hex(2)}"
        report = IngestReport(
            run_id=run_id,
            graph_version=graph_version,
            status="running",
            extractor=extractor.name,
            started_at=started.isoformat(timespec="seconds"),
            delta=delta,
        )
        if (
            previous is not None
            and previous.graph_version == graph_version
            and not options.force
            and not options.resume_run_id
            and set(tenants) <= set(previous.hospital_tenant_ids)
        ):
            progress(f"graph {graph_version} is already ingested; nothing to do (use --force to rebuild)")
            report.status = "up_to_date"
            report.totals = dict(previous.counts)
            return report

        canaries: tuple[str, ...] = ()
        if options.canaries_path is not None and options.canaries_path.exists():
            canaries = tuple(
                str(v) for v in json.loads(options.canaries_path.read_text(encoding="utf-8")).values()
            )
        workspace = cfg.var_dir / "ingest" / run_id
        workspace.mkdir(parents=True, exist_ok=True)
        # Vectors are remembered by content hash: a later run embeds only text that changed.
        embeddings = CachedEmbeddings(
            build_embeddings(cfg), cfg.var_dir / "cache" / "embeddings.npz", embedding_model_id(cfg)
        )
        deps = IngestDeps(
            settings=cfg,
            hyperparameters=hyperparameters,
            gazetteer=gazetteer,
            blob=blob,
            store=store,
            embeddings=embeddings,
            extractor=extractor,
            graph_version=graph_version,
            components=components,
            workspace=workspace,
            as_of=as_of,
            canaries=canaries,
            rebuild=options.force or (previous is not None and previous.graph_version == graph_version),
            progress=progress,
        )
        manifest = IngestManifest(
            run_id=run_id,
            graph_version=graph_version,
            parent_graph_version=previous.graph_version if previous else None,
            hospital_tenant_ids=tenants,
            started_at=started,
            document_hashes=document_hashes,
            components=components,
            hyperparameters=hyperparameters.model_dump(),
        )

        async with AsyncExitStack() as stack:
            threads = [f"{run_id}:{tenant}" for tenant in tenants]
            if options.checkpoint:
                saver: Any = await stack.enter_async_context(
                    sqlite_checkpointer(cfg.var_dir / "ingest" / "checkpoints.sqlite")
                )
                if not options.resume_run_id:
                    # Only the latest unfinished run can be resumed; older ones are dropped here.
                    await drop_threads(saver, await other_threads(saver, keep=threads))
            else:
                saver = InMemorySaver(serde=checkpoint_serializer())
            graph = build_ingest_graph(deps, saver)

            def config_of(tenant: str) -> RunnableConfig:
                return {"configurable": {"thread_id": f"{run_id}:{tenant}"}, "recursion_limit": 40}

            progress(f"run {run_id}: graph version {graph_version}, extractor {extractor.name}")
            stack.push_async_exit(_resume_hint(run_id, progress))

            # Phase A: everything up to chunking, so the paid part can be estimated first.
            resumed = 0
            for tenant in tenants:
                state = await graph.aget_state(config_of(tenant))
                if state.values:
                    resumed += 1
                    was = state.values["manifest"].graph_version
                    if was != graph_version:
                        raise RuntimeError(
                            f"run {run_id} was started for graph version {was}, but the documents, "
                            f"components or settings now give {graph_version}; start a new run"
                        )
                    continue
                initial: IngestState = {
                    "run_id": run_id,
                    "hospital_tenant_id": tenant,
                    "hyperparameters": hyperparameters.model_dump(),
                    "source_uris": sources[tenant],
                    "manifest": manifest,
                }
                await graph.ainvoke(initial, config_of(tenant), interrupt_after=["chunk"])
            if options.resume_run_id and not resumed:
                raise RuntimeError(f"no checkpoints found for run {run_id}; there is nothing to resume")
            if llm is not None:
                pending: list[Chunk] = []
                for tenant in tenants:
                    values = (await graph.aget_state(config_of(tenant))).values
                    structured_only = set(values.get("audit", {}).get("structured_only_chunks", []))
                    for item in values.get("chunks", []):
                        if item.chunk_id in structured_only:
                            continue
                        known = {m.entity_id for m in gazetteer.find_mentions(item.text)}
                        if len(known) >= cfg.extraction_min_mentions:
                            pending.append(item)
                report.estimate = llm.estimate_cost(pending)
                calls, low, high = (report.estimate[k] for k in ("calls", "low_usd", "high_usd"))
                if llm.replay_only:
                    missing = sum(1 for item in pending if not llm.is_cached(item))
                    if missing:
                        if options.checkpoint:
                            await drop_threads(saver, threads)
                        raise RecordedAnswersMissingError(
                            f"{missing} of {len(pending)} chunks have no recorded answer in "
                            f"{cfg.extraction_cache_file}: the corpus, the chunker, the prompt or the model "
                            "changed after the answers were recorded. Run a live ingest, or use "
                            "--extractor rules"
                        )
                    progress(
                        f"replaying the recorded answers of {llm.model_id} for {len(pending)} chunks; "
                        "no model is called"
                    )
                else:
                    progress(
                        f"LLM extraction: {int(calls)} calls to {llm.model_id} "
                        f"({len(pending) - int(calls)} of {len(pending)} chunks replay from the cache); "
                        f"estimated cost USD {low:.2f} to {high:.2f}; "
                        f"hourly cap USD {cfg.llm_budget_usd_per_hour:.2f}"
                    )
                over = options.max_cost_usd is not None and report.estimate["high_usd"] > options.max_cost_usd
                if options.estimate_only or over:
                    report.status = "estimate"
                    if over:
                        progress(f"stopping: the estimate is above --max-cost {options.max_cost_usd:.2f}")
            elif options.estimate_only:
                report.estimate = {"calls": 0.0, "low_usd": 0.0, "high_usd": 0.0}
                report.status = "estimate"
            if report.status == "estimate":
                if options.checkpoint:
                    await drop_threads(saver, threads)
                return report

            # Phase B: the rest of each graph, shared first.
            finals: dict[str, dict[str, Any]] = {}
            for tenant in tenants:
                state = await graph.aget_state(config_of(tenant))
                if state.next:
                    await graph.ainvoke(None, config_of(tenant))
                finals[tenant] = (await graph.aget_state(config_of(tenant))).values
            if options.checkpoint:
                # The run is complete, so nothing is left to resume: checkpoints of a
                # finished run are dropped. A run that stops early keeps them.
                await drop_threads(saver, threads)
            for tenant in tenants:
                deps.vector_file(tenant).unlink(missing_ok=True)

        # A partition that an earlier, interrupted attempt of this run finished is not in
        # memory; the report and the bundle need it all the same.
        for tenant in tenants:
            if tenant not in deps.partitions:
                stored = await read_partition_from_store(store, tenant)
                if stored is not None:
                    deps.partitions[tenant] = stored

        # --- manifest -------------------------------------------------------------
        totals: Counter[str] = Counter()
        triples: list[Triple] = []
        for tenant, values in finals.items():
            audit = values.get("audit", {})
            counts = dict(audit.get("persist", {}))
            counts.pop("snapshot_blob", None)
            counts.pop("swept_old_records", None)
            counts["triples"] = len(values.get("triples", []))
            totals.update({k: int(v) for k, v in counts.items()})
            triples.extend(values.get("triples", []))
            report.quarantined.update(audit.get("quarantine", {}))
            report.failed_doc_ids.extend(values.get("failed_doc_ids", []))
            partition = deps.partitions.get(tenant)
            report.tenants[tenant] = {
                "counts": counts,
                "chunking": audit.get("chunking", {}),
                "extraction": audit.get("extraction", {}),
                "validation": audit.get("validation", {}),
                "normalization": audit.get("normalization", {}),
                "communities": audit.get("communities", {}),
                "phi_redactions": audit.get("phi_redactions", {}),
                "excluded_patient_resources": audit.get("excluded_patient_resources", {}),
                "dead_letter_chunks": audit.get("dead_letter_chunks", []),
                "visible_snapshot": audit.get("snapshot", {}),
                "checks": audit.get("checks", {}),
                "graph": graph_metrics(partition.entities, partition.edges) if partition else {},
                "errors": list(values.get("errors", [])),
                "node_ms": {e.node: e.duration_ms for e in values.get("trace", [])},
            }
        finished = datetime.now(UTC)
        manifest = manifest.model_copy(
            update={
                "finished_at": finished,
                "counts": dict(totals),
                "quarantined_doc_ids": sorted(report.quarantined),
                "failed_doc_ids": sorted(set(report.failed_doc_ids)),
            }
        )
        await store.write_manifest(manifest)
        report.totals = dict(totals)
        report.finished_at = finished.isoformat(timespec="seconds")
        usage = extractor.usage
        report.cost = {
            "llm_calls": usage.calls,
            "cache_replays": usage.cache_hits,
            "llm_failures": usage.failures,
            "not_recorded": usage.not_recorded,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "cache_read_tokens": usage.cache_read_tokens,
            "usd": round(usage.cost_usd, 4),
            "embeddings_computed": embeddings.computed,
            "embeddings_reused": embeddings.reused,
        }

        # --- quality and gate -----------------------------------------------------
        if options.gold_path is not None and options.gold_path.exists():
            report.quality = score_extraction(
                triples,
                load_gold(options.gold_path),
                skip_doc_ids=report.quarantined,
                only_doc_ids=[doc for doc, owner in tenant_of.items() if owner in tenants],
            )
        checks = [t["checks"] for t in report.tenants.values() if t.get("checks")]
        chunking = [t["chunking"] for t in report.tenants.values() if t.get("chunking")]
        agreement = [
            level for c in checks for level in c.get("vector_agreement", {}).values() if level.get("probes")
        ]
        sent_back = sum(
            int(p.get("chunks_sent_back", 0))
            for t in report.tenants.values()
            for p in t["validation"].values()
        )
        report.gate = {
            "all_documents_loaded": not report.failed_doc_ids,
            "token_limits_respected": all(
                c["max_tokens"] <= hyperparameters.chunk_size_tokens and c["max_wordpieces"] <= 512
                for c in chunking
            ),
            "zero_canary_tokens_in_index": bool(checks) and all(c["canary_hits"] == 0 for c in checks),
            "zero_phi_findings_in_index": bool(checks)
            and all(c["phi_findings_in_index"] == 0 for c in checks),
            "hnsw_agrees_with_store_vector_search": bool(agreement)
            and all(a["mean_recall_at_10"] >= 0.95 and a["top1_agreement"] >= 0.95 for a in agreement),
            "records_read_back_match": bool(checks) and all(c["read_back_matches"] for c in checks),
        }
        report.quality["validation_loop_chunks_sent_back"] = sent_back
        report.quality["semantic_cuts"] = deps.semantic_cuts
        report.status = "completed"

        if options.export_dir is not None:
            for partition in deps.partitions.values():
                partition.write_dir(options.export_dir)
            (options.export_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "graph_version": graph_version,
                        "tenants": sorted(deps.partitions),
                        "extractor": extractor.name,
                        "embedding_model": embedding_model_id(cfg),
                        "embedding_dim": cfg.embedding_dim,
                        "counts": dict(totals),
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
        (workspace / "report.json").write_text(
            json.dumps(report.to_dict(), indent=2, default=str), encoding="utf-8"
        )
        if options.report_path is not None:
            options.report_path.write_text(render_report(report), encoding="utf-8")
        AuditLog(cfg.var_dir / "audit" / "audit.jsonl").append(
            actor="cli:ingest",
            action="ingest.completed",
            target=graph_version,
            outcome="ok" if report.passed else "gate_failed",
            detail={
                "run_id": run_id,
                "tenants": ",".join(tenants),
                "extractor": extractor.name,
                "usd": float(report.cost["usd"]),
                **{f"count_{name}": int(count) for name, count in sorted(totals.items())},
            },
        )
        return report
    finally:
        if own_store:
            await store.close()
        if own_blob:
            await blob.close()


class RecordedAnswersMissingError(RuntimeError):
    """``--extractor replay`` was asked for text the recorded answers do not cover."""


class IngestInterruptedError(RuntimeError):
    """A run stopped before it finished. Its checkpoints are kept; ``run_id`` resumes it."""

    def __init__(self, run_id: str, cause: BaseException) -> None:
        super().__init__(f"ingest run {run_id} stopped: {type(cause).__name__}: {cause}")
        self.run_id = run_id


def _resume_hint(
    run_id: str, progress: Callable[[str], None]
) -> Callable[[type[BaseException] | None, BaseException | None, Any], Awaitable[bool]]:
    """An exit callback: when the graphs stop on an error, say how to continue and name the run."""

    async def on_exit(_kind: type[BaseException] | None, error: BaseException | None, _trace: Any) -> bool:
        if error is None or isinstance(error, RecordedAnswersMissingError):
            # The second is a refusal before any work was done: there is nothing to resume.
            return False
        progress(
            f"run {run_id} stopped before it finished; continue it with: hcgraph ingest --resume {run_id}"
        )
        if isinstance(error, Exception) and not isinstance(error, IngestInterruptedError):
            raise IngestInterruptedError(run_id, error) from error
        return False

    return on_exit


def _delta(previous: dict[str, str], current: dict[str, str]) -> dict[str, int]:
    return {
        "new": len(set(current) - set(previous)),
        "changed": sum(1 for k in current if k in previous and previous[k] != current[k]),
        "unchanged": sum(1 for k in current if previous.get(k) == current[k]),
        "removed": len(set(previous) - set(current)),
    }


# ----------------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------------


def _table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return lines


def _words(name: str) -> str:
    return name.replace("_", " ")


def render_report(report: IngestReport) -> str:
    tenants = report.tenants
    lines = [
        "# Ingest report",
        "",
        "Generated by `hcgraph ingest`. Do not edit by hand.",
        "",
        f"- Run: `{report.run_id}`",
        f"- Graph version: `{report.graph_version}`",
        f"- Extractor: `{report.extractor}`",
        f"- Started: {report.started_at}; finished: {report.finished_at}",
        "- Documents compared with the previous run: "
        + ", ".join(f"{count} {name}" for name, count in report.delta.items()),
        "",
        "## Gate",
        "",
        *_table(
            ["Check", "Result"], [[_words(n), "pass" if ok else "FAIL"] for n, ok in report.gate.items()]
        ),
        "",
        "## Totals",
        "",
        *_table(["Record", "Count"], [[_words(n), f"{c:,}"] for n, c in sorted(report.totals.items())]),
    ]
    if report.cost:
        cost = report.cost
        measured = f"- Measured cost: USD {cost['usd']:.2f}"
        if report.estimate:
            low, high = report.estimate["low_usd"], report.estimate["high_usd"]
            measured += f" (estimate printed before the run: USD {low:.2f} to {high:.2f})"
        lines += [
            "",
            "## Model usage",
            "",
            f"- Calls: {cost['llm_calls']}; replayed from the extraction cache: {cost['cache_replays']}; "
            f"failed and handled by the rule-based extractor: {cost['llm_failures']}"
            + (
                f"; retries with no recorded answer, handled the same way: {cost['not_recorded']}"
                if cost.get("not_recorded")
                else ""
            ),
            f"- Tokens: {cost['input_tokens']:,} in, of which {cost['cache_read_tokens']:,} were read from "
            f"the prompt cache; {cost['output_tokens']:,} out",
            measured,
            f"- Embeddings: {cost.get('embeddings_computed', 0):,} computed, "
            f"{cost.get('embeddings_reused', 0):,} reused from the content-hash cache",
        ]

    rows = []
    for tenant, data in tenants.items():
        c = data["counts"]
        vectors = " / ".join(str(c.get(f"vectors_{level}", 0)) for level in ("chunk", "entity", "community"))
        rows.append(
            [tenant]
            + [c.get(k, 0) for k in ("documents", "chunks", "entities", "edges", "triples", "communities")]
            + [vectors]
        )
    headers = ["Tenant", "Documents", "Chunks", "Entities", "Edges", "Triples", "Communities"]
    lines += ["", "## Per tenant partition", ""]
    lines += _table([*headers, "Vectors (chunk / entity / community)"], rows)

    rows = []
    for tenant, data in tenants.items():
        seen = data.get("visible_snapshot", {})
        rows.append(
            [
                tenant,
                seen.get("entities", 0),
                seen.get("active_edges", 0),
                seen.get("communities", 0),
                f"{float(seen.get('largest_component_share', 0)):.0%}",
                seen.get("mean_degree", 0),
            ]
        )
    lines += ["", "What each tenant can see (the shared partition merged with its own):", ""]
    lines += _table(
        ["Tenant", "Entities", "Edges in force", "Communities", "Largest component", "Mean degree"], rows
    )

    if report.quarantined:
        lines += ["", "## Quarantined documents", ""]
        lines += _table(
            ["Document", "Reason"],
            [[doc, _words(reason)] for doc, reason in sorted(report.quarantined.items())],
        )

    rows = []
    for tenant, data in tenants.items():
        chunking, passes = data.get("chunking", {}), data.get("validation", {}).values()
        rows.append(
            [
                tenant,
                chunking.get("chunks", 0),
                chunking.get("table_chunks", 0),
                chunking.get("max_tokens", 0),
                chunking.get("max_wordpieces", 0),
                sum(int(p.get("rejected", 0)) for p in passes),
                sum(int(p.get("chunks_sent_back", 0)) for p in passes),
                len(data.get("dead_letter_chunks", [])),
            ]
        )
    lines += ["", "## Chunking and validation", ""]
    lines += _table(
        [
            "Tenant",
            "Chunks",
            "Table chunks",
            "Max tokens",
            "Max WordPieces",
            "Triples rejected",
            "Chunks sent back",
            "Dead letters",
        ],
        rows,
    )

    quality = report.quality
    if quality.get("strict"):
        strict, corpus = quality["strict"], quality["corpus"]
        lines += [
            "",
            "## Extraction accuracy against the fact file",
            "",
            f"- Gold triples: {quality['gold_triples']:,}; extracted: {quality['extracted_triples']:,}",
            f"- Strict (the same document's gold list): precision {strict['precision']:.3f}, "
            f"recall {strict['recall']:.3f}, F1 {strict['f1']:.3f}",
            f"- Corpus (a fact that any readable document states): precision {corpus['precision']:.3f}, "
            f"recall {corpus['recall']:.3f}, F1 {corpus['f1']:.3f}",
            f"- Unverified triples (in no gold list): {quality['unverified_triples']:,}",
            "",
        ]
        lines += _table(
            ["Relation", "Found", "Missed", "Unverified", "Recall"],
            [
                [relation, row.get("tp", 0), row.get("fn", 0), row.get("fp", 0), f"{row['recall']:.3f}"]
                for relation, row in quality["by_relation"].items()
            ],
        )

    rows = []
    for tenant, data in tenants.items():
        checks = data.get("checks", {})
        agreement = checks.get("vector_agreement", {})
        overlap = " / ".join(
            f"{agreement[level]['mean_recall_at_10']:.2f}" if level in agreement else "n/a"
            for level in ("chunk", "entity", "community")
        )
        latency = checks.get("point_read_ms", {})
        rows.append(
            [
                tenant,
                checks.get("canary_hits", "n/a"),
                checks.get("phi_findings_in_index", "n/a"),
                overlap,
                f"{latency.get('p50', 0)} / {latency.get('p95', 0)}",
            ]
        )
    lines += ["", "## Audit checks per tenant", ""]
    lines += _table(
        [
            "Tenant",
            "Canary hits",
            "PHI findings",
            "HNSW recall@10 against the store (chunk / entity / community)",
            "Point read p50 / p95 ms",
        ],
        rows,
    )
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------
# Command line
# ----------------------------------------------------------------------------


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--source", type=Path, help="directory with the documents and manifest.json to upload first"
    )
    parser.add_argument("--tenant", action="append", help="ingest only this tenant partition (repeatable)")
    parser.add_argument(
        "--extractor",
        choices=["auto", "rules", "llm", "replay"],
        default="auto",
        help="replay: the recorded model answers only (no API key, no cost)",
    )
    parser.add_argument(
        "--force", action="store_true", help="rebuild even if this graph version is already stored"
    )
    parser.add_argument("--resume", metavar="RUN_ID", help="continue a run that was interrupted")
    parser.add_argument("--gold", type=Path, help="gold triples file to score extraction against")
    parser.add_argument(
        "--canaries", type=Path, help="PHI canary tokens the audit must not find in any index"
    )
    parser.add_argument("--export-snapshot", type=Path, help="write the bundled snapshot to this directory")
    parser.add_argument("--report", type=Path, help="write the markdown report to this file")
    parser.add_argument("--estimate-only", action="store_true", help="print the LLM cost estimate and stop")
    parser.add_argument(
        "--max-cost", type=float, help="stop if the estimated cost is above this many US dollars"
    )
    parser.add_argument("--no-checkpoint", action="store_true", help="keep checkpoints in memory only")


def options_from(args: argparse.Namespace) -> IngestOptions:
    return IngestOptions(
        source_dir=args.source,
        tenants=args.tenant,
        extractor=args.extractor,
        force=args.force,
        resume_run_id=args.resume,
        gold_path=args.gold,
        canaries_path=args.canaries,
        export_dir=args.export_snapshot,
        report_path=args.report,
        checkpoint=not args.no_checkpoint,
        max_cost_usd=args.max_cost,
        estimate_only=args.estimate_only,
    )


def run_cli(args: argparse.Namespace) -> int:
    def progress(message: str) -> None:
        print(message, flush=True)

    try:
        report = asyncio.run(run_ingest(options_from(args), progress=progress))
    except (IngestInterruptedError, RecordedAnswersMissingError) as stopped:
        print(f"error: {stopped}", file=sys.stderr)
        return 1
    print(f"\nrun {report.run_id}: {report.status}; graph version {report.graph_version}")
    if report.totals:
        print("  " + ", ".join(f"{name}={count}" for name, count in sorted(report.totals.items())))
    for name, ok in report.gate.items():
        print(f"  {'pass' if ok else 'FAIL'}  {name.replace('_', ' ')}")
    if report.quality.get("strict"):
        strict, corpus = report.quality["strict"], report.quality["corpus"]
        print(
            f"  extraction F1 {strict['f1']:.3f} strict "
            f"(P {strict['precision']:.3f}, R {strict['recall']:.3f}); "
            f"{corpus['f1']:.3f} against the whole corpus"
        )
    if report.cost.get("llm_calls"):
        print(f"  LLM: {report.cost['llm_calls']} calls, USD {report.cost['usd']:.2f}")
    return 0 if report.status == "estimate" or report.passed else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m hcgraph.pipelines.ingest", description=__doc__.splitlines()[0]
    )
    add_arguments(parser)
    parser.set_defaults(source=None)
    return run_cli(parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())


__all__ = [
    "IngestInterruptedError",
    "IngestOptions",
    "IngestReport",
    "RecordedAnswersMissingError",
    "render_report",
    "run_ingest",
    "stage_corpus",
]
