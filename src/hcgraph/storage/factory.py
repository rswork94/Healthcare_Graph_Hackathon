"""Pick the storage backend from ``Settings.storage_backend``.

The Azure SDKs are imported only when the ``azure`` backend is selected, so the
``local`` backend (and every test that uses it) never loads them.
"""

from __future__ import annotations

from hcgraph.config import Settings, get_settings
from hcgraph.storage.local import LocalBlobStore, LocalGraphStore
from hcgraph.storage.protocols import BlobStore, GraphStore


def build_blob_store(settings: Settings | None = None) -> BlobStore:
    settings = settings or get_settings()
    if settings.storage_backend == "local":
        return LocalBlobStore(settings.data_dir / "processed" / "blob")
    if settings.storage_backend == "azure":
        from hcgraph.storage.azure_blob import AzureBlobStore

        return AzureBlobStore(settings.blob_connection_string.get_secret_value())
    raise ValueError(f"unknown storage backend: {settings.storage_backend!r}")


def build_graph_store(settings: Settings | None = None) -> GraphStore:
    settings = settings or get_settings()
    if settings.storage_backend == "local":
        return LocalGraphStore(settings.data_dir / "processed" / "graph")
    if settings.storage_backend == "azure":
        from hcgraph.storage.cosmos import CosmosGraphStore

        return CosmosGraphStore(
            endpoint=settings.cosmos_endpoint,
            key=settings.cosmos_key.get_secret_value(),
            database=settings.cosmos_database,
            container=settings.cosmos_container_graph,
            embedding_dim=settings.embedding_dim,
        )
    raise ValueError(f"unknown storage backend: {settings.storage_backend!r}")
