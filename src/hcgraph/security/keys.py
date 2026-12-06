"""API keys: generation, hashed storage, lookup, revocation.

Only SHA-256 hashes are stored (``config/api_keys.yaml``, git-ignored). A key is
shown once, when it is created. Keys look like ``hcg_<32 random characters>`` so
the log redaction filter and secret scanners can recognise them.

The store reads the file again when another process changed it, so a key
revoked or rotated with the CLI stops working in a running server at once.
"""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import secrets
import string
from datetime import datetime
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field, field_validator

from hcgraph.schemas import ALL_HOSPITALS, Record, TenantId, utcnow
from hcgraph.security.roles import Role, Scope, has_scope

KEY_PREFIX = "hcg_"
_ALPHABET = string.ascii_letters + string.digits


def _a_hospital(tenant: str) -> str:
    """A key belongs to one hospital. ``all_hospitals`` is the view an admin's scope grants, not a tenant."""
    if tenant == ALL_HOSPITALS:
        raise ValueError(f"{ALL_HOSPITALS!r} is not a tenant a key can belong to")
    return tenant


class ApiKeyRecord(Record):
    key_id: str
    key_hash: str
    hospital_tenant_id: TenantId
    role: Role
    label: str = ""
    created_at: datetime = Field(default_factory=utcnow)
    revoked_at: datetime | None = None
    #: Requests per minute for this key; ``None`` means the tenant default applies.
    rate_limit_per_minute: int | None = None
    #: Load-shedding class of the key's requests (M11). A request may lower it with the
    #: ``X-HCGraph-Priority`` header, never raise it.
    priority: Literal["interactive", "evaluation", "batch"] = "interactive"

    _hospital = field_validator("hospital_tenant_id")(_a_hospital)

    @property
    def active(self) -> bool:
        return self.revoked_at is None


class Principal(Record):
    """Who is calling, resolved from a key. Passed to every handler."""

    key_id: str
    hospital_tenant_id: TenantId
    role: Role

    _hospital = field_validator("hospital_tenant_id")(_a_hospital)

    @property
    def graph_scope(self) -> str:
        """The graph this caller reads: its own hospital's (with the shared library), or for an
        admin every hospital's (ADR 0013). Billing, quotas and the audit log stay with its own."""
        return ALL_HOSPITALS if has_scope(self.role, Scope.QUERY_ALL_HOSPITALS) else self.hospital_tenant_id


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def generate_key() -> str:
    return KEY_PREFIX + "".join(secrets.choice(_ALPHABET) for _ in range(32))


class ApiKeyStore:
    """File-backed key registry. Small and read-mostly, so it is loaded whole."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._records: dict[str, ApiKeyRecord] = {}
        self._stamp: tuple[int, int] | None = None
        self.reload()

    def _file_stamp(self) -> tuple[int, int] | None:
        try:
            stat = self._path.stat()
        except FileNotFoundError:
            return None
        return stat.st_mtime_ns, stat.st_size

    def reload(self) -> None:
        stamp = self._file_stamp()
        records: dict[str, ApiKeyRecord] = {}
        if stamp is not None:
            raw = yaml.safe_load(self._path.read_text(encoding="utf-8")) or {}
            for item in raw.get("keys", []):
                record = ApiKeyRecord.model_validate(item)
                records[record.key_id] = record
        self._records = records
        self._stamp = stamp

    def refresh(self) -> None:
        """Reload when another process (the CLI) changed the file."""
        if self._file_stamp() != self._stamp:
            # Caught mid-write: the next call reads it.
            with contextlib.suppress(yaml.YAMLError, ValueError, OSError):
                self.reload()

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"keys": [r.model_dump(mode="json") for r in self._records.values()]}
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
        tmp.chmod(0o600)
        tmp.replace(self._path)
        self._stamp = self._file_stamp()

    def create(
        self,
        *,
        hospital_tenant_id: str,
        role: Role,
        label: str = "",
        rate_limit_per_minute: int | None = None,
        priority: Literal["interactive", "evaluation", "batch"] = "interactive",
    ) -> tuple[str, ApiKeyRecord]:
        """Returns ``(plaintext key, record)``. The plaintext is not stored anywhere."""
        self.refresh()  # never overwrite a key another process added
        key = generate_key()
        record = ApiKeyRecord(
            key_id="key_" + secrets.token_hex(6),
            key_hash=hash_key(key),
            hospital_tenant_id=hospital_tenant_id,
            role=role,
            label=label,
            rate_limit_per_minute=rate_limit_per_minute,
            priority=priority,
        )
        self._records[record.key_id] = record
        self._save()
        return key, record

    def revoke(self, key_id: str) -> ApiKeyRecord:
        self.refresh()
        record = self._records[key_id]
        record.revoked_at = utcnow()
        self._save()
        return record

    def rotate(self, key_id: str) -> tuple[str, ApiKeyRecord]:
        """Revoke ``key_id`` and issue a replacement with the same tenant, role and label."""
        old = self.revoke(key_id)
        return self.create(
            hospital_tenant_id=old.hospital_tenant_id,
            role=old.role,
            label=old.label,
            rate_limit_per_minute=old.rate_limit_per_minute,
            priority=old.priority,
        )

    def authenticate(self, presented: str | None) -> Principal | None:
        """Constant-time comparison against every active key hash."""
        if not presented or not presented.startswith(KEY_PREFIX):
            return None
        self.refresh()
        candidate = hash_key(presented)
        match: ApiKeyRecord | None = None
        for record in self._records.values():
            if hmac.compare_digest(record.key_hash, candidate) and record.active:
                match = record
        if match is None:
            return None
        return Principal(key_id=match.key_id, hospital_tenant_id=match.hospital_tenant_id, role=match.role)

    def get(self, key_id: str) -> ApiKeyRecord | None:
        self.refresh()
        return self._records.get(key_id)

    def list(self) -> list[ApiKeyRecord]:
        self.refresh()
        return list(self._records.values())
