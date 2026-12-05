"""Backup, restore and the restore drill, with RPO and RTO measured.

A backup is one directory under ``var/backups/<backup_id>/`` (``HCGRAPH_BACKUP_DIR``
moves it) holding ``state.tar.gz`` and ``manifest.json``. The manifest lists
every file with its size and SHA-256, the archive's own SHA-256, and the
versions it was taken with. Nothing secret is in it: ``.env`` is never read,
and API keys are stored as hashes only.

What is backed up (the state of a local deployment):

- ``graph_store``: ``data/processed/``, the stored graph and blobs (local backend).
- ``snapshot``: ``data/snapshot/``, the serving graph partitions.
- ``extraction_cache``: ``data/cache/extraction.jsonl``, recorded model answers (paid for once).
- ``config``: hyperparameters, flags and API key hashes.
- ``var``: ``var/`` except ``backups/`` and ``cache/``: the audit log, traces, incidents,
  SLO state, metering, tenants and feedback.

``restore`` checks every checksum before it writes anything, then replaces the
backed-up files (the files it replaces are moved aside to
``var/backups/pre-restore-<time>/`` first). ``drill`` proves the whole path on
a scratch copy: back up, write more, lose everything, restore, verify, and
measure what was lost (RPO) and how long recovery took (RTO).
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import tarfile
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hcgraph import __version__
from hcgraph.config import Settings

MANIFEST = "manifest.json"
ARCHIVE = "state.tar.gz"
#: Directories under ``var/`` that are not state: backups themselves and regenerable caches.
VAR_EXCLUDED = ("backups", "cache")


@dataclass(frozen=True)
class Source:
    name: str  # archive prefix
    data_class: str
    path: Path


def sources(settings: Settings) -> list[Source]:
    out = [
        Source("data/processed", "graph_store", settings.data_dir / "processed"),
        Source("data/snapshot", "snapshot", settings.snapshot_dir),
        Source("data/cache/extraction.jsonl", "extraction_cache", settings.extraction_cache_file),
        Source("config/hyperparameters.yaml", "config", settings.hyperparameters_file),
        Source("config/flags.yaml", "config", settings.flags_file),
        Source("config/api_keys.yaml", "config", settings.api_keys_file),
        Source("var", "var", settings.var_dir),
    ]
    if settings.tenants_file is not None:
        out.append(Source("config/tenants.yaml", "config", settings.tenants_file))
    return out


def _excluded(settings: Settings, source: Source, path: Path) -> bool:
    if source.name != "var":
        return False
    relative = path.relative_to(source.path)
    if relative.parts and relative.parts[0] in VAR_EXCLUDED:
        return True
    backups = settings.backups_path.resolve()
    return path.resolve().is_relative_to(backups)


def _files(settings: Settings) -> list[tuple[Source, Path, str]]:
    """``(source, file, archive name)`` for every file to back up."""
    out: list[tuple[Source, Path, str]] = []
    for source in sources(settings):
        if source.path.is_file():
            out.append((source, source.path, source.name))
        elif source.path.is_dir():
            for path in sorted(p for p in source.path.rglob("*") if p.is_file()):
                if path.name == ".gitkeep" or _excluded(settings, source, path):
                    continue
                out.append((source, path, f"{source.name}/{path.relative_to(source.path).as_posix()}"))
    return out


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _bytes_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def create_backup(settings: Settings, *, label: str = "", now: datetime | None = None) -> dict[str, Any]:
    """Write a backup and return its manifest. Old backups beyond ``backup_keep`` are pruned."""
    from hcgraph.versioning import git_sha

    started = time.perf_counter()
    taken_at = now or datetime.now(UTC)
    backup_id = f"bk-{taken_at:%Y%m%dT%H%M%S}-{_bytes_sha256(str(time.time_ns()).encode())[:6]}"
    target = settings.backups_path / backup_id
    target.mkdir(parents=True, exist_ok=False)
    entries: list[dict[str, Any]] = []
    with tarfile.open(target / ARCHIVE, "w:gz", compresslevel=6) as archive:
        for source, path, name in _files(settings):
            data = path.read_bytes()  # one read: the checksum is of exactly what is archived
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = int(path.stat().st_mtime)
            info.mode = 0o600
            archive.addfile(info, io.BytesIO(data))
            entries.append(
                {"name": name, "class": source.data_class, "bytes": len(data), "sha256": _bytes_sha256(data)}
            )
    manifest = {
        "backup_id": backup_id,
        "label": label[:120],
        "taken_at": taken_at.isoformat(timespec="seconds"),
        "taken_at_epoch": taken_at.timestamp(),
        "app_version": __version__,
        "git_sha": git_sha(),
        "storage_backend": settings.storage_backend,
        "archive": ARCHIVE,
        "archive_sha256": _sha256(target / ARCHIVE),
        "archive_bytes": (target / ARCHIVE).stat().st_size,
        "files": entries,
        "totals": {
            "files": len(entries),
            "bytes": sum(e["bytes"] for e in entries),
            "by_class": _by_class(entries),
        },
        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
    }
    (target / MANIFEST).write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    prune(settings)
    return manifest


def _by_class(entries: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for entry in entries:
        cell = out.setdefault(entry["class"], {"files": 0, "bytes": 0})
        cell["files"] += 1
        cell["bytes"] += entry["bytes"]
    return out


def list_backups(settings: Settings) -> list[dict[str, Any]]:
    """Manifests of every backup, newest first."""
    root = settings.backups_path
    if not root.is_dir():
        return []
    found = []
    for directory in root.iterdir():
        manifest = directory / MANIFEST
        if directory.is_dir() and manifest.exists():
            try:
                found.append(json.loads(manifest.read_text(encoding="utf-8")))
            except ValueError:
                continue
    return sorted(found, key=lambda m: m.get("taken_at_epoch", 0.0), reverse=True)


def latest_backup_age_s(settings: Settings, now: float | None = None) -> float | None:
    backups = list_backups(settings)
    if not backups:
        return None
    return round((now or time.time()) - float(backups[0]["taken_at_epoch"]), 1)


def prune(settings: Settings) -> list[str]:
    """Delete the oldest backups beyond ``backup_keep``. Returns the IDs removed."""
    removed = []
    for manifest in list_backups(settings)[max(1, settings.backup_keep) :]:
        shutil.rmtree(settings.backups_path / manifest["backup_id"], ignore_errors=True)
        removed.append(manifest["backup_id"])
    return removed


def _resolve(settings: Settings, backup_id: str | None) -> tuple[Path, dict[str, Any]]:
    backups = list_backups(settings)
    if not backups:
        raise FileNotFoundError(f"no backups under {settings.backups_path}")
    chosen = backups[0] if backup_id in {None, "", "latest"} else None
    if chosen is None:
        chosen = next((m for m in backups if m["backup_id"] == backup_id), None)
    if chosen is None:
        raise FileNotFoundError(f"backup {backup_id} not found")
    return settings.backups_path / chosen["backup_id"], chosen


def verify_backup(settings: Settings, backup_id: str | None = None) -> dict[str, Any]:
    """Check the archive checksum and every file's checksum against the manifest."""
    directory, manifest = _resolve(settings, backup_id)
    problems: list[str] = []
    archive = directory / manifest["archive"]
    if not archive.exists():
        return {"backup_id": manifest["backup_id"], "ok": False, "problems": ["archive missing"]}
    if _sha256(archive) != manifest["archive_sha256"]:
        problems.append("archive checksum differs from the manifest")
    expected = {e["name"]: e for e in manifest["files"]}
    seen = 0
    try:
        with tarfile.open(archive, "r:gz") as tar:
            for member in tar:
                if not member.isfile():
                    continue
                entry = expected.get(member.name)
                extracted = tar.extractfile(member)
                if entry is None or extracted is None:
                    problems.append(f"unexpected member {member.name}")
                    continue
                if _bytes_sha256(extracted.read()) != entry["sha256"]:
                    problems.append(f"checksum differs: {member.name}")
                seen += 1
    except (tarfile.TarError, OSError, EOFError) as exc:
        problems.append(f"archive unreadable: {type(exc).__name__}")
    if seen != len(expected):
        problems.append(f"{len(expected) - seen} file(s) listed in the manifest are missing")
    return {
        "backup_id": manifest["backup_id"],
        "taken_at": manifest["taken_at"],
        "files": len(expected),
        "ok": not problems,
        "problems": problems[:20],
    }


