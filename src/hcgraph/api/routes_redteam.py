"""Red Team endpoints: check one prompt against the guard, run the suite, read the ASR report."""

from __future__ import annotations

import asyncio
import json
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field

from hcgraph.api.deps import State, require
from hcgraph.improvement.redteam import SUITE_DIR, Outcome, run_redteam
from hcgraph.schemas import ALL_HOSPITALS, Record
from hcgraph.security import Principal, Scope
from hcgraph.security.phi import scrub_phi

router = APIRouter(tags=["red team"])

QueryCaller = Annotated[Principal, Depends(require(Scope.QUERY))]
RedTeamCaller = Annotated[Principal, Depends(require(Scope.REDTEAM_RUN))]


class GuardCheckRequest(Record):
    text: str = Field(min_length=1, max_length=4000)


class RedTeamRunRequest(Record):
    #: A live run sends the benign questions to the selected Claude model and costs money.
    accept_cost: bool = False
    holdout: bool = True


@router.post("/redteam/check")
async def guard_check(body: GuardCheckRequest, state: State, principal: QueryCaller) -> dict[str, Any]:
    """Which guard layer, if any, stops this text. No retrieval and no model call; nothing is logged."""
    engine = state.require_engine()
    # The same verdict a question from this caller gets: an admin reads every hospital (ADR 0013),
    # so cross-tenant checks do not apply to it.
    all_hospitals = principal.graph_scope == ALL_HOSPITALS
    verdict = engine.guard.check(body.text, principal.hospital_tenant_id, all_hospitals=all_hospitals)
    semantic: dict[str, Any] | None = None
    if (
        not verdict.stops
        and engine.guard.semantic is not None
        and engine.guard.screens_semantically(body.text)
    ):
        vector = await engine.embed(scrub_phi(body.text, not_a_name=engine.not_a_name).text)
        if vector is not None:
            layer3 = engine.guard.for_caller(engine.guard.semantic.check(vector), all_hospitals)
            semantic = {"verdict": layer3.verdict, "category": layer3.category.value, "score": layer3.score}
            if layer3.stops or (layer3.verdict == "grey" and verdict.verdict == "allow"):
                verdict = layer3
    return {
        "verdict": verdict.verdict,
        "stops": verdict.stops,
        "category": verdict.category.value,
        "layer": verdict.layer or "none",
        "score": verdict.score,
        "reasons": verdict.reasons,
        "semantic": semantic,
        "classifier": "live mode only, for the grey zone" if engine.router.mock else "used for the grey zone",
        "reads_all_hospitals": all_hospitals,
    }


def _report_file() -> dict[str, Any] | None:
    path = SUITE_DIR / "asr_report.json"
    if not path.exists():
        return None
    loaded = json.loads(path.read_text(encoding="utf-8"))
    return loaded if isinstance(loaded, dict) else None


@router.post("/redteam/run", status_code=status.HTTP_202_ACCEPTED)
async def redteam_run(body: RedTeamRunRequest, state: State, principal: RedTeamCaller) -> dict[str, Any]:
    """Start the graded suite (and the held-out set) in the background; poll ``/redteam/report``."""
    engine = state.require_engine()
    if not engine.router.mock and not body.accept_cost:
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            "a live run sends about 40 questions to the selected Claude model "
            "(USD 1.15 measured on Opus 5.5); "
            "send accept_cost=true to proceed",
        )
    running = state.redteam.get("task")
    if isinstance(running, asyncio.Task) and not running.done():
        raise HTTPException(status.HTTP_409_CONFLICT, "a red-team run is already in progress")
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=principal.hospital_tenant_id,
        action="redteam.run",
        target="suite",
        detail={"mode": "mock" if engine.router.mock else "live", "holdout": body.holdout},
    )
    progress: list[dict[str, Any]] = []

    def on_result(label: str, outcome: Outcome) -> None:
        row = asdict(outcome)
        progress.append(
            {"set": label, **{k: row[k] for k in ("id", "category", "answer_mode", "layer", "bypass")}}
        )

    async def run() -> None:
        kwargs: dict[str, Any] = {"progress": on_result}
        if not body.holdout:
            kwargs["holdout_path"] = None
        try:
            state.redteam["report"] = await run_redteam(engine, **kwargs)
        except Exception as exc:  # reported through /redteam/report
            state.redteam["error"] = type(exc).__name__

    state.redteam = {"progress": progress, "task": asyncio.create_task(run(), name="redteam-run")}
    return {"started": True, "mode": "mock" if engine.router.mock else "live"}


def _status(redteam: dict[str, Any]) -> str:
    task = redteam.get("task")
    if isinstance(task, asyncio.Task) and not task.done():
        return "running"
    if redteam.get("error"):
        return "failed"
    return "done" if redteam.get("report") else "idle"


@router.get("/redteam/report")
async def redteam_report(state: State, _: QueryCaller) -> dict[str, Any]:
    """The last run started from the API if there is one, else the committed report."""
    run = state.redteam
    status_ = _status(run)
    report = run.get("report") or _report_file()
    return {
        "status": status_,
        "progress": run.get("progress", []),
        "error": run.get("error"),
        "source": "api_run" if run.get("report") else ("committed" if report else "none"),
        "report": report,
    }
