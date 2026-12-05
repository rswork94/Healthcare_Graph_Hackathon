"""Risky remediation as a dry run that needs human approval.

The SRE agent (or an operator) *proposes* an action; the proposal carries a
dry run that says exactly what would change. Nothing happens until an
operator approves it through ``POST /api/v1/remediations/{id}/approve``; a
proposal made by an operator must be approved by a different key (four eyes).
Every step is in the audit log and ``var/ops/remediations.jsonl``.

- ``flush_cache``: the dry run names the tenants whose cached answers, subgraphs
  and semantic entries retire; approval bumps their cache epoch, so every old
  key is unreachable and expires on its TTL.
- ``rollback_graph``: the dry run shows the serving graph versions; approval
  drops the in-memory snapshots and reloads them from storage (or runs a
  registered rollback hook), retiring cached answers.
- ``change_routing``: the dry run shows the ladder state now and the pinned
  state, for how long; approval pins the degrade ladder (fallback model or
  extractive only) for the duration.
"""

from __future__ import annotations

import json
import secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

Action = Literal["flush_cache", "rollback_graph", "change_routing"]
ACTIONS: tuple[Action, ...] = ("flush_cache", "rollback_graph", "change_routing")
AGENT = "sre-agent"


class RemediationProposal(BaseModel):
    proposal_id: str
    action: Action
    params: dict[str, Any] = Field(default_factory=dict)
    rationale: str = ""
    incident_id: str | None = None
    status: Literal["proposed", "rejected", "executed", "failed"] = "proposed"
    dry_run: dict[str, Any] = Field(default_factory=dict)
    proposed_by: str = AGENT
    proposed_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))
    decided_by: str | None = None
    decided_at: str | None = None
    note: str = ""
    result: dict[str, Any] = Field(default_factory=dict)


class ApprovalError(ValueError):
    pass


Planner = Callable[[dict[str, Any]], dict[str, Any]]
Executor = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


class RemediationBook:
    def __init__(self, path: Path | None) -> None:
        self.path = path
        self.planners: dict[str, Planner] = {}
        self.executors: dict[str, Executor] = {}
        self._items: dict[str, RemediationProposal] = {}
        self._load()

    def register(self, action: Action, planner: Planner, executor: Executor) -> None:
        self.planners[action] = planner
        self.executors[action] = executor

    def _load(self) -> None:
        if self.path is None or not self.path.exists():
            return
        for line in self.path.read_text(encoding="utf-8").splitlines():
            try:
                item = RemediationProposal.model_validate_json(line)
            except ValueError:
                continue
            self._items[item.proposal_id] = item  # the last line for an ID wins

    def _write(self, item: RemediationProposal) -> None:
        self._items[item.proposal_id] = item
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(item.model_dump_json() + "\n")

    def get(self, proposal_id: str) -> RemediationProposal | None:
        return self._items.get(proposal_id)

    def proposals(self, status: str | None = None, limit: int = 100) -> list[RemediationProposal]:
        items = sorted(self._items.values(), key=lambda p: p.proposed_at, reverse=True)
        return [p for p in items if status is None or p.status == status][:limit]

    def pending(self) -> list[RemediationProposal]:
        return self.proposals("proposed")

    def propose(
        self,
        action: Action,
        params: dict[str, Any],
        *,
        rationale: str,
        incident_id: str | None = None,
        proposed_by: str = AGENT,
    ) -> RemediationProposal:
        """A dry run only: nothing changes until an operator approves it."""
        if action not in self.planners:
            raise ApprovalError(f"no planner for {action!r}")
        for existing in self.pending():
            if existing.action == action and existing.params == params:
                return existing  # one open proposal per action and parameters
        item = RemediationProposal(
            proposal_id=f"rem-{secrets.token_hex(5)}",
            action=action,
            params=params,
            rationale=rationale[:500],
            incident_id=incident_id,
            proposed_by=proposed_by,
            dry_run={"dry_run": True, **self.planners[action](params)},
        )
        self._write(item)
        return item

    def _decide(self, proposal_id: str, decided_by: str) -> RemediationProposal:
        item = self._items.get(proposal_id)
        if item is None:
            raise KeyError(proposal_id)
        if item.status != "proposed":
            raise ApprovalError(f"proposal {proposal_id} is already {item.status}")
        if item.proposed_by != AGENT and item.proposed_by == decided_by:
            raise ApprovalError(
                "a proposal needs a second operator: the proposer cannot approve or reject it"
            )
        return item

    async def approve(self, proposal_id: str, *, approved_by: str, note: str = "") -> RemediationProposal:
        item = self._decide(proposal_id, approved_by)
        try:
            result = await self.executors[item.action](item.params)
            status: Literal["executed", "failed"] = "executed"
        except Exception as exc:
            result = {"error": type(exc).__name__, "detail": str(exc)[:300]}
            status = "failed"
        done = item.model_copy(
            update={
                "status": status,
                "decided_by": approved_by,
                "decided_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "note": note[:500],
                "result": result,
            }
        )
        self._write(done)
        return done

    def reject(self, proposal_id: str, *, rejected_by: str, note: str = "") -> RemediationProposal:
        item = self._decide(proposal_id, rejected_by)
        done = item.model_copy(
            update={
                "status": "rejected",
                "decided_by": rejected_by,
                "decided_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "note": note[:500],
            }
        )
        self._write(done)
        return done


def proposals_for(alert_type: str) -> list[tuple[Action, dict[str, Any], str]]:
    """Risky actions the SRE agent proposes (as dry runs) for an alert type."""
    if alert_type == "low_faithfulness":
        return [
            (
                "flush_cache",
                {"tenant": None},
                "Answers cached before the faithfulness drop may be the ones failing verification.",
            ),
            (
                "rollback_graph",
                {"tenant": None},
                "If the drop follows a graph promotion, reloading the stored graph restores "
                "the last version.",
            ),
        ]
    if alert_type in {"llm_rate_limit", "latency_spike"}:
        return [
            (
                "change_routing",
                {"mode": "fallback", "duration_s": 900},
                "Pin the ladder to the Sonnet 5.5 fallback with one hop for 15 minutes to stay under "
                "the provider's limit while it recovers.",
            )
        ]
    return []


def to_json(item: RemediationProposal) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(item.model_dump_json())
    return data
