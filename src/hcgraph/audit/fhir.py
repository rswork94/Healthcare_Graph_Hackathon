"""The audit log as a FHIR R4 Bundle of ``AuditEvent`` and ``Provenance`` resources.

Hospitals keep audit trails in their FHIR servers and SIEM tools; this export lets them
take ours as is. Each audit entry becomes one ``AuditEvent``; an entry that changed
or produced something (a graph promotion, a configuration change, a curator decision,
a replay) also gets a ``Provenance`` naming that target, the agent and the activity, with
the ``AuditEvent`` as its source entity.

The hash chain travels with the export: every ``AuditEvent`` carries its sequence number,
the previous entry's hash and its own hash in an extension, and the Bundle carries the
result of verifying the chain when it was exported. A receiver can re-verify it.

Like the log itself, the export holds IDs, hashes and versions, never query text or PHI.
Resources are plain dicts (no FHIR library): the shapes follow R4
(https://hl7.org/fhir/R4/auditevent.html, https://hl7.org/fhir/R4/provenance.html).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from hcgraph.audit.log import AuditEntry, ChainVerification

FHIR_VERSION = "4.0.1"
SYSTEM = "urn:hcgraph"
_NAMESPACE = uuid.UUID("6f1c2a53-6f0e-4d0c-9a59-6c7c2b7c1d11")

AUDIT_TYPE = {
    "system": "http://terminology.hl7.org/CodeSystem/audit-event-type",
    "code": "rest",
    "display": "RESTful Operation",
}
SOURCE_TYPE = {
    "system": "http://terminology.hl7.org/CodeSystem/security-source-type",
    "code": "4",
    "display": "Application Server",
}
DATA_OPERATION = "http://terminology.hl7.org/CodeSystem/v3-DataOperation"


def _uuid(kind: str, entry: AuditEntry) -> str:
    return str(uuid.uuid5(_NAMESPACE, f"{kind}:{entry.seq}:{entry.entry_hash}"))


def action_code(action: str) -> str:
    """FHIR ``AuditEvent.action``: C create, R read, U update, D delete, E execute."""
    verb = action.rsplit(".", 1)[-1]
    if verb in {"created", "create", "issued", "registered", "append"}:
        return "C"
    if verb in {"revoked", "deleted", "delete", "retired"}:
        return "D"
    if verb in {
        "update",
        "updated",
        "promote",
        "promoted",
        "rollback",
        "rolled_back",
        "rotated",
        "decided",
        "triaged",
    }:
        return "U"
    if verb in {"read", "export", "exported", "viewed"}:
        return "R"
    return "E"


def outcome_code(outcome: str) -> str:
    """FHIR ``AuditEvent.outcome``: 0 success, 4 minor failure (denied), 8 serious failure."""
    if outcome == "ok":
        return "0"
    if outcome in {"denied", "rejected", "refused"}:
        return "4"
    return "8"


def _operation(code: str) -> str:
    return {"C": "CREATE", "R": "READ", "U": "UPDATE", "D": "DELETE"}.get(code, "EXECUTE")


def _agent_who(entry: AuditEntry) -> dict[str, Any]:
    return {"identifier": {"system": f"{SYSTEM}:api-key", "value": entry.actor}, "display": entry.actor}


def audit_event(entry: AuditEntry) -> dict[str, Any]:
    code = action_code(entry.action)
    resource: dict[str, Any] = {
        "resourceType": "AuditEvent",
        "id": f"audit-{entry.seq}",
        "meta": {"versionId": "1", "lastUpdated": entry.timestamp.isoformat()},
        "extension": [
            {
                "url": f"{SYSTEM}:audit-chain",
                "extension": [
                    {"url": "seq", "valueInteger": entry.seq},
                    {"url": "prevHash", "valueString": entry.prev_hash},
                    {"url": "entryHash", "valueString": entry.entry_hash},
                ],
            }
        ],
        "type": AUDIT_TYPE,
        "subtype": [{"system": f"{SYSTEM}:audit-action", "code": entry.action}],
        "action": code,
        "recorded": entry.timestamp.isoformat(),
        "outcome": outcome_code(entry.outcome),
        "agent": [
            {
                "type": {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/extra-security-role-type",
                            "code": "humanuser" if entry.actor not in {"system", "cli"} else "dataprocessor",
                        }
                    ]
                },
                "role": [{"text": entry.role or "system"}],
                "who": _agent_who(entry),
                "requestor": entry.actor not in {"system"},
            }
        ],
        "source": {"site": "hcgraph", "observer": {"display": "hcgraph API"}, "type": [SOURCE_TYPE]},
    }
    if entry.outcome != "ok":
        resource["outcomeDesc"] = entry.outcome
    if entry.hospital_tenant_id:
        resource["extension"].append({"url": f"{SYSTEM}:tenant", "valueString": entry.hospital_tenant_id})
    details = [{"type": str(k), "valueString": str(v)} for k, v in sorted(entry.detail.items())]
    details += [{"type": f"version:{k}", "valueString": str(v)} for k, v in sorted(entry.versions.items())]
    if entry.target or details:
        entity: dict[str, Any] = {}
        if entry.target:
            entity["what"] = {"identifier": {"system": f"{SYSTEM}:target", "value": entry.target}}
        if details:
            entity["detail"] = details
        resource["entity"] = [entity]
    return resource


def provenance(entry: AuditEntry, audit_url: str) -> dict[str, Any]:
    code = action_code(entry.action)
    return {
        "resourceType": "Provenance",
        "id": f"prov-{entry.seq}",
        "target": [{"identifier": {"system": f"{SYSTEM}:target", "value": entry.target}}],
        "recorded": entry.timestamp.isoformat(),
        "activity": {
            "coding": [{"system": DATA_OPERATION, "code": _operation(code)}],
            "text": entry.action,
        },
        "agent": [
            {
                "type": {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/provenance-participant-type",
                            "code": "author" if entry.actor not in {"system", "cli"} else "assembler",
                        }
                    ]
                },
                "who": _agent_who(entry),
            }
        ],
        "entity": [
            {"role": "source", "what": {"reference": audit_url, "display": f"audit entry {entry.seq}"}}
        ],
    }


def fhir_bundle(
    entries: Iterable[AuditEntry], verification: ChainVerification, *, exported_by: str = ""
) -> dict[str, Any]:
    """A ``collection`` Bundle: one AuditEvent per entry, one Provenance per entry with a target."""
    resources: list[dict[str, Any]] = []
    count = 0
    for entry in entries:
        count += 1
        audit_url = f"urn:uuid:{_uuid('audit', entry)}"
        resources.append({"fullUrl": audit_url, "resource": audit_event(entry)})
        if entry.target:
            resources.append(
                {
                    "fullUrl": f"urn:uuid:{_uuid('provenance', entry)}",
                    "resource": provenance(entry, audit_url),
                }
            )
    now = datetime.now(UTC).isoformat(timespec="seconds")
    # Bundle is not a DomainResource (no extension of its own): the chain verification goes on its meta.
    verified: list[dict[str, Any]] = [
        {"url": "ok", "valueBoolean": verification.ok},
        {"url": "entries", "valueInteger": verification.entries},
        {"url": "exportedEntries", "valueInteger": count},
    ]
    if verification.broken_at is not None:
        verified.append({"url": "brokenAt", "valueInteger": verification.broken_at})
    if exported_by:
        verified.append({"url": "exportedBy", "valueString": exported_by})
    return {
        "resourceType": "Bundle",
        "id": str(uuid.uuid4()),
        "meta": {
            "lastUpdated": now,
            "tag": [{"system": f"{SYSTEM}:fhir-version", "code": FHIR_VERSION}],
            "extension": [{"url": f"{SYSTEM}:audit-chain-verification", "extension": verified}],
        },
        "type": "collection",
        "timestamp": now,
        "entry": resources,
    }
