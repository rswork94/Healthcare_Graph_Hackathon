"""Configuration, feature flags, audit log and demo keys."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import Field, ValidationError

from hcgraph.api.deps import State, require
from hcgraph.config import DEFAULT_FLAGS, HYPERPARAMETER_REGISTRY, FeatureFlags, Hyperparameters
from hcgraph.schemas import Record
from hcgraph.security import Principal, Scope

router = APIRouter(tags=["config"])

ConfigWriter = Annotated[Principal, Depends(require(Scope.CONFIG_WRITE))]


class ConfigUpdate(Record):
    values: dict[str, float | int] = Field(default_factory=dict)
    reason: str = Field(default="", max_length=200)


class FlagsUpdate(Record):
    values: dict[str, bool] = Field(default_factory=dict)
    reason: str = Field(default="", max_length=200)


def _history_file(state: State) -> Any:
    path = state.settings.var_dir / "config" / "history.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _remember(state: State, entry: dict[str, Any]) -> None:
    state.config_history.append(entry)
    with _history_file(state).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, default=str) + "\n")


@router.put("/config")
async def put_config(body: ConfigUpdate, state: State, principal: ConfigWriter) -> dict[str, Any]:
    """Change hyperparameters at run time (validated against the registry; ingest-time ones are refused)."""
    ingest_only = [
        k
        for k in body.values
        if k in HYPERPARAMETER_REGISTRY and HYPERPARAMETER_REGISTRY[k].applies == "ingest"
    ]
    if ingest_only:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"ingest-time hyperparameters need a re-ingest: {', '.join(sorted(ingest_only))}",
        )
    before = state.hyperparameters
    try:
        after = Hyperparameters.model_validate({**before.model_dump(), **body.values})
    except ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    state.hyperparameters = after
    if state.engine is not None:
        state.engine.update_hyperparameters(after)
    changed = {
        k: {"from": before.model_dump()[k], "to": v}
        for k, v in after.model_dump().items()
        if before.model_dump()[k] != v
    }
    _remember(
        state,
        {
            "at": datetime.now(UTC).isoformat(),
            "by": principal.key_id,
            "kind": "hyperparameters",
            "changed": changed,
            "snapshot_id": after.snapshot_id(),
            "reason": body.reason,
        },
    )
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=principal.hospital_tenant_id,
        action="config.update",
        target=after.snapshot_id(),
        detail={k: str(v["to"]) for k, v in changed.items()},
    )
    return {"values": after.model_dump(), "snapshot_id": after.snapshot_id(), "changed": changed}


@router.get("/config/history")
async def config_history(
    state: State, _: Annotated[Principal, Depends(require(Scope.CONFIG_READ))]
) -> dict[str, Any]:
    return {"history": state.config_history[-100:]}


@router.get("/flags")
async def get_flags(
    state: State, _: Annotated[Principal, Depends(require(Scope.CONFIG_READ))]
) -> dict[str, Any]:
    return {"values": dict(state.flags.values), "known": sorted(DEFAULT_FLAGS)}


@router.put("/flags")
async def put_flags(body: FlagsUpdate, state: State, principal: ConfigWriter) -> dict[str, Any]:
    unknown = sorted(set(body.values) - set(DEFAULT_FLAGS))
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"unknown flags: {', '.join(unknown)}")
    flags = FeatureFlags(values={**state.flags.values, **body.values})
    state.flags = flags
    if state.engine is not None:
        state.engine.update_flags(flags)
    _remember(
        state,
        {
            "at": datetime.now(UTC).isoformat(),
            "by": principal.key_id,
            "kind": "flags",
            "changed": body.values,
            "reason": body.reason,
        },
    )
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=principal.hospital_tenant_id,
        action="flags.update",
        target=",".join(sorted(body.values)),
        detail={k: v for k, v in body.values.items()},
    )
    return {"values": dict(flags.values)}


@router.get("/audit")
async def audit(
    state: State,
    principal: Annotated[Principal, Depends(require(Scope.AUDIT_READ))],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> dict[str, Any]:
    entries = list(state.audit.entries())
    if principal.role.value != "admin":
        entries = [e for e in entries if e.hospital_tenant_id in {principal.hospital_tenant_id, ""}]
    return {
        "entries": [e.model_dump(mode="json") for e in entries[-limit:]],
        "verification": state.audit.verify().model_dump(),
    }


@router.get("/demo/keys")
async def demo_keys(state: State, request: Request) -> dict[str, Any]:
    """Demo mode only, and only to a browser on this machine: the local demo keys for the UI."""
    client = request.client.host if request.client else ""
    if not state.settings.demo_mode or client not in {"127.0.0.1", "::1", "localhost", "testclient"}:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not available")
    return {
        "keys": state.demo_keys,
        "note": "Local demo keys, re-issued at every start. Never use demo mode on a shared host.",
    }
