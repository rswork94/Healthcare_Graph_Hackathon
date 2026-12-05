"""M8: the audit log exported as a FHIR R4 Bundle of AuditEvent and Provenance resources."""

from __future__ import annotations

import json
from pathlib import Path

from hcgraph.audit import AuditLog
from hcgraph.audit.fhir import action_code, fhir_bundle, outcome_code


def _log(path: Path) -> AuditLog:
    log = AuditLog(path)
    log.append(
        actor="k-admin",
        role="admin",
        action="graph.promoted",
        target="hosp_alpha:g-000000000002",
        hospital_tenant_id="hosp_alpha",
        detail={"previous": "g-000000000001"},
        versions={"graph": "g-000000000002"},
    )
    log.append(
        actor="k-viewer",
        role="viewer",
        action="query.answered",
        target="trace-1",
        hospital_tenant_id="hosp_alpha",
    )
    log.append(actor="k-viewer", role="viewer", action="graph.promote", outcome="denied")
    return log


def _extensions(resource: dict) -> dict:  # type: ignore[type-arg]
    return {e["url"]: e for e in resource.get("extension", [])}


def test_codes_follow_the_fhir_value_sets() -> None:
    assert [action_code(a) for a in ("key.created", "key.revoked", "graph.promoted", "audit.exported")] == [
        "C",
        "D",
        "U",
        "R",
    ]
    assert action_code("query.answered") == "E"
    assert [outcome_code(o) for o in ("ok", "denied", "error")] == ["0", "4", "8"]


def test_bundle_holds_an_audit_event_per_entry_and_provenance_per_target(tmp_path: Path) -> None:
    log = _log(tmp_path / "audit.jsonl")
    bundle = fhir_bundle(log.entries(), log.verify(), exported_by="k-auditor")
    assert bundle["resourceType"] == "Bundle" and bundle["type"] == "collection"
    resources = [e["resource"] for e in bundle["entry"]]
    kinds = [r["resourceType"] for r in resources]
    # Three entries, two of them with a target: three AuditEvents and two Provenance resources.
    assert kinds == ["AuditEvent", "Provenance", "AuditEvent", "Provenance", "AuditEvent"]
    assert all(e["fullUrl"].startswith("urn:uuid:") for e in bundle["entry"])
    assert len({e["fullUrl"] for e in bundle["entry"]}) == 5

    promoted, provenance, _, _, denied = resources
    assert promoted["action"] == "U" and promoted["outcome"] == "0"
    assert promoted["subtype"][0]["code"] == "graph.promoted"
    assert promoted["agent"][0]["who"]["identifier"]["value"] == "k-admin"
    chain = {e["url"]: e for e in _extensions(promoted)["urn:hcgraph:audit-chain"]["extension"]}
    entries = list(log.entries())
    assert chain["seq"]["valueInteger"] == 1 and chain["entryHash"]["valueString"] == entries[0].entry_hash
    assert _extensions(promoted)["urn:hcgraph:tenant"]["valueString"] == "hosp_alpha"
    details = {d["type"]: d["valueString"] for d in promoted["entity"][0]["detail"]}
    assert details == {"previous": "g-000000000001", "version:graph": "g-000000000002"}

    # The Provenance names the target and points back at its AuditEvent.
    assert provenance["target"][0]["identifier"]["value"] == "hosp_alpha:g-000000000002"
    assert provenance["activity"]["coding"][0]["code"] == "UPDATE"
    assert provenance["entity"][0]["what"]["reference"] == bundle["entry"][0]["fullUrl"]

    assert denied["outcome"] == "4" and denied["outcomeDesc"] == "denied"
    assert "urn:hcgraph:tenant" not in _extensions(denied)

    verification = {
        e["url"]: next(v for k, v in e.items() if k.startswith("value"))
        for e in bundle["meta"]["extension"][0]["extension"]
    }
    assert verification == {"ok": True, "entries": 3, "exportedEntries": 3, "exportedBy": "k-auditor"}
    json.dumps(bundle)  # plain JSON all the way down


def test_a_broken_chain_is_reported_in_the_bundle(tmp_path: Path) -> None:
    path = tmp_path / "audit.jsonl"
    log = _log(path)
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join([lines[0], lines[2]]) + "\n", encoding="utf-8")
    bundle = fhir_bundle(log.entries(), log.verify())
    verification = {e["url"]: e for e in bundle["meta"]["extension"][0]["extension"]}
    assert verification["ok"]["valueBoolean"] is False
    assert verification["brokenAt"]["valueInteger"] == 3
