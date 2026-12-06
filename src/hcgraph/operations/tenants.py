"""Tenant onboarding, export and offboarding (``hcgraph tenant create | export | purge``).

- **create** registers the hospital (budget, daily quota, rate limit) and issues
  its first API keys. Its documents are ingested with ``hcgraph ingest``
  afterwards (that step calls the model and states its cost first).
- **export** writes everything held about one tenant to
  ``var/exports/<tenant>-<time>.tar.gz`` with a checksummed manifest: its graph
  partition (store and serving snapshot), traces, feedback, metering, key
  metadata (never hashes), its registry entry and the audit entries about it.
- **purge** removes the tenant's data: keys revoked, graph partitions deleted,
  its traces and feedback rows removed, metering forgotten, registry entry
  marked offboarded. It needs ``--confirm <tenant id>``, refuses the shared
  library, and takes an export first unless told not to. The audit log is not
  rewritten (it is an append-only hash chain holding IDs only); the purge itself
  is recorded in it.

A running server reads the tenant registry and the key file again when they
change, so onboarding and offboarding take effect without a restart.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import tarfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hcgraph.audit import AuditLog
from hcgraph.config import Settings
from hcgraph.schemas import ALL_HOSPITALS, SHARED_TENANT
from hcgraph.security import ApiKeyStore, Role
from hcgraph.security.metering import TenantMeter
from hcgraph.security.tenants import TenantRegistry


def _audit(settings: Settings) -> AuditLog:
    return AuditLog(settings.var_dir / "audit" / "audit.jsonl")


def _meter(settings: Settings) -> TenantMeter:
    return TenantMeter(
        settings.var_dir / "metering" / "usage.json", keep_days=settings.retention_metering_days
    )


def _partition_dirs(settings: Settings, tenant: str) -> list[tuple[str, Path]]:
    """``(archive prefix, directory)`` of the tenant's graph partitions."""
    out = [
        ("graph_store", settings.data_dir / "processed" / "graph" / tenant),
        ("snapshot", settings.snapshot_dir / tenant),
    ]
    blob = settings.data_dir / "processed" / "blob"
    if blob.is_dir():
        out += [(f"blob/{c.name}", c / tenant) for c in blob.iterdir() if c.is_dir()]
    return [(name, path) for name, path in out if path.is_dir()]


def _rows(path: Path, tenant: str) -> tuple[list[str], list[str]]:
    """``(the tenant's rows, the other rows)`` of a JSONL file."""
    mine: list[str] = []
    others: list[str] = []
    if not path.exists():
        return mine, others
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            owner = json.loads(line).get("hospital_tenant_id")
        except ValueError:
            owner = None
        (mine if owner == tenant else others).append(line)
    return mine, others


def _trace_files(settings: Settings) -> list[Path]:
    telemetry = settings.var_dir / "telemetry"
    files = sorted(telemetry.glob("traces-*.jsonl")) if telemetry.is_dir() else []
    spool = telemetry / "spool"
    if spool.is_dir():
        files += sorted(spool.glob("spool-*.jsonl"))
    return files


def _check_tenant(tenant: str) -> None:
    if tenant == SHARED_TENANT:
        raise ValueError("'shared' is the shared library, not a hospital tenant")
    if tenant == ALL_HOSPITALS:
        raise ValueError("'all_hospitals' is the admin's view of every hospital, not a tenant")


def create_tenant(
    settings: Settings,
    tenant: str,
    *,
    name: str = "",
    budget_usd_per_day: float | None = None,
    daily_request_quota: int | None = None,
    rate_limit_per_minute: int | None = None,
    roles: tuple[str, ...] = ("viewer", "operator"),
) -> dict[str, Any]:
    """Register a tenant and issue its first keys. The plaintext keys are returned once."""
    _check_tenant(tenant)
    registry = TenantRegistry(settings.tenants_path)
    record = registry.create(
        tenant,
        name=name,
        budget_usd_per_day=budget_usd_per_day,
        daily_request_quota=daily_request_quota,
        rate_limit_per_minute=rate_limit_per_minute,
    )
    store = ApiKeyStore(settings.api_keys_file)
    keys: dict[str, dict[str, str]] = {}
    for role in roles:
        key, key_record = store.create(hospital_tenant_id=tenant, role=Role(role), label=f"tenant:{role}")
        keys[role] = {"key_id": key_record.key_id, "key": key}
    _audit(settings).append(
        actor="cli",
        action="tenant.created",
        target=tenant,
        hospital_tenant_id=tenant,
        detail={
            "roles": ",".join(roles),
            "budget_usd_per_day": "default" if budget_usd_per_day is None else budget_usd_per_day,
        },
    )
    return {"tenant": record.model_dump(mode="json"), "keys": keys}


