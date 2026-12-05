"""``BlobStore`` on Azure Blob Storage (Azurite locally), through the async SDK.

The client is built from the connection string on first use; the string is never
logged and never appears in an error raised here. Containers are created the
first time something is written to them. Reads from a container that does not
exist behave like reads of a missing blob.
"""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Mapping

from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError
from azure.storage.blob.aio import BlobClient, BlobServiceClient

from hcgraph.storage.errors import NotFoundError
from hcgraph.storage.local import validate_blob_name, validate_container, validate_metadata

# The SDK logs two INFO records (URL and headers, no body, credentials redacted) for every
# request. They go to this logger, which stays at WARNING unless an operator lowers it.
sdk_logger = logging.getLogger("hcgraph.storage.sdk.blob")
if sdk_logger.level == logging.NOTSET:
    sdk_logger.setLevel(logging.WARNING)


class AzureBlobStore:
    """Raw documents and graph snapshots in Azure Blob Storage."""

    def __init__(self, connection_string: str) -> None:
        self._connection_string = connection_string
        self._service: BlobServiceClient | None = None
        self._known_containers: set[str] = set()

    def _client(self) -> BlobServiceClient:
        if self._service is None:
            self._service = BlobServiceClient.from_connection_string(
                self._connection_string, logger=sdk_logger
            )
        return self._service

    def _blob(self, container: str, name: str) -> BlobClient:
        validate_container(container)
        validate_blob_name(name)
        return self._client().get_blob_client(container, name)

    async def _ensure_container(self, container: str) -> None:
        if container in self._known_containers:
            return
        with contextlib.suppress(ResourceExistsError):
            await self._client().create_container(container)
        self._known_containers.add(container)

    async def put(
        self, container: str, name: str, data: bytes, metadata: Mapping[str, str] | None = None
    ) -> None:
        """Create or overwrite. The blob's metadata becomes exactly ``metadata`` (none clears it)."""
        blob = self._blob(container, name)
        clean = validate_metadata(metadata)
        await self._ensure_container(container)
        try:
            await blob.upload_blob(bytes(data), overwrite=True, metadata=clean or None)
        except ResourceNotFoundError:
            # The container was deleted behind our back: create it again and retry once.
            self._known_containers.discard(container)
            await self._ensure_container(container)
            await blob.upload_blob(bytes(data), overwrite=True, metadata=clean or None)

    async def get(self, container: str, name: str) -> bytes:
        blob = self._blob(container, name)
        try:
            stream = await blob.download_blob()
            return await stream.readall()
        except ResourceNotFoundError:
            raise NotFoundError(f"{container}/{name}") from None

    async def exists(self, container: str, name: str) -> bool:
        return bool(await self._blob(container, name).exists())

    async def list(self, container: str, prefix: str = "") -> list[str]:
        validate_container(container)
        client = self._client().get_container_client(container)
        try:
            names = [name async for name in client.list_blob_names(name_starts_with=prefix or None)]
        except ResourceNotFoundError:
            return []
        return sorted(names)

    async def metadata(self, container: str, name: str) -> dict[str, str]:
        blob = self._blob(container, name)
        try:
            properties = await blob.get_blob_properties()
        except ResourceNotFoundError:
            raise NotFoundError(f"{container}/{name}") from None
        return {str(key): str(value) for key, value in (properties.metadata or {}).items()}

    async def delete(self, container: str, name: str) -> None:
        blob = self._blob(container, name)
        try:
            await blob.delete_blob(delete_snapshots="include")
        except ResourceNotFoundError:
            return

    async def close(self) -> None:
        """Release connections. Safe to call more than once; the next call reconnects."""
        service, self._service = self._service, None
        self._known_containers.clear()
        if service is not None:
            await service.close()