def _safe_target(root: Path, name: str) -> Path:
    target = (root / name).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError(f"refusing to restore outside the target: {name}")
    return target


def restore_backup(
    settings: Settings, backup_id: str | None = None, *, target_root: Path | None = None
) -> dict[str, Any]:
    """Restore a verified backup.

    With ``target_root`` the files are written under it (``<root>/var/...``,
    ``<root>/data/...``): the drill and a side-by-side inspection use this. Without
    it, every backed-up source path is replaced in place; the files replaced are
    moved to ``var/backups/pre-restore-<time>/`` first. Stop the server before an
    in-place restore.
    """
    started = time.perf_counter()
    check = verify_backup(settings, backup_id)
    if not check["ok"]:
        raise ValueError(f"backup {check['backup_id']} failed verification: {check['problems']}")
    directory, manifest = _resolve(settings, check["backup_id"])
    by_prefix = {s.name: s for s in sources(settings)}
    aside = settings.backups_path / f"pre-restore-{datetime.now(UTC):%Y%m%dT%H%M%S}"
    restored = 0
    with tarfile.open(directory / manifest["archive"], "r:gz") as tar:
        if target_root is None:
            for source in by_prefix.values():
                if source.path.exists() and source.name != "var":
                    _move_aside(source.path, aside / source.name)
            var = by_prefix["var"].path
            if var.is_dir():
                for child in var.iterdir():
                    if child.name not in VAR_EXCLUDED and not child.resolve().is_relative_to(
                        settings.backups_path.resolve()
                    ):
                        _move_aside(child, aside / "var" / child.name)
        for member in tar:
            if not member.isfile():
                continue
            extracted = tar.extractfile(member)
            if extracted is None:
                continue
            if target_root is not None:
                path = _safe_target(target_root, member.name)
            else:
                path = _in_place(by_prefix, member.name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(extracted.read())
            restored += 1
    return {
        "backup_id": manifest["backup_id"],
        "taken_at": manifest["taken_at"],
        "restored_files": restored,
        "target": str(target_root) if target_root else "in place",
        "moved_aside": str(aside) if target_root is None and aside.exists() else None,
        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
    }


def _move_aside(path: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(path), str(destination))


def _in_place(by_prefix: dict[str, Source], name: str) -> Path:
    for prefix, source in sorted(by_prefix.items(), key=lambda kv: -len(kv[0])):
        if name == prefix:
            return source.path
        if name.startswith(prefix + "/"):
            return _safe_target(source.path, name[len(prefix) + 1 :])
    raise ValueError(f"no source for archive member {name}")


# --- the drill -------------------------------------------------------------------------------


def drill(settings: Settings, *, report_path: Path | None = None) -> dict[str, Any]:
    """Back up, write more, lose the primary, restore, verify, and measure RPO and RTO.

    Runs entirely on a scratch copy of the current state (the real ``var/`` and
    ``data/`` are only read), so it is safe on a running deployment.
    """
    from hcgraph.audit import AuditLog
    from hcgraph.storage.snapshot import PartitionRecords

    with tempfile.TemporaryDirectory(prefix="hcgraph-drill-") as scratch_dir:
        scratch = Path(scratch_dir)
        primary = _scratch_settings(settings, scratch / "primary", scratch / "backups")
        _copy_state(settings, primary)
        audit_path = primary.var_dir / "audit" / "audit.jsonl"
        audit = AuditLog(audit_path)
        audit.append(actor="backup-drill", action="drill.before_backup", target="drill")

        # 1. Back up the primary.
        manifest = create_backup(primary, label="restore drill")
        backup_done = time.time()

        # 2. Traffic continues after the backup: these writes are what a restore loses.
        audit.append(actor="backup-drill", action="drill.after_backup", target="drill")
        late = primary.var_dir / "telemetry" / "drill-after-backup.jsonl"
        late.parent.mkdir(parents=True, exist_ok=True)
        late.write_text(json.dumps({"written_at": time.time()}) + "\n", encoding="utf-8")

        # 3. Disaster: the primary's state is gone.
        disaster_at = time.time()
        for source in sources(primary):
            if source.path.is_dir():
                shutil.rmtree(source.path, ignore_errors=True)
            elif source.path.exists():
                source.path.unlink()

        # 4. Recover: verify, restore in place, check the restored state is usable.
        recovery_started = time.perf_counter()
        verification = verify_backup(primary, manifest["backup_id"])
        restored = restore_backup(primary, manifest["backup_id"])
        chain = AuditLog(audit_path).verify()
        tenants = (
            [p.name for p in primary.snapshot_dir.iterdir() if p.is_dir()]
            if primary.snapshot_dir.is_dir()
            else []
        )
        loadable = {t: PartitionRecords.read_dir(primary.snapshot_dir, t) is not None for t in tenants}
        files_match = _compare(manifest, primary)
        rto_s = time.perf_counter() - recovery_started

        actions = [e.action for e in AuditLog(audit_path).entries()]
        lost_records = int("drill.after_backup" not in actions) + int(not late.exists())
        rpo_s = disaster_at - float(manifest["taken_at_epoch"])
        report = {
            "drill_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "backup_id": manifest["backup_id"],
            "backup": {
                "files": manifest["totals"]["files"],
                "bytes": manifest["totals"]["bytes"],
                "archive_bytes": manifest["archive_bytes"],
                "by_class": manifest["totals"]["by_class"],
                "duration_ms": manifest["duration_ms"],
            },
            "verification": verification,
            "restore": restored,
            "checks": {
                "checksums_verified": verification["ok"],
                "files_match_manifest": files_match,
                "audit_chain_intact": chain.ok,
                "audit_entries": chain.entries,
                "graph_partitions_loadable": loadable,
                "write_before_backup_kept": "drill.before_backup" in actions,
            },
            "rpo": {
                "measured_s": round(rpo_s, 3),
                "records_lost": lost_records,
                "backup_to_disaster_s": round(disaster_at - backup_done, 3),
                "target_s": settings.rpo_target_s,
                "note": "the data lost is what was written after the last backup; the worst case is "
                "the backup interval, so schedule `hcgraph backup create` at least every "
                f"{settings.rpo_target_s:.0f} s to meet the target",
            },
            "rto": {"measured_s": round(rto_s, 3), "target_s": settings.rto_target_s},
        }
        checks = report["checks"]
        report["passed"] = bool(
            checks["checksums_verified"]
            and checks["files_match_manifest"]
            and checks["audit_chain_intact"]
            and checks["write_before_backup_kept"]
            and all(loadable.values())
            and rto_s <= settings.rto_target_s
        )
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def _scratch_settings(settings: Settings, root: Path, backups: Path) -> Settings:
    return settings.model_copy(
        update={
            "data_dir": root / "data",
            "snapshot_dir": root / "data" / "snapshot",
            "extraction_cache_file": root / "data" / "cache" / "extraction.jsonl",
            "hyperparameters_file": root / "config" / "hyperparameters.yaml",
            "flags_file": root / "config" / "flags.yaml",
            "api_keys_file": root / "config" / "api_keys.yaml",
            "tenants_file": None,
            "var_dir": root / "var",
            "backup_dir": backups,
        }
    )


def _copy_state(settings: Settings, scratch: Settings) -> None:
    for source, target in zip(sources(settings), sources(scratch), strict=False):
        if source.path.is_file():
            target.path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source.path, target.path)
        elif source.path.is_dir():
            shutil.copytree(
                source.path,
                target.path,
                ignore=shutil.ignore_patterns(*VAR_EXCLUDED) if source.name == "var" else None,
                dirs_exist_ok=True,
            )
    if settings.tenants_file is not None and settings.tenants_file.exists():
        scratch.tenants_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(settings.tenants_file, scratch.tenants_path)


def _compare(manifest: dict[str, Any], settings: Settings) -> bool:
    by_prefix = {s.name: s for s in sources(settings)}
    for entry in manifest["files"]:
        path = _in_place(by_prefix, entry["name"])
        if not path.exists() or _sha256(path) != entry["sha256"]:
            return False
    return True
