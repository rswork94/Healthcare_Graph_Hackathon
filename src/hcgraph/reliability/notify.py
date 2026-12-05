"""The optional alert webhook: one JSON POST per operational event. Off unless a URL is set.

Events: incidents opening and changing state, remediation proposals and their
outcome, a tenant exhausting its budget, a key flagged for repeated attacks,
an SLO burn alert. The payload carries IDs, states and metric values only:
never query text, answers or PHI. With ``HCGRAPH_ALERT_WEBHOOK_SECRET`` set,
the body is signed (``X-HCGraph-Signature: sha256=<hex HMAC>``) so the
receiver can check it came from this service.

Sending runs in the background through the ``webhook`` dependency (its own
breaker, timeout and pool), so a slow or dead receiver never delays a request.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
from collections import deque
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import httpx

from hcgraph.logsetup import log
from hcgraph.reliability.dependency import Dependency, DependencyUnavailableError

logger = logging.getLogger(__name__)


class WebhookNotifier:
    def __init__(
        self,
        url: str | None,
        dependency: Dependency,
        *,
        secret: str | None = None,
        environment: str = "dev",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if url and urlparse(url).scheme not in {"http", "https"}:
            raise ValueError("the alert webhook URL must be http or https")
        self.url = url or None
        self.dependency = dependency
        self._secret = secret.encode() if secret else None
        self.environment = environment
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._tasks: set[asyncio.Task[Any]] = set()
        self.sent = 0
        self.failed = 0
        self.recent: deque[dict[str, Any]] = deque(maxlen=50)

    @property
    def enabled(self) -> bool:
        return self.url is not None

    def payload(self, event: str, detail: dict[str, Any]) -> dict[str, Any]:
        return {
            "event": event,
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "service": "hcgraph",
            "environment": self.environment,
            "detail": detail,
        }

    def notify(self, event: str, detail: dict[str, Any]) -> None:
        """Fire and forget. A no-op when no URL is configured or there is no running loop."""
        if not self.enabled:
            return
        try:
            task = asyncio.get_running_loop().create_task(self.send(event, detail))
        except RuntimeError:
            return
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def send(self, event: str, detail: dict[str, Any]) -> bool:
        if self.url is None:
            return False
        body = json.dumps(self.payload(event, detail), default=str, sort_keys=True).encode()
        headers = {"Content-Type": "application/json", "User-Agent": "hcgraph-alerts/1"}
        if self._secret is not None:
            digest = hmac.new(self._secret, body, hashlib.sha256).hexdigest()
            headers["X-HCGraph-Signature"] = f"sha256={digest}"
        if self._client is None:
            self._client = httpx.AsyncClient(transport=self._transport, follow_redirects=False)
        client = self._client
        url = self.url

        async def post() -> httpx.Response:
            response = await client.post(url, content=body, headers=headers)
            response.raise_for_status()
            return response

        ok = False
        try:
            await self.dependency.call(post)
            ok = True
            self.sent += 1
        except (DependencyUnavailableError, TimeoutError, httpx.HTTPError) as exc:
            self.failed += 1
            log(logger, logging.WARNING, "alert webhook failed", event_type=event, error=type(exc).__name__)
        self.recent.append({"event": event, "ok": ok, "at": datetime.now(UTC).isoformat(timespec="seconds")})
        return ok

    async def drain(self, timeout_s: float = 2.0) -> None:
        if self._tasks:
            await asyncio.wait(list(self._tasks), timeout=timeout_s)

    async def close(self) -> None:
        await self.drain()
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def describe(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "signed": self._secret is not None,
            "sent": self.sent,
            "failed": self.failed,
            "recent": list(self.recent)[-10:],
        }
