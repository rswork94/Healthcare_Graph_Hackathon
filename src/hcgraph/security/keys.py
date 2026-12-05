"""API keys: generation, hashed storage, lookup, revocation.

Only SHA-256 hashes are stored (``config/api_keys.yaml``, git-ignored). A key is
shown once, when it is created. Keys look like ``hcg_<32 random characters>`` so
the log redaction filter and secret scanners can recognise them.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import string
from datetime import datetime
from pathlib import Path

import yaml
from pydantic import Field

from hcgraph.schemas import Record, TenantId, utcnow
from hcgraph.security.roles import Role

KEY_PREFIX = "hcg_"
_ALPHABET = string.ascii_letters + string.digits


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

    @property
    def active(self) -> bool:
        return self.revoked_at is None


class Principal(Record):
    """Who is calling, resolved from a key. Passed to every handler."""

    key_id: str
    hospital_tenant_id: TenantId
    role: Role


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def generate_key() -> str:
    return KEY_PREFIX + "".join(secrets.choice(_ALPHABET) for _ in range(32))


class ApiKeyStore:
    """File-backed key registry. Small and read-mostly, so it is loaded whole."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._records: dict[str, ApiKeyRecord] = {}
        self.reload()

    def reload(self) -> None:
        self._records = {}
        if not self._path.exists():
            return
        raw = yaml.safe_load(self._path.read_text(encoding="utf-8")) or {}
        for item in raw.get("keys", []):
            record = ApiKeyRecord.model_validate(item)
            self._records[record.key_id] = record

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"keys": [r.model_dump(mode="json") for r in self._records.values()]}
        self._path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
        self._path.chmod(0o600)

    def create(
        self,
        *,
        hospital_tenant_id: str,
        role: Role,
        label: str = "",
        rate_limit_per_minute: int | None = None,
    ) -> tuple[str, ApiKeyRecord]:
        """Returns ``(plaintext key, record)``. The plaintext is not stored anywhere."""
        key = generate_key()
        record = ApiKeyRecord(
            key_id="key_" + secrets.token_hex(6),
            key_hash=hash_key(key),
            hospital_tenant_id=hospital_tenant_id,
            role=role,
            label=label,
            rate_limit_per_minute=rate_limit_per_minute,
        )
        self._records[record.key_id] = record
        self._save()
        return key, record

    def revoke(self, key_id: str) -> ApiKeyRecord:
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
        )

    def authenticate(self, presented: str | None) -> Principal | None:
        """Constant-time comparison against every active key hash."""
        if not presented or not presented.startswith(KEY_PREFIX):
            return None
        candidate = hash_key(presented)
        match: ApiKeyRecord | None = None
        for record in self._records.values():
            if hmac.compare_digest(record.key_hash, candidate) and record.active:
                match = record
        if match is None:
            return None
        return Principal(key_id=match.key_id, hospital_tenant_id=match.hospital_tenant_id, role=match.role)

    def list(self) -> list[ApiKeyRecord]:
        return list(self._records.values())
