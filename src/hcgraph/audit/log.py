"""Append-only, hash-chained audit log.

Each entry stores the hash of the previous entry, so removing or editing any
line breaks the chain and ``verify()`` reports where. Entries hold IDs, hashes
and versions, never query text or PHI.

Backend: a JSONL file (one process appends under a lock). The Cosmos-backed
variant for multi-worker deployments is added with the telemetry store.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import Field

from hcgraph.schemas import Record, utcnow

GENESIS_HASH = "0" * 64


class AuditEntry(Record):
    seq: int = Field(ge=1)
    timestamp: datetime = Field(default_factory=utcnow)
    #: Who: API key ID (never the key), or "system".
    actor: str
    role: str = ""
    hospital_tenant_id: str = ""
    #: What: e.g. "query.answered", "config.changed", "graph.promoted", "key.revoked".
    action: str
    #: On what: trace ID, config snapshot ID, graph version...
    target: str = ""
    outcome: str = "ok"
    detail: dict[str, str | int | float | bool] = Field(default_factory=dict)
    versions: dict[str, str] = Field(default_factory=dict)
    prev_hash: str
    entry_hash: str = ""

    def compute_hash(self) -> str:
        body = self.model_dump(mode="json", exclude={"entry_hash"})
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()


class ChainVerification(Record):
    ok: bool
    entries: int
    #: Sequence number of the first broken entry, when not ok.
    broken_at: int | None = None
    reason: str = ""


class AuditLog:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._seq, self._last_hash = self._tail()

    def _tail(self) -> tuple[int, str]:
        last: AuditEntry | None = None
        for last in self.entries():  # noqa: B007
            pass
        return (last.seq, last.entry_hash) if last else (0, GENESIS_HASH)

    def entries(self) -> Iterator[AuditEntry]:
        if not self._path.exists():
            return
        with self._path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield AuditEntry.model_validate_json(line)

    def append(
        self,
        *,
        actor: str,
        action: str,
        target: str = "",
        role: str = "",
        hospital_tenant_id: str = "",
        outcome: str = "ok",
        detail: dict[str, Any] | None = None,
        versions: dict[str, str] | None = None,
    ) -> AuditEntry:
        with self._lock:
            entry = AuditEntry(
                seq=self._seq + 1,
                actor=actor,
                role=role,
                hospital_tenant_id=hospital_tenant_id,
                action=action,
                target=target,
                outcome=outcome,
                detail=detail or {},
                versions=versions or {},
                prev_hash=self._last_hash,
            )
            entry.entry_hash = entry.compute_hash()
            with self._path.open("a", encoding="utf-8") as handle:
                handle.write(entry.model_dump_json() + "\n")
                handle.flush()
            self._seq, self._last_hash = entry.seq, entry.entry_hash
            return entry

    def verify(self) -> ChainVerification:
        """Walk the chain from the first entry. Detects edits, deletions and reordering."""
        prev_hash = GENESIS_HASH
        count = 0
        for entry in self.entries():
            count += 1
            if entry.seq != count:
                return ChainVerification(ok=False, entries=count, broken_at=entry.seq, reason="sequence gap")
            if entry.prev_hash != prev_hash:
                return ChainVerification(
                    ok=False, entries=count, broken_at=entry.seq, reason="previous hash mismatch"
                )
            if entry.compute_hash() != entry.entry_hash:
                return ChainVerification(
                    ok=False, entries=count, broken_at=entry.seq, reason="entry was modified"
                )
            prev_hash = entry.entry_hash
        return ChainVerification(ok=True, entries=count)
