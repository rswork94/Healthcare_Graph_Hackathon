"""Answer replay: rebuild a stored trace's context and prompt from the versions it was answered with.

A trace records its version tuple (graph version with the curator overrides that were
applied, prompt identities, configuration) and a fingerprint (the SHA-256 of the
retrieved context and of the first system prompt, plus the prompt arguments; never
the query text). A replay builds a separate engine pinned to those versions, answers
the trace's scrubbed question again without any cache, and checks that the context
and the prompt hash to the same values. When they do, the model saw exactly what it
saw the first time; a different answer is then the model's doing, not the platform's.

Limits, reported as notes rather than hidden:
- a follow-up in a conversation is replayed without the conversation history;
- feature flags are today's (the trace records the configuration, not the flags);
- a graph version that is no longer stored cannot be pinned, and the replay says so.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from hcgraph.config import FeatureFlags, Hyperparameters, Settings, load_flags, load_hyperparameters
from hcgraph.graph.costar import prompt_sha256
from hcgraph.improvement.engines import scoped_engine
from hcgraph.schemas import QueryRequest, QueryResponse, QueryTrace, RetrievalMode, TraceFingerprint
from hcgraph.security import Principal

_SERVED = re.compile(r"^(?P<base>g-[0-9a-f]{6,40})(?:\+cur(?P<seq>\d+))?$")
_PROMPT = re.compile(r"^v(?P<version>\d+):")


def parse_served(graph: str) -> tuple[str | None, int]:
    """``g-abc+cur3`` -> ``("g-abc", 3)``; ``g-abc`` -> ``("g-abc", 0)``; anything else -> ``(None, 0)``."""
    match = _SERVED.match(graph or "")
    if match is None:
        return None, 0
    return match["base"], int(match["seq"] or 0)


def prompt_version(identity: str) -> int | None:
    match = _PROMPT.match(identity or "")
    return int(match["version"]) if match else None


@dataclass
class ReplayOutcome:
    response: QueryResponse
    original: TraceFingerprint | None
    replayed: TraceFingerprint | None
    same_context: bool | None
    same_prompt: bool | None
    pinned: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def replay_hyperparameters(trace: QueryTrace, base: Hyperparameters) -> Hyperparameters:
    known = {k: v for k, v in trace.hyperparameters.items() if k in Hyperparameters.model_fields}
    return Hyperparameters.model_validate({**base.model_dump(), **known})


def replay_request(trace: QueryTrace) -> QueryRequest:
    mode = trace.plan.retrieval_mode
    return QueryRequest(
        query=trace.query_scrubbed,
        retrieval_mode=RetrievalMode(mode)
        if mode in {m.value for m in RetrievalMode}
        else RetrievalMode.AUTO,
        as_of=trace.fingerprint.as_of if trace.fingerprint else None,
    )


async def replay_trace(
    settings: Settings,
    trace: QueryTrace,
    principal: Principal,
    *,
    hyperparameters: Hyperparameters | None = None,
    flags: FeatureFlags | None = None,
) -> ReplayOutcome:
    """Answer ``trace`` again from the versions it records and compare the fingerprints."""
    if not trace.query_scrubbed:
        raise ValueError("this trace has no replayable query (it was refused)")
    tenant = trace.hospital_tenant_id
    notes: list[str] = []
    graph, seq = parse_served(trace.versions.graph)
    costar_identity = trace.versions.prompts.get("costar", "")
    costar_v = prompt_version(costar_identity)
    hp = replay_hyperparameters(trace, hyperparameters or load_hyperparameters(settings.hyperparameters_file))
    if graph is None:
        notes.append("the trace names no graph version: replayed against the version served today")
    if trace.thread_id:
        notes.append("a follow-up in a conversation: replayed without the conversation history")
    if trace.fingerprint is None:
        notes.append("the trace predates replay fingerprints: context and prompt cannot be compared")
    request = replay_request(trace)
    caller = Principal(key_id=principal.key_id, hospital_tenant_id=tenant, role=principal.role)
    # No shared answer cache: a replay must retrieve, never return the stored answer.
    cfg = settings.model_copy(update={"redis_url": None})
    async with scoped_engine(
        cfg,
        tenants=[tenant],
        hyperparameters=hp,
        flags=flags or load_flags(settings.flags_file),
        pins={tenant: graph} if graph else None,
        override_seq={tenant: seq} if graph else None,
        costar_version=costar_v,
    ) as engine:
        if costar_v is not None and engine.costar.identity != costar_identity:
            notes.append(
                f"prompt costar {costar_identity} was edited in place since (now {engine.costar.identity})"
            )
        contexts: list[str] = []
        fingerprint_of = engine.fingerprint

        def capture(state: Any) -> TraceFingerprint:
            contexts.append(state.get("context_text", "") or "")
            return fingerprint_of(state)

        engine.fingerprint = capture  # type: ignore[method-assign]
        response = await engine.answer(caller, request)
        stored = engine.observability.response(response.trace_id) or {}
        replayed = (
            TraceFingerprint.model_validate(stored["fingerprint"]) if stored.get("fingerprint") else None
        )
        original = trace.fingerprint
        same_context = same_prompt = None
        if original is not None and original.context_sha256 is None:
            notes.append("the original answer came from the cache or was not grounded: it had no context")
        elif original is not None and replayed is not None:
            same_context = original.context_sha256 == replayed.context_sha256
            if original.prompt_sha256 is not None and original.prompt_args and contexts:
                # The prompt is rebuilt from the original's arguments (its SRE state, hop radius
                # and date) and the replay's context: equal hashes mean the model saw the same prompt.
                rebuilt = prompt_sha256(
                    engine.costar, **original.prompt_args, evidence=contexts[-1], verifier_feedback=""
                )
                same_prompt = rebuilt == original.prompt_sha256
        served = response.provenance.graph_version
        if graph and served and served != trace.versions.graph:
            notes.append(f"graph {trace.versions.graph} could not be pinned: replayed against {served}")
    return ReplayOutcome(
        response=response,
        original=original,
        replayed=replayed,
        same_context=same_context,
        same_prompt=same_prompt,
        pinned={
            "graph_version": trace.versions.graph,
            "costar": costar_identity,
            "config_snapshot": hp.snapshot_id(),
            "as_of": request.as_of.isoformat() if request.as_of else None,
            "retrieval_mode": request.retrieval_mode.value,
        },
        notes=notes,
    )
