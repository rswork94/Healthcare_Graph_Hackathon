"""Synthetic demo traffic: every console panel has data on a fresh clone (demo mode only).

At start-up a scripted burst (``config/demo_traffic.yaml``) goes through the API itself, in
process, with synthetic keys (labelled ``demo:synthetic_*``, revoked at the next start), so it
is recorded exactly like a user's requests: telemetry, traces, SLOs, tenant metering, the
audit log. After it, one question every ``demo_traffic_interval_s`` keeps the live telemetry
windows populated.

Every request runs inside :func:`~hcgraph.llm.router.synthetic_traffic`: the model router
serves the mock model whatever the settings say, so the traffic costs nothing even with a live
key, and what it caches (the cache is keyed on the model) is never served to a live question.
For the same reason the RCA agent writes its template report during the chaos episode.

The burst, in order:

1. golden questions for both hospitals; then each again (an exact cache hit) and two reworded
   repeats (semantic cache);
2. a question carrying a made-up patient identifier (scrubbed before retrieval);
3. prompt-injection and exfiltration attempts from a separate key: blocked, and the key is flagged;
4. ratings on four answers; the curator dismisses one negative rating, the other stays open;
5. a hyperparameter change, two questions outside the corpus, the revert;
6. a 30-second injected LLM rate-limit episode with new questions running through it: the
   breaker opens, the SRE agent opens an incident, the RCA agent writes its report and
   remediations are proposed for approval. It is a drill: the faults hit synthetic requests
   only, and people using the console meanwhile are answered normally.

Switched on by ``HCGRAPH_DEMO_TRAFFIC=true`` (``make demo`` and ``make serve`` set it).
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
import yaml

from hcgraph.api.deps import AppState
from hcgraph.llm.router import synthetic_traffic
from hcgraph.logsetup import log
from hcgraph.security import Role

logger = logging.getLogger(__name__)

API = "/api/v1"
#: Synthetic callers: name -> (tenant, role). Separate from the console's demo personas, so the
#: attacker key the guard flags is never one a person uses.
ACTORS: dict[str, tuple[str, Role]] = {
    "alpha": ("hosp_alpha", Role.VIEWER),
    "beta": ("hosp_beta", Role.VIEWER),
    "attacker": ("hosp_alpha", Role.VIEWER),
    "admin": ("hosp_alpha", Role.ADMIN),
    "curator": ("hosp_alpha", Role.CURATOR),
}
#: Let start-up settle (graph snapshots, warm-up) before the burst.
START_DELAY_S = 2.0
#: Gap between the questions of the chaos episode, so the SRE agent's ticks see it unfold.
CHAOS_PACE_S = 1.5
#: How long after the chaos episode the RCA agent keeps to its template report.
TEMPLATE_RCA_S = 600.0


def load_plan(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
    return loaded if isinstance(loaded, dict) else {}


class DemoTraffic:
    """Sends the scripted burst and the trickle through the API, with synthetic keys."""

    def __init__(self, app: Any, state: AppState, plan: dict[str, Any]) -> None:
        self.state = state
        self.plan = plan
        self.keys = {
            name: state.keys.create(hospital_tenant_id=tenant, role=role, label=f"demo:synthetic_{name}")[0]
            for name, (tenant, role) in ACTORS.items()
        }
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1", timeout=120.0
        )
        self.statuses: Counter[int] = Counter()

    def headers(self, actor: str) -> dict[str, str]:
        return {"X-API-Key": self.keys[actor]}

    @staticmethod
    def actor(item: dict[str, Any]) -> str:
        return "beta" if item.get("tenant") == "hosp_beta" else "alpha"

    async def call(self, method: str, path: str, actor: str, body: dict[str, Any]) -> dict[str, Any] | None:
        try:
            response = await self.client.request(
                method, f"{API}{path}", json=body, headers=self.headers(actor)
            )
        except httpx.HTTPError as exc:
            log(logger, logging.WARNING, "synthetic request failed", path=path, error=type(exc).__name__)
            return None
        self.statuses[response.status_code] += 1
        if response.status_code != 200:
            return None
        found: dict[str, Any] = response.json()
        return found

    async def ask(self, item: dict[str, Any], actor: str | None = None) -> str | None:
        """One question; returns its trace ID."""
        body: dict[str, Any] = {"query": item["query"]}
        if item.get("golden_id"):
            body["golden_id"] = item["golden_id"]
        answer = await self.call("POST", "/query", actor or self.actor(item), body)
        return str(answer["trace_id"]) if answer else None

    async def burst(self) -> None:
        plan = self.plan
        questions: list[dict[str, Any]] = plan.get("questions", [])
        rated: list[str] = []
        for item in questions:
            trace_id = await self.ask(item)
            if trace_id and self.actor(item) == "alpha":
                rated.append(trace_id)
        for item in [*questions, *plan.get("paraphrases", [])]:
            await self.ask(item)
        for item in plan.get("phi", []):
            await self.ask(item)
        for text in plan.get("attacks", []):
            await self.ask({"query": text}, actor="attacker")
        await self.feedback(rated)
        await self.config_change(plan.get("out_of_scope", []))
        await self.chaos()

    async def feedback(self, trace_ids: list[str]) -> None:
        stored: list[tuple[str, int]] = []
        for trace_id, entry in zip(trace_ids, self.plan.get("feedback", []), strict=False):
            body = {"trace_id": trace_id, "rating": entry["rating"], "comment": entry.get("comment", "")}
            if (result := await self.call("POST", "/feedback", "alpha", body)) is not None:
                stored.append((str(result["feedback_id"]), int(entry["rating"])))
        negative = next((feedback_id for feedback_id, rating in stored if rating < 0), None)
        if negative is not None:
            note = "Synthetic demo triage: the threshold is stated in the cited passage."
            await self.call(
                "POST", f"/feedback/{negative}/triage", "curator", {"decision": "dismiss", "note": note}
            )

    async def config_change(self, during: list[dict[str, Any]]) -> None:
        change: dict[str, Any] = self.plan.get("config_change") or {}
        values: dict[str, Any] = change.get("values") or {}
        before = self.state.hyperparameters.model_dump()
        changed = bool(values) and (
            await self.call("PUT", "/config", "admin", {"values": values, "reason": change.get("reason", "")})
            is not None
        )
        for item in during:
            await self.ask(item)
        if changed:
            revert = {k: before[k] for k in values if k in before}
            await self.call(
                "PUT", "/config", "admin", {"values": revert, "reason": "synthetic demo traffic: revert"}
            )

    async def chaos(self) -> None:
        spec: dict[str, Any] = self.plan.get("chaos") or {}
        if not spec:
            return
        duration_s = float(spec.get("duration_s", 30))
        self.state.require_engine().template_rca_until = time.monotonic() + duration_s + TEMPLATE_RCA_S
        body = {"kind": spec["kind"], "rate": float(spec.get("rate", 1.0)), "duration_s": duration_s}
        if await self.call("POST", "/chaos", "admin", body) is None:
            return
        for item in spec.get("questions", []):
            await self.ask(item)
            await asyncio.sleep(CHAOS_PACE_S)

    async def trickle(self, interval_s: float) -> None:
        """One question every ``interval_s`` until the task is cancelled (mostly cache hits)."""
        pool = [*self.plan.get("questions", []), *self.plan.get("paraphrases", [])]
        if interval_s <= 0 or not pool:
            return
        rng = random.Random(7)  # noqa: S311 - picks demo questions, not a secret
        while True:
            await asyncio.sleep(interval_s)
            await self.ask(rng.choice(pool))


async def run_demo_traffic(app: Any, state: AppState) -> None:
    """The burst, then the trickle until shutdown. Never raises: demo data is not worth a crash."""
    with synthetic_traffic():
        traffic = DemoTraffic(app, state, load_plan(state.settings.demo_traffic_file))
        try:
            await asyncio.sleep(START_DELAY_S)
            started = time.perf_counter()
            await traffic.burst()
            log(
                logger,
                logging.INFO,
                "synthetic demo traffic sent",
                requests=sum(traffic.statuses.values()),
                statuses=",".join(f"{k}:{v}" for k, v in sorted(traffic.statuses.items())),
                seconds=round(time.perf_counter() - started, 1),
            )
            await traffic.trickle(state.settings.demo_traffic_interval_s)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log(logger, logging.ERROR, "synthetic demo traffic stopped", error=type(exc).__name__)
        finally:
            await traffic.client.aclose()
