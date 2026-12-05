"""The tenant registry: which hospitals are onboarded, and their budgets, quotas and limits.

A tenant that is not in the registry still works with the service defaults
(``HCGRAPH_TENANT_BUDGET_USD_PER_DAY``, ``HCGRAPH_TENANT_DAILY_REQUEST_QUOTA``,
``HCGRAPH_RATE_LIMIT_PER_TENANT_PER_MINUTE``); ``hcgraph tenant create`` adds an
explicit entry, ``hcgraph tenant purge`` marks it offboarded. The file lives
under ``var/tenants/`` (runtime state, not committed).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field

from hcgraph.schemas import SHARED_TENANT, Record, TenantId, utcnow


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
        self.reload()

    def reload(self) -> None:
        self._records = {}
        if not self.path.exists():
            return
        raw = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
        for item in raw.get("tenants", []):
            record = TenantRecord.model_validate(item)
            self._records[record.hospital_tenant_id] = record

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"tenants": [r.model_dump(mode="json") for r in self._records.values()]}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
        tmp.replace(self.path)

    def get(self, hospital_tenant_id: str) -> TenantRecord | None:
        return self._records.get(hospital_tenant_id)

    def list(self) -> list[TenantRecord]:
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
        current = self._records.get(hospital_tenant_id) or TenantRecord(hospital_tenant_id=hospital_tenant_id)
        record = TenantRecord.model_validate({**current.model_dump(), **changes})
        self._records[hospital_tenant_id] = record
        self._save()
        return record

    def offboard(self, hospital_tenant_id: str) -> TenantRecord:
        return self.update(hospital_tenant_id, status="offboarded", offboarded_at=utcnow())
