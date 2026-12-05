"""M11 operations: limits and attack throttling, metering, registries, incident lifecycle,
remediation approval, backup and restore, retention, tenant create/export/purge."""

from __future__ import annotations

import json
import os
import shutil
import tarfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from hcgraph.agents.lifecycle import IncidentLifecycle, TransitionError, verify_recovery
from hcgraph.agents.remediation import ApprovalError, RemediationBook, proposals_for
from hcgraph.agents.sre import Thresholds
from hcgraph.audit import AuditLog
from hcgraph.config import REPO_ROOT, Settings
from hcgraph.operations import backup, retention, tenants
from hcgraph.schemas import Alert, AlertType, BreakerState, HealthSample, Incident, IncidentStatus
from hcgraph.security import ApiKeyStore, Role
from hcgraph.security.limits import AttackTracker, RequestLimiter
from hcgraph.security.metering import TenantMeter, utc_day
from hcgraph.security.tenants import TenantRegistry
from hcgraph.storage.snapshot import PartitionRecords


class Clock:
    def __init__(self, start: float = 1_000_000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def state(isolated_settings: Settings, tmp_path: Path) -> Settings:
    """Settings whose every backed-up source lives under ``tmp_path`` (never the repository's files)."""
    root = tmp_path / "state"
    snapshot = root / "data" / "snapshot"
    snapshot.mkdir(parents=True)
    shutil.copytree(REPO_ROOT / "data" / "snapshot" / "hosp_alpha", snapshot / "hosp_alpha")
    config = root / "config"
    config.mkdir()
    shutil.copy2(REPO_ROOT / "config" / "hyperparameters.yaml", config / "hyperparameters.yaml")
    (config / "flags.yaml").write_text("{}\n", encoding="utf-8")
    cache = root / "data" / "cache"
    cache.mkdir(parents=True)
    (cache / "extraction.jsonl").write_text('{"k": "v"}\n', encoding="utf-8")
    settings = isolated_settings.model_copy(
        update={
            "data_dir": root / "data",
            "snapshot_dir": snapshot,
            "extraction_cache_file": cache / "extraction.jsonl",
            "hyperparameters_file": config / "hyperparameters.yaml",
            "flags_file": config / "flags.yaml",
            "api_keys_file": config / "api_keys.yaml",
            "var_dir": root / "var",
            "backup_dir": root / "var" / "backups",
        }
    )
    (settings.var_dir / "telemetry").mkdir(parents=True)
    return settings


# --- limits ---------------------------------------------------------------------------------------


def limiter(settings: Settings, clock: Clock, **overrides: Any) -> RequestLimiter:
    cfg = settings.model_copy(update=overrides)
    meter = TenantMeter(None, clock=clock)
    return RequestLimiter(cfg, TenantRegistry(cfg.tenants_path), meter, clock=clock)


def test_per_key_and_per_tenant_rate_limits_and_the_daily_quota(isolated_settings: Settings) -> None:
    clock = Clock()
    limits = limiter(
        isolated_settings,
        clock,
        rate_limit_per_key_per_minute=3,
        rate_limit_per_tenant_per_minute=5,
        tenant_daily_request_quota=0,
    )
    assert all(limits.check("k1", "hosp_alpha", None).allowed for _ in range(3))
    refused = limits.check("k1", "hosp_alpha", None)
    assert not refused.allowed and refused.scope == "key" and refused.retry_after_s >= 1
    assert limits.check("own", "hosp_alpha", 1).allowed
    assert limits.check("own", "hosp_alpha", 1).scope == "key", "a key's own limit overrides the default"
    assert limits.check("k2", "hosp_alpha", None).allowed
    tenant_refusal = limits.check("k3", "hosp_alpha", None)
    assert not tenant_refusal.allowed and tenant_refusal.scope == "tenant"
    assert limits.check("k4", "hosp_beta", None).allowed, "tenants do not share a bucket"

    quota = limiter(isolated_settings, clock, tenant_daily_request_quota=2)
    for _ in range(2):
        quota.meter.count_request("hosp_alpha")
    decision = quota.check("k5", "hosp_alpha", None)
    assert not decision.allowed and decision.scope == "quota"
    assert quota.describe()["refused"] == {"quota": 1}


def test_load_test_profile_lifts_rate_limits_but_not_attack_throttling(isolated_settings: Settings) -> None:
    clock = Clock()
    limits = limiter(
        isolated_settings,
        clock,
        load_profile="load_test",
        rate_limit_per_key_per_minute=1,
        attack_flag_threshold=2,
        attack_throttle_per_minute=1,
    )
    assert all(limits.check("vu", "hosp_alpha", None).allowed for _ in range(500))
    assert not limits.attacks.record_block("bad", "prompt_injection")
    assert limits.attacks.record_block("bad", "prompt_injection"), "the second block flags the key"
    assert limits.check("bad", "hosp_alpha", None).allowed, "a throttled key still gets its trickle"
    refused = limits.check("bad", "hosp_alpha", None)
    assert not refused.allowed and refused.scope == "attack"
    with pytest.raises(ValueError, match="refused in prod"):
        Settings(_env_file=None, env="prod", load_profile="load_test")  # type: ignore[call-arg]


def test_attack_tracker_flags_once_per_cooldown_and_can_be_cleared() -> None:
    clock = Clock()
    tracker = AttackTracker(threshold=3, window_s=60, cooldown_s=300, clock=clock)
    assert [tracker.record_block("k", "phi_extraction") for _ in range(3)] == [False, False, True]
    assert tracker.throttled("k") and not tracker.record_block("k", "phi_extraction")
    (flag,) = tracker.flagged()
    assert flag["times_flagged"] == 1 and flag["categories"] == {"phi_extraction": 1} and flag["throttled"]
    clock.advance(301)
    assert not tracker.throttled("k")
    tracker.record_block("k", "x")
    clock.advance(61)
    assert not tracker.record_block("k", "x"), "blocks outside the window do not count"
    tracker.clear("k")
    assert not tracker.throttled("k")


# --- metering and budgets -------------------------------------------------------------------------


def test_meter_tracks_spend_per_tenant_per_day_and_survives_a_restart(tmp_path: Path) -> None:
    clock = Clock(datetime(2026, 12, 5, 12, tzinfo=UTC).timestamp())
    path = tmp_path / "usage.json"
    meter = TenantMeter(path, clock=clock)
    meter.count_request("hosp_alpha")
    meter.record("hosp_alpha", usd=0.25, input_tokens=1000, output_tokens=200, llm_call=True)
    meter.record("hosp_beta", usd=0.0, llm_call=False)
    meter.flush()
    again = TenantMeter(path, clock=clock)
    assert again.spent_today("hosp_alpha") == pytest.approx(0.25) and again.requests_today("hosp_alpha") == 1
    assert set(again.usage(7)[utc_day(clock.now)]) == {"hosp_alpha", "hosp_beta"}
    again.forget("hosp_alpha")
    again.flush()
    assert TenantMeter(path, clock=clock).spent_today("hosp_alpha") == 0.0
    clock.advance(86400)
    assert again.spent_today("hosp_beta") == 0.0, "budgets reset at 00:00 UTC"


def test_tenant_budget_from_the_registry_and_zero_means_extractive_only(isolated_settings: Settings) -> None:
    clock = Clock()
    limits = limiter(isolated_settings, clock, tenant_budget_usd_per_day=1.0)
    limits.tenants.create("hosp_gamma", budget_usd_per_day=0.0)
    assert limits.budget("hosp_gamma") == (0.0, 0.0, True)
    limits.meter.record("hosp_alpha", usd=0.5, llm_call=True)
    assert limits.budget("hosp_alpha") == (0.5, 1.0, False)
    limits.meter.record("hosp_alpha", usd=0.6, llm_call=True)
    assert limits.budget("hosp_alpha")[2] is True


# --- registries reload when another process writes them -------------------------------------------


def test_tenant_registry_and_key_store_pick_up_changes_made_by_the_cli(tmp_path: Path) -> None:
    server_registry = TenantRegistry(tmp_path / "registry.yaml")
    cli_registry = TenantRegistry(tmp_path / "registry.yaml")
    cli_registry.create("hosp_gamma", name="Gamma", rate_limit_per_minute=30)
    assert server_registry.get("hosp_gamma") is not None
    with pytest.raises(ValueError, match="already exists"):
        cli_registry.create("hosp_gamma")
    with pytest.raises(ValueError, match="shared"):
        cli_registry.create("shared")
    cli_registry.offboard("hosp_gamma")
    record = server_registry.get("hosp_gamma")
    assert record is not None and record.status == "offboarded"

    server_keys = ApiKeyStore(tmp_path / "keys.yaml")
    cli_keys = ApiKeyStore(tmp_path / "keys.yaml")
    plaintext, created = cli_keys.create(hospital_tenant_id="hosp_alpha", role=Role.VIEWER, priority="batch")
    principal = server_keys.authenticate(plaintext)
    assert principal is not None and principal.key_id == created.key_id
    fetched = server_keys.get(created.key_id)
    assert fetched is not None and fetched.priority == "batch"
    new_plaintext, rotated = cli_keys.rotate(created.key_id)
    assert rotated.priority == "batch", "rotation keeps the key's class"
    assert server_keys.authenticate(plaintext) is None and server_keys.authenticate(new_plaintext)
    assert oct((tmp_path / "keys.yaml").stat().st_mode & 0o777) == "0o600"
    # A write by the server keeps what the CLI added meanwhile.
    _, cli_added = cli_keys.create(hospital_tenant_id="hosp_beta", role=Role.OPERATOR)
    server_keys.create(hospital_tenant_id="hosp_alpha", role=Role.AUDITOR)
    assert ApiKeyStore(tmp_path / "keys.yaml").get(cli_added.key_id) is not None


# --- incident lifecycle ---------------------------------------------------------------------------


def incident(alert_type: AlertType = AlertType.LLM_RATE_LIMIT) -> Incident:
    sample = HealthSample(window_s=300, requests=20, llm_429s=6)
    alert = Alert(alert_id="al-1", type=alert_type, message="429s", sample=sample)
    return Incident(incident_id="inc-1", alert=alert)


def test_lifecycle_needs_verified_recovery_to_resolve_and_an_operator_to_review(tmp_path: Path) -> None:
    path = tmp_path / "lifecycle.jsonl"
    book = IncidentLifecycle(path)
    item = incident()
    book.opened(item)
    with pytest.raises(TransitionError, match="cannot go from open to resolved"):
        book.transition(item, IncidentStatus.RESOLVED, actor="op")
    book.transition(item, IncidentStatus.MITIGATED, actor="sre-agent", note="quiet for 3 checks")
    assert item.mitigated_at is not None

    dirty = HealthSample(window_s=300, requests=20, llm_429s=2)
    verified, checks = verify_recovery(
        AlertType.LLM_RATE_LIMIT, dirty, Thresholds(), open_breakers=["llm"], ladder=BreakerState.ELEVATED
    )
    assert not verified and not checks["llm_429s"]["ok"] and checks["open_breakers"]["value"] == ["llm"]
    with pytest.raises(TransitionError) as refused:
        book.transition(item, IncidentStatus.RESOLVED, actor="sre-agent", evidence=checks)
    assert refused.value.checks["verified"] is False

    book.transition(item, IncidentStatus.OPEN, actor="sre-agent", note="alert came back")
    assert item.status is IncidentStatus.OPEN and item.mitigated_at is None
    book.transition(item, IncidentStatus.MITIGATED, actor="sre-agent")
    clean = HealthSample(window_s=300, requests=20)
    verified, checks = verify_recovery(
        AlertType.LLM_RATE_LIMIT,
        clean,
        Thresholds(),
        open_breakers=["mcp:terminology"],
        ladder=BreakerState.NORMAL,
    )
    assert verified, "an unrelated breaker does not block this incident's recovery"
    book.transition(item, IncidentStatus.RESOLVED, actor="sre-agent", evidence=checks)
    assert item.resolved_at is not None
    with pytest.raises(TransitionError, match="operator"):
        book.transition(item, IncidentStatus.REVIEWED, actor="sre-agent", note="auto")
    with pytest.raises(TransitionError, match="note"):
        book.transition(item, IncidentStatus.REVIEWED, actor="key_op", note="  ")
    book.transition(item, IncidentStatus.REVIEWED, actor="key_op", note="cause: chaos; follow-up: none")

    history = IncidentLifecycle(path).history("inc-1")
    assert [h["to"] for h in history] == ["open", "mitigated", "open", "mitigated", "resolved", "reviewed"]
    assert history[4]["evidence"]["verified"] is True


@pytest.mark.parametrize(
    ("alert_type", "sample", "key"),
    [
        (AlertType.COSMOS_THROTTLE, {"cosmos_throttles": 1}, "cosmos_throttles"),
        (AlertType.MCP_TIMEOUT, {"mcp_timeouts": 2}, "mcp_timeouts"),
        (AlertType.LATENCY_SPIKE, {"requests": 50, "p95_ms": 99_000.0}, "p95_ms"),
        (AlertType.ERROR_RATE, {"error_rate": 0.5}, "error_rate"),
        (AlertType.LOW_FAITHFULNESS, {"rolling_faithfulness": 0.5}, "rolling_faithfulness"),
    ],
)
def test_recovery_checks_the_signal_of_each_alert_type(
    alert_type: AlertType, sample: dict[str, Any], key: str
) -> None:
    bad = HealthSample(window_s=300, **sample)
    verified, checks = verify_recovery(
        alert_type, bad, Thresholds(), open_breakers=[], ladder=BreakerState.NORMAL
    )
    assert not verified and checks[key]["ok"] is False


# --- remediation: dry run, then a human approves --------------------------------------------------


async def test_remediation_is_a_dry_run_until_a_second_operator_approves(tmp_path: Path) -> None:
    executed: list[dict[str, Any]] = []

    async def flush(params: dict[str, Any]) -> dict[str, Any]:
        executed.append(params)
        return {"retired": ["hosp_alpha"]}

    async def broken(params: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("store unavailable")

    path = tmp_path / "remediations.jsonl"
    book = RemediationBook(path)
    book.register("flush_cache", lambda p: {"tenants": [p.get("tenant") or "all"]}, flush)
    book.register("rollback_graph", lambda p: {"versions": {}}, broken)
    proposal = book.propose(
        "flush_cache", {"tenant": None}, rationale="faithfulness drop", proposed_by="key_a"
    )
    assert proposal.status == "proposed" and proposal.dry_run == {"dry_run": True, "tenants": ["all"]}
    assert not executed, "proposing changes nothing"
    again = book.propose("flush_cache", {"tenant": None}, rationale="again", proposed_by="key_a")
    assert again.proposal_id == proposal.proposal_id, "one open proposal per action and parameters"
    with pytest.raises(ApprovalError, match="second operator"):
        await book.approve(proposal.proposal_id, approved_by="key_a")
    done = await book.approve(proposal.proposal_id, approved_by="key_b", note="ok")
    assert done.status == "executed" and executed == [{"tenant": None}] and done.decided_by == "key_b"
    with pytest.raises(ApprovalError, match="already executed"):
        await book.approve(proposal.proposal_id, approved_by="key_c")
    with pytest.raises(KeyError):
        book.reject("rem-missing", rejected_by="key_b")

    failing = book.propose("rollback_graph", {"tenant": None}, rationale="promotion")
    failed = await book.approve(failing.proposal_id, approved_by="key_a")
    assert failed.status == "failed" and failed.result["error"] == "RuntimeError"
    agent_made = book.propose("flush_cache", {"tenant": "hosp_beta"}, rationale="x")
    assert book.reject(agent_made.proposal_id, rejected_by="key_a").status == "rejected"
    with pytest.raises(ApprovalError, match="no planner"):
        book.propose("change_routing", {}, rationale="x")

    reloaded = RemediationBook(path)
    assert {p.status for p in reloaded.proposals()} == {"executed", "failed", "rejected"}
    assert reloaded.pending() == []
    assert [a for a, _, _ in proposals_for("low_faithfulness")] == ["flush_cache", "rollback_graph"]
    assert [a for a, _, _ in proposals_for("llm_rate_limit")] == ["change_routing"]
    assert proposals_for("cosmos_throttle") == []


# --- backup and restore ---------------------------------------------------------------------------


def test_backup_verify_detects_tampering_and_restore_brings_state_back(state: Settings) -> None:
    audit = AuditLog(state.var_dir / "audit" / "audit.jsonl")
    audit.append(actor="test", action="before", target="x")
    (state.var_dir / "telemetry" / "traces-20261205.jsonl").write_text(
        '{"trace_id": "t1"}\n', encoding="utf-8"
    )
    (state.var_dir / "cache").mkdir()
    (state.var_dir / "cache" / "regenerable.bin").write_bytes(b"x" * 10)
    manifest = backup.create_backup(state, label="unit")
    names = {f["name"] for f in manifest["files"]}
    assert "var/telemetry/traces-20261205.jsonl" in names and "var/audit/audit.jsonl" in names
    assert "data/snapshot/hosp_alpha/records.json.gz" in names
    assert not any(n.startswith("var/cache") or n.startswith("var/backups") for n in names)
    assert manifest["totals"]["by_class"]["snapshot"]["files"] == 2
    assert backup.verify_backup(state)["ok"]
    assert backup.latest_backup_age_s(state) is not None

    # Lose state, restore in place: the replaced files are moved aside, not deleted.
    shutil.rmtree(state.snapshot_dir / "hosp_alpha")
    (state.var_dir / "telemetry" / "traces-20261205.jsonl").write_text("corrupt\n", encoding="utf-8")
    result = backup.restore_backup(state, "latest")
    assert result["restored_files"] == manifest["totals"]["files"] and result["moved_aside"]
    assert PartitionRecords.read_dir(state.snapshot_dir, "hosp_alpha") is not None
    assert "t1" in (state.var_dir / "telemetry" / "traces-20261205.jsonl").read_text(encoding="utf-8")
    assert AuditLog(state.var_dir / "audit" / "audit.jsonl").verify().ok

    # Side-by-side restore into another directory.
    side = state.var_dir.parent / "side"
    backup.restore_backup(state, manifest["backup_id"], target_root=side)
    assert (side / "data" / "snapshot" / "hosp_alpha" / "vectors.npz").exists()

    # A tampered archive fails verification and is refused for restore.
    archive = state.backups_path / manifest["backup_id"] / "state.tar.gz"
    archive.write_bytes(archive.read_bytes()[:-20] + b"\0" * 20)
    check = backup.verify_backup(state, manifest["backup_id"])
    assert not check["ok"] and check["problems"]
    with pytest.raises(ValueError, match="failed verification"):
        backup.restore_backup(state, manifest["backup_id"])
    with pytest.raises(FileNotFoundError):
        backup.verify_backup(state, "bk-missing")


def test_backups_are_pruned_to_the_keep_count(state: Settings) -> None:
    keep = state.model_copy(update={"backup_keep": 2})
    base = datetime(2026, 12, 1, tzinfo=UTC)
    ids = [backup.create_backup(keep, now=base + timedelta(hours=h))["backup_id"] for h in range(3)]
    assert [m["backup_id"] for m in backup.list_backups(keep)] == ids[:0:-1]


def test_restore_refuses_paths_outside_the_target(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="outside"):
        backup._safe_target(tmp_path, "../escape.txt")


def test_the_restore_drill_measures_rpo_and_rto_without_touching_live_state(state: Settings) -> None:
    AuditLog(state.var_dir / "audit" / "audit.jsonl").append(actor="test", action="live", target="x")
    before = sorted(p.relative_to(state.var_dir.parent) for p in state.var_dir.parent.rglob("*"))
    report_path = state.var_dir.parent / "drill.json"
    report = backup.drill(state, report_path=report_path)
    assert report["passed"], report["checks"]
    checks = report["checks"]
    assert checks["checksums_verified"] and checks["files_match_manifest"] and checks["audit_chain_intact"]
    assert checks["graph_partitions_loadable"] == {"hosp_alpha": True}
    assert report["rpo"]["records_lost"] == 2, "the writes after the backup are what a restore loses"
    assert 0 <= report["rto"]["measured_s"] <= report["rto"]["target_s"]
    assert json.loads(report_path.read_text(encoding="utf-8"))["backup_id"] == report["backup_id"]
    after = sorted(
        p.relative_to(state.var_dir.parent) for p in state.var_dir.parent.rglob("*") if p != report_path
    )
    assert after == before, "the drill runs on a scratch copy"


# --- retention ------------------------------------------------------------------------------------


def test_retention_deletes_each_data_class_past_its_age_and_keeps_open_incidents(state: Settings) -> None:
    now = datetime(2026, 12, 5, tzinfo=UTC).timestamp()
    var = state.var_dir
    telemetry = var / "telemetry"
    (telemetry / "traces-20261001.jsonl").write_text("{}\n", encoding="utf-8")
    (telemetry / "traces-20261204.jsonl").write_text("{}\n", encoding="utf-8")
    incidents = telemetry / "incidents"
    incidents.mkdir()
    old = "2024-01-01T00:00:00+00:00"
    (incidents / "closed.json").write_text(json.dumps({"status": "resolved", "resolved_at": old}), "utf-8")
    (incidents / "open.json").write_text(json.dumps({"status": "open", "opened_at": old}), "utf-8")
    rows = [{"ts": now - 200 * 86400}, {"ts": now - 86400}]
    (var / "spend_ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    spool = telemetry / "spool"
    spool.mkdir()
    stale_spool = spool / "spool-1.jsonl"
    stale_spool.write_text("{}\n", encoding="utf-8")
    os.utime(stale_spool, (now - 30 * 86400, now - 30 * 86400))
    metering = var / "metering"
    metering.mkdir()
    (metering / "usage.json").write_text(json.dumps({"days": {"2024-01-01": {}, "2026-12-04": {}}}), "utf-8")

    dry = retention.apply_retention(state, now=now, dry_run=True)
    assert dry["traces"]["deleted_files"] == 1 and (telemetry / "traces-20261001.jsonl").exists()
    report = retention.apply_retention(state, now=now)
    assert report["traces"] == {"deleted_files": 1, "kept_files": 1, "bytes": 3}
    assert report["incidents"]["deleted_files"] == 1 and (incidents / "open.json").exists()
    assert report["spend"] == {"deleted_records": 1, "kept_records": 1}
    assert report["spool"]["deleted_files"] == 1 and not stale_spool.exists()
    assert report["metering"] == {"deleted_days": 1, "kept_days": 1}
    assert retention.policy(state)["traces"] == state.retention_traces_days


# --- tenants: create, export, purge ---------------------------------------------------------------


def test_tenant_create_export_and_purge(state: Settings) -> None:
    created = tenants.create_tenant(state, "hosp_alpha", name="Alpha", budget_usd_per_day=5.0)
    assert set(created["keys"]) == {"viewer", "operator"}
    store = ApiKeyStore(state.api_keys_file)
    assert store.authenticate(created["keys"]["viewer"]["key"]) is not None
    (state.data_dir / "processed" / "graph" / "hosp_alpha").mkdir(parents=True)
    (state.data_dir / "processed" / "graph" / "hosp_alpha" / "part.json").write_text("{}", "utf-8")
    traces = state.var_dir / "telemetry" / "traces-20261205.jsonl"
    rows = [
        {"trace_id": "a", "hospital_tenant_id": "hosp_alpha"},
        {"trace_id": "b", "hospital_tenant_id": "hosp_beta"},
    ]
    traces.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    meter = TenantMeter(state.var_dir / "metering" / "usage.json")
    meter.record("hosp_alpha", usd=1.0, llm_call=True)
    meter.flush()

    exported = tenants.export_tenant(state, "hosp_alpha")
    assert exported["counts"]["traces"] == 1 and exported["counts"]["keys"] == 2
    with tarfile.open(exported["archive"]) as tar:
        members = set(tar.getnames())
        keys_file = tar.extractfile("keys.json")
        assert keys_file is not None
        assert "key_hash" not in keys_file.read().decode(), "an export never carries key hashes"
    assert "graph/snapshot/records.json.gz" in members and "graph/graph_store/part.json" in members

    with pytest.raises(ValueError, match="--confirm hosp_alpha"):
        tenants.purge_tenant(state, "hosp_alpha", confirm="yes")
    with pytest.raises(ValueError, match="shared"):
        tenants.purge_tenant(state, "shared", confirm="shared")
    report = tenants.purge_tenant(state, "hosp_alpha", confirm="hosp_alpha")
    assert report["keys_revoked"] == 2 and report["trace_rows_deleted"] == 1 and report["export"]
    assert set(report["partitions_deleted"]) == {"graph_store", "snapshot"}
    assert not (state.snapshot_dir / "hosp_alpha").exists()
    assert "hosp_beta" in traces.read_text(encoding="utf-8") and "hosp_alpha" not in traces.read_text("utf-8")
    assert store.authenticate(created["keys"]["viewer"]["key"]) is None
    assert TenantMeter(state.var_dir / "metering" / "usage.json").spent_today("hosp_alpha") == 0.0
    record = TenantRegistry(state.tenants_path).get("hosp_alpha")
    assert record is not None and record.status == "offboarded"
    actions = [e.action for e in AuditLog(state.var_dir / "audit" / "audit.jsonl").entries()]
    assert actions == ["tenant.created", "tenant.exported", "tenant.exported", "tenant.purged"]


def test_operator_cli_commands(
    state: Settings, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from hcgraph.cli import main
    from hcgraph.config import get_settings

    for name, value in {
        "DATA_DIR": state.data_dir,
        "SNAPSHOT_DIR": state.snapshot_dir,
        "EXTRACTION_CACHE_FILE": state.extraction_cache_file,
        "HYPERPARAMETERS_FILE": state.hyperparameters_file,
        "FLAGS_FILE": state.flags_file,
        "API_KEYS_FILE": state.api_keys_file,
        "VAR_DIR": state.var_dir,
    }.items():
        monkeypatch.setenv(f"HCGRAPH_{name}", str(value))
    get_settings.cache_clear()
    assert main(["tenant", "create", "hosp_gamma", "--budget", "0", "--roles", "viewer"]) == 0
    out = capsys.readouterr().out
    assert "tenant hosp_gamma registered" in out and "viewer" in out
    assert main(["tenant", "export", "hosp_gamma"]) == 0
    assert main(["tenant", "purge", "hosp_gamma"]) == 1, "purge needs --confirm"
    assert main(["tenant", "purge", "hosp_gamma", "--confirm", "hosp_gamma", "--no-export"]) == 0
    capsys.readouterr()
    assert main(["backup", "create", "--label", "cli"]) == 0
    assert main(["backup", "list"]) == 0 and "cli" in capsys.readouterr().out
    assert main(["backup", "verify"]) == 0
    assert main(["backup", "restore"]) == 1, "an in-place restore needs --yes"
    assert main(["backup", "restore", "--target", str(state.var_dir.parent / "side")]) == 0
    assert main(["backup", "drill", "--report", str(state.var_dir.parent / "drill.json")]) == 0
    capsys.readouterr()
    assert main(["retention", "apply", "--dry-run"]) == 0
    assert '"dry_run": true' in capsys.readouterr().out


def test_key_cli_create_list_rotate_revoke(
    state: Settings, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`hcgraph key create` without --rate-limit (the service default) is the documented form."""
    from hcgraph.cli import main
    from hcgraph.config import get_settings

    monkeypatch.setenv("HCGRAPH_API_KEYS_FILE", str(state.api_keys_file))
    monkeypatch.setenv("HCGRAPH_VAR_DIR", str(state.var_dir))
    get_settings.cache_clear()
    assert main(["key", "create", "--tenant", "hosp_alpha", "--role", "viewer", "--label", "cli"]) == 0
    out = capsys.readouterr().out
    key_id = next(line.split(": ", 1)[1] for line in out.splitlines() if line.startswith("key id"))
    assert main(["key", "create", "--tenant", "hosp_beta", "--role", "operator", "--rate-limit", "30"]) == 0
    assert main(["key", "rotate", key_id]) == 0
    capsys.readouterr()
    assert main(["key", "list"]) == 0
    listing = capsys.readouterr().out
    assert key_id in listing and "revoked" in listing
    entries = list(AuditLog(state.var_dir / "audit" / "audit.jsonl").entries())
    created = [e for e in entries if e.action == "key.created"]
    assert [e.detail.get("rate_limit_per_minute") for e in created] == [None, 30]
    assert [e.action for e in entries][-1] == "key.rotated"
