"""Retention: how long each class of runtime data under ``var/`` is kept.

| Data class | Where | Setting (days) | Default |
|---|---|---|---|
| traces | ``var/telemetry/traces-YYYYMMDD.jsonl`` | ``HCGRAPH_RETENTION_TRACES_DAYS`` | 30 |
| incidents | ``var/telemetry/incidents/*.json`` (resolved or reviewed only) | ``..._INCIDENTS_DAYS`` | 365 |
| spend | ``var/spend_ledger.jsonl`` (rows) | ``..._SPEND_DAYS`` | 90 |
| ingest runs | ``var/ingest/ing-*/`` workspaces | ``..._INGEST_RUNS_DAYS`` | 14 |
| exports | ``var/exports/*`` tenant exports | ``..._EXPORTS_DAYS`` | 30 |
| telemetry spool | ``var/telemetry/spool/*.jsonl`` | ``..._SPOOL_DAYS`` | 7 |
| red-team candidates | ``var/redteam/candidates.jsonl`` (rows) | ``..._REDTEAM_CANDIDATES_DAYS`` | 90 |
| metering | ``var/metering/usage.json`` (days) | ``..._METERING_DAYS`` | 400 |

Not deleted by retention: the audit log (an append-only hash chain; its
retention is a compliance decision, see the runbook), backups (kept by count,
``HCGRAPH_BACKUP_KEEP``) and open incidents. ``apply_retention`` runs daily in
the server and from ``hcgraph retention apply``; ``--dry-run`` reports without
deleting.
"""

from __future__ import annotations

import json
import shutil
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from hcgraph.config import Settings

DAY_S = 86400.0


def _date_from_trace_file(path: Path) -> float | None:
    try:
        return datetime.strptime(path.stem.split("-")[-1], "%Y%m%d").replace(tzinfo=UTC).timestamp()
    except ValueError:
        return None


def _mtime(path: Path) -> float:
    return path.stat().st_mtime


def _size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def _remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    else:
        path.unlink(missing_ok=True)


def _prune_files(
    paths: list[Path], cutoff: float, age_of: Callable[[Path], float | None], dry_run: bool
) -> dict[str, int]:
    deleted = kept = size = 0
    for path in paths:
        stamp = age_of(path)
        if stamp is not None and stamp < cutoff:
            size += _size(path)
            deleted += 1
            if not dry_run:
                _remove(path)
        else:
            kept += 1
    return {"deleted_files": deleted, "kept_files": kept, "bytes": size}


def _prune_rows(
    path: Path, cutoff: float, stamp_of: Callable[[dict[str, Any]], float | None], dry_run: bool
) -> dict[str, int]:
    if not path.exists():
        return {"deleted_records": 0, "kept_records": 0}
    keep: list[str] = []
    deleted = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            stamp = stamp_of(json.loads(line))
        except (ValueError, TypeError, KeyError):
            stamp = None
        if stamp is not None and stamp < cutoff:
            deleted += 1
        else:
            keep.append(line)
    if deleted and not dry_run:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text("".join(f"{line}\n" for line in keep), encoding="utf-8")
        tmp.replace(path)
    return {"deleted_records": deleted, "kept_records": len(keep)}


def _iso_stamp(value: Any) -> float | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.timestamp()


def _closed_incident_stamp(path: Path) -> float | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None
    if data.get("status") not in {"resolved", "reviewed"}:
        return None  # an open incident is never deleted
    return _iso_stamp(data.get("resolved_at") or data.get("opened_at")) or _mtime(path)


def policy(settings: Settings) -> dict[str, int]:
    return {
        "traces": settings.retention_traces_days,
        "incidents": settings.retention_incidents_days,
        "spend": settings.retention_spend_days,
        "ingest_runs": settings.retention_ingest_runs_days,
        "exports": settings.retention_exports_days,
        "spool": settings.retention_spool_days,
        "redteam_candidates": settings.retention_redteam_candidates_days,
        "metering": settings.retention_metering_days,
    }


def apply_retention(settings: Settings, *, now: float | None = None, dry_run: bool = False) -> dict[str, Any]:
    """Delete what is past its retention. Returns what was (or, in a dry run, would be) deleted."""
    clock = now or time.time()
    days = policy(settings)

    def cutoff(name: str) -> float:
        return clock - days[name] * DAY_S

    var = settings.var_dir
    telemetry = var / "telemetry"
    report: dict[str, Any] = {
        "dry_run": dry_run,
        "at": datetime.fromtimestamp(clock, UTC).isoformat(),
        "policy_days": days,
    }
    report["traces"] = _prune_files(
        sorted(telemetry.glob("traces-*.jsonl")) if telemetry.is_dir() else [],
        cutoff("traces"),
        _date_from_trace_file,
        dry_run,
    )
    incidents = telemetry / "incidents"
    report["incidents"] = _prune_files(
        sorted(incidents.glob("*.json")) if incidents.is_dir() else [],
        cutoff("incidents"),
        _closed_incident_stamp,
        dry_run,
    )
    report["spend"] = _prune_rows(
        var / "spend_ledger.jsonl", cutoff("spend"), lambda r: float(r["ts"]), dry_run
    )
    ingest = var / "ingest"
    report["ingest_runs"] = _prune_files(
        sorted(p for p in ingest.glob("ing-*") if p.is_dir()) if ingest.is_dir() else [],
        cutoff("ingest_runs"),
        _mtime,
        dry_run,
    )
    exports = var / "exports"
    report["exports"] = _prune_files(
        sorted(exports.iterdir()) if exports.is_dir() else [], cutoff("exports"), _mtime, dry_run
    )
    spool = telemetry / "spool"
    report["spool"] = _prune_files(
        sorted(spool.glob("spool-*.jsonl")) if spool.is_dir() else [], cutoff("spool"), _mtime, dry_run
    )
    report["redteam_candidates"] = _prune_rows(
        var / "redteam" / "candidates.jsonl",
        cutoff("redteam_candidates"),
        lambda r: _iso_stamp(r.get("at")),
        dry_run,
    )
    report["metering"] = _prune_metering(var / "metering" / "usage.json", clock, days["metering"], dry_run)
    return report


def _prune_metering(path: Path, now: float, keep_days: int, dry_run: bool) -> dict[str, int]:
    if not path.exists():
        return {"deleted_days": 0, "kept_days": 0}
    data = json.loads(path.read_text(encoding="utf-8"))
    by_day: dict[str, Any] = data.get("days", {})
    oldest = (datetime.fromtimestamp(now, UTC) - timedelta(days=keep_days)).strftime("%Y-%m-%d")
    stale = [day for day in by_day if day < oldest]
    if stale and not dry_run:
        for day in stale:
            by_day.pop(day)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(path)
    kept = len(by_day) if not dry_run else len(by_day) - len(stale)
    return {"deleted_days": len(stale), "kept_days": kept}
