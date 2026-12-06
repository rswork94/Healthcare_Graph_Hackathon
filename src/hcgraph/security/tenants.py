"""The tenant registry: which hospitals are onboarded, and their budgets, quotas and limits.

A tenant that is not in the registry still works with the service defaults
(``HCGRAPH_TENANT_BUDGET_USD_PER_DAY``, ``HCGRAPH_TENANT_DAILY_REQUEST_QUOTA``,
``HCGRAPH_RATE_LIMIT_PER_TENANT_PER_MINUTE``); ``hcgraph tenant create`` adds an
explicit entry, ``hcgraph tenant purge`` marks it offboarded. The file lives
under ``var/tenants/`` (runtime state, not committed); a running server reads it
again when it changes.
"""

from __future__ import annotations

import contextlib
from datetime import datetime
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field

from hcgraph.schemas import ALL_HOSPITALS, SHARED_TENANT, Record, TenantId, utcnow


class TenantRecord(Record):
    hospital_tenant_id: TenantId
    name: str = Field(default="", max_length=200)
    status: Literal["active", "offboarded"] = "active"
    created_at: datetime = Field(default_factory=utcnow)
    offboarded_at: datetime | None = None
    #: ``None`` means the service default. A budget of 0 means extractive answers only.
    budget_usd_per_day: float | None = Field(default=None, ge=0.0)
    daily_request_quota: int | None = Field(default=None, ge=0)
    rate_limit_per_minute: int | None = Field(default=None, ge=0)


class TenantRegistry:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._records: dict[str, TenantRecord] = {}
        self._stamp: tuple[int, int] | None = None
        self.reload()

    def _file_stamp(self) -> tuple[int, int] | None:
        try:
            stat = self.path.stat()
        except FileNotFoundError:
            return None
        return stat.st_mtime_ns, stat.st_size

    def reload(self) -> None:
        stamp = self._file_stamp()
        records: dict[str, TenantRecord] = {}
        if stamp is not None:
            raw = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
            for item in raw.get("tenants", []):
                record = TenantRecord.model_validate(item)
                records[record.hospital_tenant_id] = record
        self._records = records
        self._stamp = stamp

    def refresh(self) -> None:
        if self._file_stamp() != self._stamp:
            # Caught mid-write: the next call reads it.
            with contextlib.suppress(yaml.YAMLError, ValueError, OSError):
                self.reload()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"tenants": [r.model_dump(mode="json") for r in self._records.values()]}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
        tmp.replace(self.path)
        self._stamp = self._file_stamp()

    def get(self, hospital_tenant_id: str) -> TenantRecord | None:
        self.refresh()
        return self._records.get(hospital_tenant_id)

    def list(self) -> list[TenantRecord]:
        self.refresh()
        return list(self._records.values())

    def create(
        self,
        hospital_tenant_id: str,
        *,
        name: str = "",
        budget_usd_per_day: float | None = None,
        daily_request_quota: int | None = None,
        rate_limit_per_minute: int | None = None,
    ) -> TenantRecord:
        if hospital_tenant_id == SHARED_TENANT:
            raise ValueError("'shared' is the shared library, not a hospital tenant")
        if hospital_tenant_id == ALL_HOSPITALS:
            raise ValueError("'all_hospitals' is the admin's view of every hospital, not a tenant")
        self.refresh()  # never overwrite a tenant another process added
        existing = self._records.get(hospital_tenant_id)
        if existing is not None and existing.status == "active":
            raise ValueError(f"tenant {hospital_tenant_id} already exists")
        record = TenantRecord(
            hospital_tenant_id=hospital_tenant_id,
            name=name,
            budget_usd_per_day=budget_usd_per_day,
            daily_request_quota=daily_request_quota,
            rate_limit_per_minute=rate_limit_per_minute,
        )
        self._records[hospital_tenant_id] = record
        self._save()
        return record

    def update(self, hospital_tenant_id: str, **changes: object) -> TenantRecord:
        self.refresh()
        current = self._records.get(hospital_tenant_id) or TenantRecord(hospital_tenant_id=hospital_tenant_id)
        record = TenantRecord.model_validate({**current.model_dump(), **changes})
        self._records[hospital_tenant_id] = record
        self._save()
        return record

    def offboard(self, hospital_tenant_id: str) -> TenantRecord:
        return self.update(hospital_tenant_id, status="offboarded", offboarded_at=utcnow())