def export_tenant(settings: Settings, tenant: str, *, out_dir: Path | None = None) -> dict[str, Any]:
    """Everything held about one tenant, in one checksummed archive."""
    _check_tenant(tenant)
    target_dir = out_dir or settings.var_dir / "exports"
    target_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    archive_path = target_dir / f"{tenant}-{stamp}.tar.gz"
    entries: list[dict[str, Any]] = []

    def add(tar: tarfile.TarFile, name: str, data: bytes) -> None:
        info = tarfile.TarInfo(name)
        info.size = len(data)
        info.mtime = int(time.time())
        info.mode = 0o600
        tar.addfile(info, io.BytesIO(data))
        entries.append({"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})

    store = ApiKeyStore(settings.api_keys_file)
    registry = TenantRegistry(settings.tenants_path)
    with tarfile.open(archive_path, "w:gz") as tar:
        for prefix, directory in _partition_dirs(settings, tenant):
            for path in sorted(p for p in directory.rglob("*") if p.is_file()):
                add(tar, f"graph/{prefix}/{path.relative_to(directory).as_posix()}", path.read_bytes())
        traces: list[str] = []
        for path in _trace_files(settings):
            traces += _rows(path, tenant)[0]
        add(tar, "telemetry/traces.jsonl", "".join(f"{t}\n" for t in traces).encode())
        feedback = _rows(settings.var_dir / "feedback" / "feedback.jsonl", tenant)[0]
        add(tar, "feedback.jsonl", "".join(f"{f}\n" for f in feedback).encode())
        usage = _meter(settings).usage(10_000, tenant)
        add(tar, "metering.json", json.dumps(usage, indent=1).encode())
        keys = [
            r.model_dump(mode="json", exclude={"key_hash"})
            for r in store.list()
            if r.hospital_tenant_id == tenant
        ]
        add(tar, "keys.json", json.dumps(keys, indent=1).encode())
        record = registry.get(tenant)
        add(
            tar,
            "tenant.json",
            json.dumps(record.model_dump(mode="json") if record else {}, indent=1).encode(),
        )
        audit = [
            e.model_dump(mode="json") for e in _audit(settings).entries() if e.hospital_tenant_id == tenant
        ]
        add(tar, "audit.jsonl", "".join(json.dumps(a) + "\n" for a in audit).encode())
        counts = {"traces": len(traces), "feedback": len(feedback), "keys": len(keys), "audit": len(audit)}
        manifest: dict[str, Any] = {
            "tenant": tenant,
            "exported_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "files": entries,
            "counts": counts,
        }
        add(tar, "manifest.json", json.dumps(manifest, indent=1).encode())
    _audit(settings).append(
        actor="cli",
        action="tenant.exported",
        target=tenant,
        hospital_tenant_id=tenant,
        detail={"archive": archive_path.name, **counts},
    )
    return {"archive": str(archive_path), **manifest}


def purge_tenant(
    settings: Settings, tenant: str, *, confirm: str, export_first: bool = True
) -> dict[str, Any]:
    """Offboard a tenant and delete its data. ``confirm`` must repeat the tenant ID."""
    _check_tenant(tenant)
    if confirm != tenant:
        raise ValueError(f"purging needs --confirm {tenant}")
    report: dict[str, Any] = {"tenant": tenant}
    if export_first:
        report["export"] = export_tenant(settings, tenant)["archive"]
    store = ApiKeyStore(settings.api_keys_file)
    revoked = [r.key_id for r in store.list() if r.hospital_tenant_id == tenant and r.active]
    for key_id in revoked:
        store.revoke(key_id)
    report["keys_revoked"] = len(revoked)
    removed = []
    for prefix, directory in _partition_dirs(settings, tenant):
        shutil.rmtree(directory, ignore_errors=True)
        removed.append(prefix)
    report["partitions_deleted"] = removed
    trace_rows = 0
    for path in _trace_files(settings):
        mine, others = _rows(path, tenant)
        if mine:
            trace_rows += len(mine)
            tmp = path.with_suffix(".tmp")
            tmp.write_text("".join(f"{o}\n" for o in others), encoding="utf-8")
            tmp.replace(path)
    report["trace_rows_deleted"] = trace_rows
    feedback_path = settings.var_dir / "feedback" / "feedback.jsonl"
    mine, others = _rows(feedback_path, tenant)
    if mine:
        tmp = feedback_path.with_suffix(".tmp")
        tmp.write_text("".join(f"{o}\n" for o in others), encoding="utf-8")
        tmp.replace(feedback_path)
    report["feedback_rows_deleted"] = len(mine)
    meter = _meter(settings)
    meter.forget(tenant)
    meter.flush()
    TenantRegistry(settings.tenants_path).offboard(tenant)
    report["registry"] = "offboarded"
    _audit(settings).append(
        actor="cli",
        action="tenant.purged",
        target=tenant,
        hospital_tenant_id=tenant,
        detail={  # audit details are scalars
            "keys_revoked": report["keys_revoked"],
            "partitions_deleted": ",".join(removed),
            "trace_rows_deleted": trace_rows,
            "feedback_rows_deleted": report["feedback_rows_deleted"],
            "exported": bool(report.get("export")),
        },
    )
    return report
