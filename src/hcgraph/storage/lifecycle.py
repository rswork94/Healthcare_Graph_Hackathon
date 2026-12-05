"""Graph versions on storage: finding them, loading any one of them, and serving the active one.

Every ingest writes each partition's bundle to Blob Storage under
``<partition>/<graph_version>/`` (see ``write_partition_to_blob``), so older versions
stay loadable after the graph store has been swept. A version is looked for in
three places, in this order: that bundle, the graph store (when it holds exactly
that version), and the bundled snapshot committed with the repository.

The registry (``hcgraph.versioning.lifecycle``) decides which version a tenant is
served; this module turns that decision into partition records.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

from hcgraph.logsetup import log
from hcgraph.schemas.common import SHARED_TENANT
from hcgraph.schemas.lifecycle import GraphDiff, TenantVersions, VersionEntry
from hcgraph.storage.protocols import BlobStore, GraphStore
from hcgraph.storage.snapshot import (
    RECORDS_NAME,
    VECTORS_NAME,
    PartitionRecords,
    load_partition,
    merge_edges,
    merge_entities,
)
from hcgraph.versioning.diff import GraphContent, graph_diff
from hcgraph.versioning.lifecycle import VersionRegistry, base_version

logger = logging.getLogger(__name__)


def partitions_of(tenant: str) -> list[str]:
    """The partitions a tenant's view is built from, shared library first."""
    return [SHARED_TENANT] if tenant == SHARED_TENANT else [SHARED_TENANT, tenant]


class GraphLifecycle:
    def __init__(
        self,
        registry: VersionRegistry,
        *,
        blob: BlobStore | None,
        container: str,
        store: GraphStore | None = None,
        bundled_dir: Path | None = None,
    ) -> None:
        self.registry = registry
        self.blob = blob
        self.container = container
        self.store = store
        self.bundled_dir = bundled_dir
        self._records: dict[tuple[str, str], PartitionRecords] = {}

    # --- loading ----------------------------------------------------------------------

    async def records(self, partition: str, graph_version: str) -> PartitionRecords | None:
        """One partition at one version, or ``None`` when no copy of it is left anywhere."""
        key = (partition, graph_version)
        if key in self._records:
            return self._records[key]
        found: PartitionRecords | None = None
        prefix = f"{partition}/{graph_version}"
        try:
            if self.blob is not None and await self.blob.exists(self.container, f"{prefix}/{RECORDS_NAME}"):
                found = PartitionRecords.from_bundle(
                    await self.blob.get(self.container, f"{prefix}/{RECORDS_NAME}"),
                    await self.blob.get(self.container, f"{prefix}/{VECTORS_NAME}"),
                )
        except (OSError, ValueError, KeyError) as exc:
            log(
                logger,
                logging.WARNING,
                "version bundle unreadable",
                partition=partition,
                error=type(exc).__name__,
            )
        if (
            found is None
            and self.store is not None
            and await self.store.partition_version(partition) == graph_version
        ):
            found, _ = await load_partition(partition, store=self.store)
        if found is None and self.bundled_dir is not None:
            bundled = PartitionRecords.read_dir(self.bundled_dir, partition)
            if bundled is not None and bundled.graph_version == graph_version:
                found = bundled
        if found is not None:
            self._records[key] = found
        return found

    async def served(self, partition: str) -> tuple[PartitionRecords | None, str]:
        """What is served without a registry: the graph store, else the bundled snapshot."""
        records, source = await load_partition(partition, store=self.store, bundled_dir=self.bundled_dir)
        if records is not None:
            self._records.setdefault((partition, records.graph_version), records)
        return records, source

    async def bundle_versions(self, partition: str) -> list[str]:
        if self.blob is None:
            return []
        try:
            names = await self.blob.list(self.container, prefix=f"{partition}/")
        except (OSError, ValueError):
            return []
        found = set()
        for name in names:
            parts = name.split("/")
            if len(parts) == 3 and parts[0] == partition and parts[2] == RECORDS_NAME:
                found.add(parts[1])
        return sorted(found)

    # --- registration -------------------------------------------------------------------

    @staticmethod
    def _entry(graph_version: str, parts: list[PartitionRecords], source: str) -> VersionEntry:
        content = view_of(parts)
        return VersionEntry(
            graph_version=graph_version,
            partitions={p.hospital_tenant_id: p.graph_version for p in parts},
            entities=len(content.entities),
            edges=len(content.edges),
            documents=len(content.documents),
            source=source,
        )

    async def bootstrap(self, tenant: str, parts: list[PartitionRecords], source: str = "") -> None:
        """Register what is being served when the tenant has no registry yet (it becomes active)."""
        if self.registry.load(tenant).active is not None or not parts:
            return
        own = next((p for p in parts if p.hospital_tenant_id == tenant), parts[-1])
        self.registry.register(tenant, self._entry(own.graph_version, parts, source), actor="system")

    async def _parts_for(
        self, tenant: str, graph_version: str, state: TenantVersions
    ) -> list[PartitionRecords]:
        """The partitions of a version that is not registered yet."""
        parts: list[PartitionRecords] = []
        for partition in partitions_of(tenant):
            records = await self.records(partition, graph_version)
            if records is None and partition != tenant:
                # Only the tenant was re-ingested: it is served with the shared library of the
                # active version, or with whatever shared library is served today.
                active = state.entry(state.active) if state.active else None
                pinned = active.partitions.get(partition) if active is not None else None
                records = await self.records(partition, pinned) if pinned else None
                if records is None:
                    records, _ = await self.served(partition)
            if records is not None:
                parts.append(records)
        return parts

    async def sync(self, tenant: str) -> TenantVersions:
        """Register every version of the tenant found on storage that the registry does not know yet."""
        state = self.registry.load(tenant)
        current, source = await self.served(tenant)
        found: dict[str, str] = {v: "blob" for v in await self.bundle_versions(tenant)}
        order: list[str] = []
        if current is not None:
            found.setdefault(current.graph_version, source)
            if state.active is None:
                order.append(current.graph_version)  # bootstrap: what is served today becomes active
        order += [v for v in sorted(found) if v not in order]
        for graph_version in order:
            if state.entry(graph_version) is not None:
                continue
            parts = await self._parts_for(tenant, graph_version, state)
            if not any(p.hospital_tenant_id == tenant for p in parts):
                continue
            state = self.registry.register(tenant, self._entry(graph_version, parts, found[graph_version]))
        return state

    # --- serving ---------------------------------------------------------------------------

    async def pinned_parts(
        self, tenant: str, *, as_of: date | None = None, override: str | None = None
    ) -> list[PartitionRecords] | None:
        """The partitions of the version the registry points at (or ``override``), shared first.

        An "as of" request is served from the version that was active on that day when the
        history covers it, else from the active one. ``None`` means "no decision": the caller
        serves what it would serve without a registry.
        """
        state = self.registry.load(tenant)
        chosen = override or (self.registry.active_on(tenant, as_of) if as_of else None) or state.active
        if chosen is None:
            return None
        chosen = base_version(chosen)
        entry = state.entry(chosen)
        partitions = (
            dict(entry.partitions) if entry is not None else {p: chosen for p in partitions_of(tenant)}
        )
        parts: list[PartitionRecords] = []
        for partition in partitions_of(tenant):
            version = partitions.get(partition, chosen)
            records = await self.records(partition, version)
            if records is None and partition != tenant and entry is None:
                records, _ = await self.served(partition)
            if records is None:
                log(
                    logger,
                    logging.ERROR,
                    "pinned graph version is not loadable; serving the default",
                    tenant=tenant,
                    graph_version=chosen,
                    partition=partition,
                )
                return None
            parts.append(records)
        return parts

    # --- comparing ---------------------------------------------------------------------------

    async def view(self, tenant: str, graph_version: str) -> GraphContent:
        parts = await self.pinned_parts(tenant, override=graph_version)
        if parts is None:
            raise LookupError(f"graph version {graph_version} of {tenant} is not loadable")
        return view_of(parts)

    async def diff(self, tenant: str, from_version: str, to_version: str) -> GraphDiff:
        before = await self.view(tenant, from_version)
        after = await self.view(tenant, to_version)
        return graph_diff(from_version, to_version, before, after)


def view_of(parts: list[PartitionRecords]) -> GraphContent:
    """The merged view of some partitions (what a snapshot of them would contain)."""
    tenant = parts[-1].hospital_tenant_id if parts else SHARED_TENANT
    return GraphContent.of(
        [d for p in parts for d in p.documents],
        merge_entities(tenant, [p.entities for p in parts]),
        merge_edges(tenant, [p.edges for p in parts]),
    )
