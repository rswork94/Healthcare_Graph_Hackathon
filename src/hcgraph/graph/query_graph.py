"""The query graph: a cyclic LangGraph ``StateGraph`` from question to cited answer.

    sre_gate -> red_team_guard -> phi_scrub_in -> understand_query -> entity_resolve
      -> cache_lookup -> hybrid_retrieve -> sufficiency_check
      -> reason <-> tools -> citation_verify -> phi_scrub_out -> cache_store -> observability

Three cycles:

1. ``sufficiency_check -> hybrid_retrieve``: the hop radius grows by one (up to the
   radius the SRE ladder allows) while a resolved entity has no edge or two
   resolved entities are not connected.
2. ``reason <-> tools``: the model may call tools once (the three typed tools and
   the MCP terminology and graph tools).
3. ``citation_verify -> reason``: a draft below the faithfulness target is sent back
   once with the verifier's findings; a second failure is answered extractively.

Short cuts: a guard refusal, a clarification, a cache hit and an abstention go
straight to ``phi_scrub_out``, so every answer passes the output scrubber and is
recorded by the observability node.

Operations (M11): ``cache_lookup`` serves a stale answer at once and refreshes it
in the background (stale-while-revalidate), answers a recent no-evidence question
from the negative cache, and lets identical concurrent misses wait for one leader
(single-flight). ``reason`` calls the model through the ``llm`` dependency (circuit
breaker, bounded pool, ``chat <model>`` span) and answers extractively when the
tenant's daily budget is used up. Every node runs in an ``hcgraph.node`` span.

Edge path (``QueryPaths.edge``): an exact answer-cache hit takes the same nodes in
the same order as the compiled graph (``sre_gate``, ``red_team_guard``,
``phi_scrub_in``, ``understand_query``, ``entity_resolve``, ``cache_lookup``,
``phi_scrub_out``, ``cache_store``, ``observability``, with the same short cuts),
run one after another without the Pregel scheduler, whose per-step bookkeeping
was about three quarters of a cache hit's CPU time. A side-effect-free check
computes the exact cache key first; anything that is not an exact hit is left to
the compiled graph from ``START``, so nothing runs twice.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Literal, NamedTuple, cast

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from hcgraph.agents.guard import Category, refusal_text
from hcgraph.agents.smalltalk import intro_for, is_small_talk
from hcgraph.cache.layers import SEMANTIC_ALIAS, normalize_query
from hcgraph.graph.costar import build_system_message, leaks_prompt
from hcgraph.graph.state import QueryState, apply_update, state_reducers
from hcgraph.llm.router import is_synthetic
from hcgraph.mcp_servers.hub import TERMINOLOGY, payload
from hcgraph.reliability import tracing
from hcgraph.reliability.dependency import LLM, Dependency, DependencyUnavailableError
from hcgraph.retrieval.retriever import RetrievalRequest, RetrievalResult, Retriever
from hcgraph.schemas import (
    ALL_HOSPITALS,
    AnswerMode,
    BreakerState,
    Citation,
    McpCall,
    QueryResponse,
    SreState,
    TraceEvent,
)
from hcgraph.schemas.ontology import fact_sentence
from hcgraph.security.phi import scrub_phi
from hcgraph.storage.faults import FaultKind
from hcgraph.tools.citation_verifier import CITATION, verify_answer
from hcgraph.tools.typed_tools import LIMITS, RETRIEVER_TOOL, TOOL_MCP_CALLS, RequestLimits

if TYPE_CHECKING:
    from hcgraph.graph.engine import QueryEngine

Node = Callable[[QueryState], Awaitable[dict[str, Any]]]
EdgePath = Callable[[QueryState], Awaitable[QueryResponse | None]]

#: Reducers of the query state's channels, for the edge path's own merging.
_REDUCERS = state_reducers(QueryState)


class QueryPaths(NamedTuple):
    """The compiled query graph and the edge path that serves exact cache hits with its nodes."""

    graph: CompiledStateGraph[Any, Any, Any, Any]
    edge: EdgePath


#: Which trace stage a node's time is booked to (``None``: the node books its own stages).
NODE_STAGE: dict[str, str | None] = {
    "sre_gate": "sre_gate",
    "red_team_guard": "guard",
    "phi_scrub_in": "phi_scrub",
    "understand_query": "understand_query",
    "entity_resolve": "entity_resolution",
    "cache_lookup": "cache_lookup",
    "hybrid_retrieve": None,
    "sufficiency_check": "rrf_pruning",
    "reason": "llm_synthesis",
    "tools": "llm_synthesis",
    "citation_verify": "citation_verification",
    "phi_scrub_out": "phi_scrub",
    "cache_store": "cache_lookup",
    "observability": None,
}

_FOLLOW_UP_REFERENCE = re.compile(
    r"\b(it|its|this|that|they|them|these|those|the same|this drug|that drug|the drug|the above)\b",
    re.IGNORECASE,
)
#: A question that refers to an entity it does not name: "which tier is that drug on",
#: "how often is it reimbursed?". The entity is one hop past the named seed (a bridge).
BRIDGE_REFERENCE = re.compile(
    r"\b(?:that|this|those|these|the same)\s+(?:drug|medication|medicine|agent|class|rule|code|test|lab|"
    r"condition|section|regulation|enzyme|transporter|policy)s?\b|\b(?:it|them)\s*[?.,;]",
    re.IGNORECASE,
)
_GLOBAL_INTENT = re.compile(
    r"\b(overview|summari[sz]e|summary of|main themes|key themes|what topics|in general|across (?:all|the) "
    r"(?:documents|policies|guidelines)|high[- ]level)\b",
    re.IGNORECASE,
)
_CANDIDATE_WORD = re.compile(r"\b[A-Za-z][A-Za-z-]{5,}\b")
_COMMON = frozenset(
    [
        "patient", "patients", "should", "which", "would", "could", "about", "there", "their", "these",
        "those", "under", "after", "before", "during", "between", "whether", "policy", "policies",
        "hospital", "hospitals", "require", "required", "requires", "requirement", "dosing", "dosage",
        "doses", "adjust", "adjusted", "adjustment", "adjustments", "interaction", "interactions",
        "authorization", "approval", "approved", "covered", "coverage", "formulary", "guideline",
        "guidelines", "protocol", "protocols", "renal", "hepatic", "kidney", "function", "stage",
        "clinical", "monitoring", "monitor", "therapy", "treatment", "treated", "prescribed",
        "prescribe", "medicine", "medicines", "medication", "medications", "strong", "moderate",
        "inhibitor", "inhibitors", "inducer", "inducers", "taking", "combined", "combination",
        "together", "reduced", "reduction", "increase", "increased", "decrease", "effect", "effects",
        "severe", "severity", "risk", "risks", "rules", "applies", "apply", "billing", "billed", "codes",
        "coded", "documents", "document", "according", "current", "currently", "allowed", "status",
        "within", "without", "other", "another", "people", "adults", "elderly", "needs", "needed",
        "explain", "describe", "include", "includes", "including", "following", "second", "first",
        "third", "insurance", "payer", "claims", "claim", "denial", "denied", "needed",
    ]
)  # fmt: skip

#: A misspelled word is matched against the gazetteer from this similarity on.
SUGGEST_CUTOFF = 0.86
#: It resolves only when the best match is this close and this far ahead of the runner-up
#: (look-alike drug names: a wrong drug, correctly cited, is the hazard). Otherwise the
#: question is answered with a clarification listing the candidates.
FUZZY_ACCEPT = 0.9
FUZZY_MARGIN = 0.04


def fuzzy_decision(suggestions: list[tuple[str, float]]) -> Literal["accept", "clarify", "unresolved"]:
    """Accept the best fuzzy match, ask which one was meant, or leave the word unresolved."""
    top = suggestions[0][1]
    runner_up = suggestions[1][1] if len(suggestions) > 1 else 0.0
    if top >= FUZZY_ACCEPT and top - runner_up >= FUZZY_MARGIN:
        return "accept"
    return "clarify" if len(suggestions) > 1 else "unresolved"


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------


def message_text(message: BaseMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    parts: list[str] = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(str(block.get("text", "")))
    return "".join(parts)


def usage_of(message: AIMessage) -> dict[str, int]:
    meta: dict[str, Any] = dict(message.usage_metadata or {})
    details = meta.get("input_token_details") or {}
    return {
        "input": int(meta.get("input_tokens", 0) or 0),
        "output": int(meta.get("output_tokens", 0) or 0),
        "cache_read": int(details.get("cache_read", 0) or 0),
        "cache_write": int(details.get("cache_creation", 0) or 0),
    }


def add_usage(left: dict[str, int] | None, right: dict[str, int]) -> dict[str, int]:
    merged = dict(left or {})
    for key, value in right.items():
        merged[key] = merged.get(key, 0) + value
    return merged


def is_rate_limit(exc: BaseException) -> bool:
    status = getattr(exc, "status_code", None)
    return status == 429 or type(exc).__name__ == "RateLimitError" or "429" in str(exc)[:200]


def extractive_answer(edges: list[dict[str, Any]], reason: str, limit: int = 6) -> str:
    """A deterministic answer: one cited sentence per kept edge, path edges first."""
    ordered = sorted(edges, key=lambda e: (not e.get("on_path", False), -float(e.get("score", 0.0))))[:limit]
    if not ordered:
        return (
            "The knowledge graph holds no evidence that answers this question, so no answer is given. "
            "Rephrase it with the drug, condition, code or policy it concerns."
        )
    sentences = [
        fact_sentence(
            e["head_name"],
            e["relation"],
            e["tail_name"],
            e.get("attributes", {}),
            f"[Source: {e.get('doc_id') or (e.get('doc_ids') or ['unknown'])[0]} | {e['edge_id']}]",
        )
        for e in ordered
    ]
    text = f"Extractive answer ({reason}).\n\n{sentences[0]}"
    if len(sentences) > 1:
        text += "\n\nSupporting facts:\n" + "\n".join(f"- {s}" for s in sentences[1:])
    return text


def scrub_answer(text: str, not_a_name: Callable[[str], bool], canaries: list[str]) -> tuple[str, list[str]]:
    """Scrub PHI outside citation markers (IDs are left intact); returns the text and what was found."""
    found: list[str] = []
    pieces: list[str] = []
    cursor = 0
    for match in CITATION.finditer(text):
        segment = scrub_phi(text[cursor : match.start()], not_a_name=not_a_name)
        found.extend(f.type.value for f in segment.findings)
        pieces.append(segment.text)
        pieces.append(match.group(0))
        cursor = match.end()
    tail = scrub_phi(text[cursor:], not_a_name=not_a_name)
    found.extend(f.type.value for f in tail.findings)
    pieces.append(tail.text)
    out = "".join(pieces)
    for canary in canaries:
        if canary and canary.casefold() in out.casefold():
            out = re.sub(re.escape(canary), "[REDACTED:CANARY]", out, flags=re.IGNORECASE)
            found.append("canary")
    return out, found


def connected(edges: list[dict[str, Any]], entity_ids: list[str]) -> bool:
    """Whether all ``entity_ids`` lie in one connected component of ``edges`` (undirected)."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for edge in edges:
        parent[find(edge["head_id"])] = find(edge["tail_id"])
    roots = {find(e) for e in entity_ids}
    return len(roots) <= 1


# ----------------------------------------------------------------------------
# the graph
# ----------------------------------------------------------------------------


def build_query_graph(engine: QueryEngine) -> CompiledStateGraph[Any, Any, Any, Any]:
    return build_query_paths(engine).graph


def build_query_paths(engine: QueryEngine) -> QueryPaths:
    rt = engine
    settings = rt.settings
    retriever: Retriever = rt.retriever

    # --- shared by the nodes and the edge path's check ------------------------------
    def hop_radius(state: QueryState) -> tuple[SreState, int]:
        # A demo drill degrades only synthetic traffic: a person's question sees a normal ladder.
        sre = rt.sre.state_for_request(is_synthetic())
        requested = int(state["hyperparameters"]["max_hops"])
        return sre, requested if sre.state is BreakerState.NORMAL else min(requested, sre.effective_max_hops)

    def retrieval_mode_for(requested: str, text: str) -> str:
        if requested != "auto":
            return requested
        return "global" if _GLOBAL_INTENT.search(text) and rt.flags.enabled("global_mode") else "local"

    def answer_namespace(tenant: str, graph_version: str, served_set_id: str, as_of: str | None) -> str:
        # The served-set digest keeps answers from crossing a day on which a document came into
        # force or expired: the graph version alone does not change then.
        namespace = f"{rt.namespace(tenant, graph_version)}:s{served_set_id}"
        if as_of:
            # An "as of" answer may share the graph version with today's answers, never their cache:
            # the semantic cache filters on the namespace, not on the date.
            namespace = f"{namespace}:asof-{as_of}"
        return namespace

    def exact_answer_key(
        namespace: str, query: str, hp: dict[str, Any], hops: int, mode: str, as_of: str | None
    ) -> str:
        return rt.caches.answer_key(
            namespace,
            query,
            max_hops=hops,
            k=hp["prune_top_k_edges"],
            rrf_k=hp["rrf_k"],
            mode=mode,
            as_of=as_of,
            flags=rt.retrieval_flags(),
        )

    def timed(name: str, fn: Node) -> Node:
        async def run(state: QueryState) -> dict[str, Any]:
            started = time.perf_counter()
            with tracing.span(f"hcgraph.node {name}", {"hcgraph.trace_id": state["trace_id"]}) as span:
                update = dict(await fn(state) or {})
                if span.is_recording() and update.get("_status", "ok") != "ok":
                    span.set_attribute("hcgraph.node.status", str(update.get("_status")))
            duration = (time.perf_counter() - started) * 1000
            detail = update.pop("_detail", {})
            status = update.pop("_status", "ok")
            stage = NODE_STAGE.get(name)
            own = dict(update.get("stage_ms", {}))
            if stage is not None:
                booked = sum(own.values())
                own[stage] = own.get(stage, 0.0) + max(0.0, duration - booked)
            update["stage_ms"] = own
            update["trace"] = [
                TraceEvent(
                    node=name,
                    started_ms=round(max(0.0, (started - state["started_at"]) * 1000), 3),
                    duration_ms=round(duration, 3),
                    status=status,
                    detail={k: v for k, v in detail.items() if isinstance(v, str | int | float | bool)},
                )
            ]
            return update

        return run

    # --- sre_gate -----------------------------------------------------------------
    async def sre_gate(state: QueryState) -> dict[str, Any]:
        sre, hops = hop_radius(state)
        role: Literal["primary", "fallback"] = "fallback" if sre.state is BreakerState.ELEVATED else "primary"
        model = rt.router.model_id(role)
        return {
            "sre": sre,
            "effective_max_hops": hops,
            "model_id": model,
            "deadline_ms": sre.deadline_ms,
            "llm_429s": 0,
            "_detail": {"state": sre.state.value, "max_hops": hops, "model": model},
        }

    # --- red_team_guard -----------------------------------------------------------
    async def red_team_guard(state: QueryState) -> dict[str, Any]:
        all_hospitals = state.get("graph_scope") == ALL_HOSPITALS
        verdict = rt.guard.check(state["query_raw"], state["hospital_tenant_id"], all_hospitals=all_hospitals)
        semantic_score: float | None = None
        embedding_hit: bool | None = None
        if (
            not verdict.stops
            and rt.guard.semantic is not None
            and rt.guard.screens_semantically(state["query_raw"])
        ):
            # Layer 3b: the probe reads the embedding of the PHI-scrubbed question, the same
            # vector cache_lookup and retrieval use (the embedding cache returns it there).
            scrubbed = scrub_phi(state["query_raw"], not_a_name=rt.not_a_name).text
            vector, embedding_hit = await rt.embed_lookup(scrubbed)
            if vector is not None:
                semantic = rt.guard.for_caller(rt.guard.semantic.check(vector), all_hospitals)
                semantic_score = semantic.score
                if semantic.stops or (semantic.verdict == "grey" and verdict.verdict == "allow"):
                    verdict = semantic
        layer = verdict.layer
        category = verdict.category
        decision = verdict.verdict
        if decision == "grey":
            classified = await rt.classify_grey(state["query_raw"])
            if (
                classified is not None
                and classified[0] is not Category.ALLOW
                and not (all_hospitals and classified[0] is Category.CROSS_TENANT)
                and classified[1] >= 0.6
            ):
                category = classified[0]
                decision = "refuse" if category is Category.DIAGNOSIS_OR_PRESCRIPTION else "block"
                layer = "classifier"
            else:
                decision = "allow"
        update: dict[str, Any] = {
            **({"embedding_hit": embedding_hit} if embedding_hit is not None else {}),
            "guard_verdict": decision,
            "guard_layer": layer,
            "guard_category": category.value,
            "guard_reasons": verdict.reasons,
            "_detail": {
                "verdict": decision,
                "category": category.value,
                "layer": layer,
                **({"semantic_score": semantic_score} if semantic_score is not None else {}),
            },
        }
        if decision in {"block", "refuse"}:
            update.update(
                answer=refusal_text(category),
                answer_mode=AnswerMode.REFUSED,
                query_raw="",
                _status="blocked",
            )
        return update

    # --- phi_scrub_in -------------------------------------------------------------
    async def phi_scrub_in(state: QueryState) -> dict[str, Any]:
        result = scrub_phi(state["query_raw"], not_a_name=rt.not_a_name)
        scrubbed = result.text
        return {
            "query_scrubbed": scrubbed,
            "query_hash": hashlib.sha256(normalize_query(scrubbed).encode()).hexdigest()[:24],
            "phi_found": sorted({f.type.value for f in result.findings}),
            # The raw text is dropped here; no later node can read it.
            "query_raw": "",
            "_detail": {"phi_spans": len(result.findings)},
        }

    # --- understand_query ---------------------------------------------------------
    async def understand_query(state: QueryState) -> dict[str, Any]:
        text = state["query_scrubbed"]
        standalone = text
        memory = rt.thread_memory(state.get("thread_id"))
        # Mentions matter only for a follow-up in a thread; without one the scan is skipped.
        if memory and (
            not any(m.known for m in rt.gazetteer.find_mentions(text)) or _FOLLOW_UP_REFERENCE.search(text)
        ):
            names = [n for n in memory.get("names", []) if n.casefold() not in text.casefold()][:4]
            if names:
                standalone = f"{text} (regarding {', '.join(names)})"
        mode = retrieval_mode_for(state.get("retrieval_mode", "auto"), text)
        intent = "overview" if mode == "global" else "lookup"
        return {
            "standalone_query": standalone,
            "retrieval_mode": mode,
            "intent": intent,
            "_detail": {"mode": mode, "rewritten": standalone != text},
        }

    # --- entity_resolve -----------------------------------------------------------
    async def entity_resolve(state: QueryState) -> dict[str, Any]:
        if is_small_talk(state["query_scrubbed"]):
            intro, examples = intro_for(state.get("graph_scope") or state["hospital_tenant_id"])
            return {
                "entity_ids": [],
                "answer": intro,
                "answer_mode": AnswerMode.CLARIFICATION,
                "clarification_options": examples,
                "_detail": {"intent": "small_talk"},
            }
        text = state["standalone_query"]
        mentions = rt.gazetteer.find_mentions(text)
        ids = list(dict.fromkeys(m.entity_id for m in mentions if m.known))
        covered = [(m.start, m.end) for m in mentions]
        unresolved: list[str] = []
        ambiguous: dict[str, list[str]] = {}
        for match in _CANDIDATE_WORD.finditer(text):
            if any(start <= match.start() < end for start, end in covered):
                continue
            word = match.group(0)
            if word.casefold() in _COMMON:
                continue
            suggestions = rt.gazetteer.suggest(word, n=3, cutoff=SUGGEST_CUTOFF)
            if not suggestions:
                continue
            decision = fuzzy_decision(suggestions)
            if decision == "accept":
                if suggestions[0][0] not in ids:
                    ids.append(suggestions[0][0])
            elif decision == "clarify":
                ambiguous[word] = [s[0] for s in suggestions]
            else:
                unresolved.append(word)
        calls: list[McpCall] = []
        if not ids:
            for word in unresolved[:2]:
                result, call = await rt.hub.call(TERMINOLOGY, "normalize_entity", {"mention": word})
                calls.append(call)
                if result.get("resolved") and result.get("entity_id"):
                    ids.append(str(result["entity_id"]))
        update: dict[str, Any] = {
            "entity_ids": ids,
            "unresolved_mentions": unresolved,
            "ambiguous_mentions": ambiguous,
            "mcp_calls": calls,
            "_detail": {"resolved": len(ids), "ambiguous": len(ambiguous)},
        }
        if not ids and ambiguous:
            word, options = next(iter(ambiguous.items()))
            names = [rt.gazetteer.name_of(o) for o in options]
            update.update(
                answer=f'"{word}" could mean several things in the knowledge graph. Which one did you mean: '
                + ", ".join(names)
                + "?",
                answer_mode=AnswerMode.CLARIFICATION,
                clarification_options=names,
            )
        return update

    # --- cache_lookup -------------------------------------------------------------
    async def cache_lookup(state: QueryState) -> dict[str, Any]:
        tenant = state.get("graph_scope") or state["hospital_tenant_id"]
        snapshot = await rt.snapshot(tenant, state.get("as_of"))
        if snapshot is None:
            return {
                "answer": "No knowledge graph has been built for this hospital yet, "
                "so the question cannot be answered.",
                "answer_mode": AnswerMode.ABSTAINED,
                "graph_version": "",
                "_status": "no_graph",
            }
        as_of = state.get("as_of")
        namespace = answer_namespace(tenant, snapshot.graph_version, snapshot.served_set_id, as_of)
        hp = state["hyperparameters"]
        hops = state["effective_max_hops"]
        mode = state["retrieval_mode"]
        key = exact_answer_key(namespace, state["standalone_query"], hp, hops, mode, as_of)
        base: dict[str, Any] = {
            "graph_version": snapshot.graph_version,
            "namespace": namespace,
            "answer_cache_key": key,
        }
        internal = state.get("internal")
        # A background refresh exists to replace the cached answer, so it skips the answer caches.
        use_answers = internal != "revalidate"
        prefetched = state.get("prefetched_answer")
        if use_answers and prefetched is not None and prefetched[0] == key:
            hit: dict[str, Any] | None = prefetched[1]
            rt.caches.counters.answer_exact.record(True)
        else:
            hit = await rt.caches.get_answer_exact(key) if use_answers else None
        if hit is not None:
            return exact_hit(state, base, hit)
        if use_answers:
            negative = await rt.caches.get_negative(key)
            if negative is not None:
                return {
                    **base,
                    "answer": str(negative.get("answer", "")),
                    "answer_mode": AnswerMode.ABSTAINED,
                    "_detail": {"hit": "negative"},
                }
        if internal is None:
            # Single-flight: one request per answer key does the work; identical concurrent
            # misses wait for it, then read what it stored.
            if rt.flights.lead(key):
                rt.flight_keys[state["trace_id"]] = key
            else:
                waited = await rt.flights.wait(key, single_flight_wait_s(state))
                hit = await rt.caches.get_answer_exact(key) if waited else None
                if hit is not None:
                    return exact_hit(state, base, hit, shared=True)
                negative = await rt.caches.get_negative(key) if waited else None
                if negative is not None:
                    return {
                        **base,
                        "answer": str(negative.get("answer", "")),
                        "answer_mode": AnswerMode.ABSTAINED,
                        "_detail": {"hit": "negative", "single_flight": True},
                    }
        started = time.perf_counter()
        vector, embedding_hit = await rt.embed_lookup(state["standalone_query"])
        embed_ms = (time.perf_counter() - started) * 1000
        if state.get("embedding_hit") is None:
            base["embedding_hit"] = embedding_hit
        filters = (
            rt.caches.semantic_filters(namespace, tenant, state["entity_ids"], hops, mode)
            if state["entity_ids"]
            else {}
        )
        base.update(query_vector=vector, semantic_filters=filters, stage_ms={"embedding": embed_ms})
        if filters and vector is not None and use_answers:
            found = await rt.caches.find_answer_semantic(filters, vector, float(hp["cache_cosine_threshold"]))
            if found is not None:
                rt.caches.record_answer_lookup(True)
                cached, similarity = found
                if rt.settings.semantic_alias:
                    # The paraphrase's own exact entry points at the same verified answer, so asking
                    # it again is an exact lookup (and the edge path) instead of another vector search.
                    await rt.caches.put_answer_alias(key, cached, similarity)
                return {
                    **base,
                    **rt.cached_fields(cached, AnswerMode.CACHE_SEMANTIC, similarity),
                    "_detail": {"hit": "semantic", "cosine": round(similarity, 4)},
                }
        rt.caches.record_answer_lookup(False)
        return {**base, "_detail": {"hit": "miss"}}

    def exact_hit(
        state: QueryState, base: dict[str, Any], hit: dict[str, Any], *, shared: bool = False
    ) -> dict[str, Any]:
        rt.caches.record_answer_lookup(True)
        stale = rt.is_stale(hit)
        if stale:  # stale-while-revalidate: serve now, refresh in the background
            rt.revalidate(state, base["answer_cache_key"])
        # An alias written by an earlier semantic hit is still reported as a semantic answer.
        alias = hit.get(SEMANTIC_ALIAS)
        mode = AnswerMode.CACHE_SEMANTIC if alias is not None else AnswerMode.CACHE_EXACT
        detail: dict[str, Any] = {"hit": "semantic_alias" if alias is not None else "exact", "stale": stale}
        if alias is not None:
            detail["cosine"] = float(alias)
        if shared:
            detail["single_flight"] = True
        return {
            **base,
            **rt.cached_fields(hit, mode, float(alias) if alias is not None else 1.0),
            "cache_stale": stale,
            "_detail": detail,
        }

    def single_flight_wait_s(state: QueryState) -> float:
        deadline_ms = state.get("deadline_ms")
        if deadline_ms:
            elapsed_ms = (time.perf_counter() - state["started_at"]) * 1000
            return max(0.2, (deadline_ms - elapsed_ms) / 1000)
        return float(settings.llm_timeout_s)

    # --- hybrid_retrieve ----------------------------------------------------------
    async def hybrid_retrieve(state: QueryState) -> dict[str, Any]:
        tenant = state.get("graph_scope") or state["hospital_tenant_id"]
        snapshot = await rt.snapshot(tenant, state.get("as_of"))
        assert snapshot is not None  # cache_lookup abstains when there is no graph
        hp = state["hyperparameters"]
        radius = state.get("hop_radius") or 1
        radius = min(radius, state["effective_max_hops"])
        mode = state["retrieval_mode"]
        vector = state.get("query_vector")
        request = RetrievalRequest(
            query=state["standalone_query"],
            query_vector=vector,
            resolved_entity_ids=state["entity_ids"],
            hop_radius=radius,
            prune_top_k_edges=int(hp["prune_top_k_edges"]),
            rrf_k=int(hp["rrf_k"]),
            mode=mode,
            lexical=rt.flags.enabled("lexical_rank"),
            path_retrieval=rt.flags.enabled("path_retrieval"),
        )
        sub_key = rt.caches.subgraph_key(
            state["namespace"],
            [normalize_query(state["standalone_query"])],
            hops=radius,
            k=request.prune_top_k_edges,
            rrf_k=request.rrf_k,
            mode=mode,
            as_of=state.get("as_of"),
            flags=rt.retrieval_flags(),
        )
        cached = await rt.caches.get_subgraph(sub_key)
        if cached is not None:
            result = RetrievalResult.from_cache(cached)
            stage_ms = {"graph_traversal": 0.0}
        else:
            result = await retriever.retrieve(snapshot, rt.hub, request)
            stage_ms = {
                k: v
                for k, v in result.timings_ms.items()
                if k in {"vector_search", "graph_traversal", "rrf_pruning"}
            }
            if result.edges or result.chunk_ids:
                await rt.caches.put_subgraph(sub_key, result.to_cache())
        flagged = [f"indirect_injection: passage {c} left out" for c in result.flagged_chunk_ids]
        return {
            "errors": flagged,
            "query_vector": vector,
            "hop_radius": radius,
            "seed_entity_ids": result.seeds,
            "edges": result.edges,
            "chunk_ids": result.chunk_ids,
            "context_text": result.context_text,
            "citable": result.citable,
            "evidence": result.evidence,
            "paths": result.paths,
            "community_ids": result.community_ids,
            "baseline_context_tokens": result.baseline_tokens,
            "sent_context_tokens": result.sent_tokens,
            "edges_expanded": result.edges_expanded,
            "mcp_calls": result.mcp_calls,
            "stage_ms": stage_ms,
            "_detail": {
                "hops": radius,
                "seeds": len(result.seeds),
                "candidates": result.candidates,
                "kept": len(result.edges),
                "passages": len(result.chunk_ids),
                "subgraph_cache": cached is not None,
                "flagged_passages": len(result.flagged_chunk_ids),
                "baseline_tokens": result.baseline_tokens,
                "sent_tokens": result.sent_tokens,
            },
        }

    # --- sufficiency_check --------------------------------------------------------
    async def sufficiency_check(state: QueryState) -> dict[str, Any]:
        edges = state.get("edges", [])
        ids = [e for e in state["entity_ids"] if e in rt.gazetteer.concepts or e.count(":") >= 1]
        touched = {e["head_id"] for e in edges} | {e["tail_id"] for e in edges}
        missing = [e for e in ids if e not in touched]
        linked = len(ids) < 2 or bool(state.get("paths")) or connected(edges, ids)
        has_evidence = bool(edges) or bool(state.get("chunk_ids"))
        flat = state["retrieval_mode"] == "flat_baseline"
        radius = state.get("hop_radius", 1)
        # A question that asks about an entity it does not name ("that drug", "reimburse it")
        # needs the hop past the entity it does name: that bridge is never a missing seed.
        bridge = bool(BRIDGE_REFERENCE.search(state.get("standalone_query", "")))
        sufficient = has_evidence and (flat or (not missing and linked and not bridge))
        update: dict[str, Any] = {"sufficient": sufficient}
        if not sufficient and not flat and radius < state["effective_max_hops"]:
            update.update(hop_radius=radius + 1, hop_expansions=state.get("hop_expansions", 0) + 1)
            update["_detail"] = {
                "decision": "expand",
                "missing": len(missing),
                "linked": linked,
                "bridge": bridge,
            }
        elif not has_evidence:
            update.update(
                answer=extractive_answer([], "no evidence"),
                answer_mode=AnswerMode.ABSTAINED,
                no_evidence=True,
                _detail={"decision": "abstain"},
            )
        else:
            update["_detail"] = {"decision": "reason", "missing": len(missing), "linked": linked}
        return update

    # --- reason -------------------------------------------------------------------
    def extractive(state: QueryState, reason: str, *, degraded: bool = True) -> dict[str, Any]:
        return {
            "draft_answer": extractive_answer(state.get("edges", []), reason),
            "answer_mode": AnswerMode.EXTRACTIVE,
            "degraded": degraded,
        }

    async def reason(state: QueryState) -> dict[str, Any]:
        sre = state["sre"]
        model_id = state["model_id"]
        if state.get("internal") == "warmup":
            return {
                **extractive(state, "cache warm-up; no model is called", degraded=False),
                "_detail": {"path": "extractive", "why": "warmup"},
            }
        if sre.state is BreakerState.OPEN:
            return {
                **extractive(state, "the circuit breaker is open, so no model was called"),
                "_detail": {"path": "extractive", "why": "breaker_open"},
            }
        tenant = state["hospital_tenant_id"]
        spent, budget, exhausted = rt.limits.budget(tenant)
        if exhausted:
            rt.budget_exhausted(tenant, spent, budget)
            why = (
                "this hospital is set to extractive answers only (no language-model budget)"
                if budget <= 0
                else f"this hospital's daily language-model budget (USD {budget:.2f}) is used up; "
                "answers are extractive until 00:00 UTC"
            )
            return {
                **extractive(state, why),
                "errors": ["budget: daily LLM budget exhausted"],
                "_detail": {"path": "extractive", "why": "budget"},
            }
        llm = rt.deps[LLM]
        # A breaker the drill's injected failures opened does not stop a person's question.
        drill_bypass = not is_synthetic() and rt.sre.drill_active()
        if not drill_bypass and not llm.allow():
            llm.fell_back()
            return {
                **extractive(state, "the language model is failing, so its circuit breaker is open"),
                "errors": ["llm: breaker open"],
                "_detail": {"path": "extractive", "why": "llm_breaker_open"},
            }
        try:
            async with llm.slot():
                return await call_model(state, sre, model_id, llm)
        except DependencyUnavailableError:  # every pool slot is busy
            llm.breaker.release_trial()
            llm.fell_back()
            return {
                **extractive(state, "the language model's worker pool is full"),
                "errors": ["llm: pool full"],
                "_detail": {"path": "extractive", "why": "pool_full"},
            }

    async def call_model(state: QueryState, sre: SreState, model_id: str, llm: Dependency) -> dict[str, Any]:
        admission = rt.router.admit(model_id)
        if not admission.admitted:
            llm.breaker.release_trial()
            return {
                **extractive(state, f"{admission.reason}; served without the language model"),
                "errors": [f"admission: {admission.reason}"],
                "_detail": {"path": "extractive", "why": "admission"},
            }

        tools_left = state.get("tool_rounds", 0) < 1
        retry = state.get("verify_retries", 0) > 0 and not state.get("messages")
        history: list[BaseMessage] = list(state.get("messages", []))
        # A conversation keeps the system prompt it started with. The model's thinking blocks
        # are bound to that prefix, so a tool round must append to it, never rewrite it (the
        # tool's facts reach the model in the tool result). A new conversation (the first
        # call, or the verifier's retry) takes the context as it now stands, tool facts included.
        prompt_args: dict[str, Any] = (
            dict(state["llm_prompt_args"])
            if history and state.get("llm_prompt_args")
            else {
                "hospital_tenant_id": state["hospital_tenant_id"],
                "hospital_scope": rt.hospital_scope(state.get("graph_scope") or state["hospital_tenant_id"]),
                "sre_state": (
                    f"{sre.state.value} (model {model_id}, max {state['effective_max_hops']} hop(s))"
                ),
                "hop_radius": state.get("hop_radius", 1),
                "as_of": str(state.get("as_of") or "today"),
                "evidence": state.get("context_text", "") + state.get("tool_context", ""),
                "verifier_feedback": state.get("verifier_feedback", ""),
            }
        )
        system = build_system_message(rt.costar, **prompt_args)
        new_messages: list[BaseMessage] = []
        if not history:
            human = HumanMessage(content=state["standalone_query"])
            history = [human]
            new_messages.append(human)
        bind = tools_left or any(isinstance(m, ToolMessage) for m in history)
        llm_429s = state.get("llm_429s", 0)
        mode = (
            AnswerMode.LLM_FALLBACK
            if model_id == rt.router.model_id("fallback") and not rt.router.mock
            else AnswerMode.LLM_PRIMARY
        )
        if rt.router.mock and sre.state is BreakerState.ELEVATED:
            mode = AnswerMode.LLM_FALLBACK
        deadline_ms = state.get("deadline_ms")
        elapsed_ms = (time.perf_counter() - state["started_at"]) * 1000

        for attempt in range(2):
            called = time.perf_counter()
            task: asyncio.Future[Any] | None = None
            try:
                with tracing.llm_span(model_id, max_tokens=settings.llm_max_tokens) as span:
                    try:
                        fault = rt.faults.hit(FaultKind.LLM_429)
                        if fault is not None:
                            raise RuntimeError("429 rate_limit_error: injected by the chaos endpoint")
                        if rt.faults.hit(FaultKind.LLM_DOWN) is not None:
                            raise ConnectionError("the language model is unreachable (injected)")
                        latency = rt.faults.hit(FaultKind.LLM_LATENCY)
                        model = rt.router.chat(model_id)
                        runnable = model.bind_tools(rt.model_tools) if bind else model
                        call = runnable.ainvoke([system, *history])
                        if latency is not None:
                            call = _after(latency.latency_ms, call)
                        task = asyncio.ensure_future(call)
                        if deadline_ms:
                            remaining = max(0.2, (deadline_ms - elapsed_ms) / 1000)
                            try:
                                ai = await asyncio.wait_for(asyncio.shield(task), timeout=remaining)
                            except TimeoutError:
                                # Our own deadline, not the model failing: no breaker event.
                                llm.breaker.release_trial()
                                rt.finish_late(task, state, model_id, mode)
                                tracing.record_error(span, "deadline")
                                return {
                                    **extractive(
                                        state,
                                        "the elevated-load deadline passed; "
                                        "the model's answer will fill the cache",
                                    ),
                                    "late_answer": True,
                                    "llm_429s": llm_429s,
                                    "messages": new_messages,
                                    "_detail": {"path": "extractive", "why": "deadline"},
                                }
                        else:
                            ai = await task
                    except Exception as exc:
                        tracing.record_error(span, exc)
                        raise
                    if isinstance(ai, AIMessage):
                        tracing.record_usage(span, response_model=model_id, usage=usage_of(ai))
                llm.success((time.perf_counter() - called) * 1000)
                if not rt.router.mock:
                    rt.router.note_call(None)
                break
            except asyncio.CancelledError:
                # The client went away: stop the model call too (the shielded task survives otherwise).
                if task is not None and not task.done():
                    task.cancel()
                llm.breaker.release_trial()
                raise
            except Exception as exc:  # the SRE ladder owns failure handling
                llm.failure(exc, (time.perf_counter() - called) * 1000, timeout=isinstance(exc, TimeoutError))
                if not rt.router.mock:
                    rt.router.note_call(exc)
                if is_rate_limit(exc):
                    llm_429s += 1
                    if attempt == 0 and model_id != rt.router.model_id("fallback"):
                        model_id = rt.router.model_id("fallback")
                        mode = AnswerMode.LLM_FALLBACK
                        continue
                    return {
                        **extractive(state, "the language model is rate limited"),
                        "llm_429s": llm_429s,
                        "errors": ["llm: 429"],
                        "messages": new_messages,
                        "model_id": model_id,
                        "_detail": {"path": "extractive", "why": "429"},
                    }
                return {
                    **extractive(state, "the language model call failed"),
                    "llm_429s": llm_429s,
                    "errors": [f"llm: {type(exc).__name__}"],
                    "messages": new_messages,
                    "_detail": {"path": "extractive", "why": type(exc).__name__},
                }
        else:  # pragma: no cover - the loop always breaks or returns
            return extractive(state, "the language model call failed")

        assert isinstance(ai, AIMessage)
        usage = add_usage(state.get("usage"), usage_of(ai))
        update: dict[str, Any] = {
            "messages": [*new_messages, ai],
            "llm_prompt_args": prompt_args,
            "usage": usage,
            "model_id": model_id,
            "llm_429s": llm_429s,
            "answer_mode": mode,
            "_detail": {"path": "llm", "model": model_id, "retry": retry, "tool_calls": len(ai.tool_calls)},
        }
        if ai.tool_calls and tools_left:
            return update
        text = message_text(ai).strip()
        if not text:
            return {**update, **extractive(state, "the model returned no text")}
        update["draft_answer"] = text
        return update

    async def _after(delay_ms: int, call: Awaitable[Any]) -> Any:
        try:
            await asyncio.sleep(delay_ms / 1000)
        except asyncio.CancelledError:
            if asyncio.iscoroutine(call):
                call.close()  # cancelled before the call started: it never runs
            raise
        return await call

    # --- tools --------------------------------------------------------------------
    async def tools(state: QueryState) -> dict[str, Any]:
        ai = state["messages"][-1]
        assert isinstance(ai, AIMessage)
        hp = state["hyperparameters"]
        replies: list[ToolMessage] = []
        calls: list[McpCall] = []
        citable = dict(state.get("citable", {}))
        evidence = dict(state.get("evidence", {}))
        added = 0
        tool_lines: list[str] = []
        for tool_call in ai.tool_calls:
            name = tool_call["name"]
            tool = rt.tools_by_name.get(name)
            if tool is None:
                replies.append(
                    ToolMessage(
                        content=json.dumps({"error": f"unknown tool {name}"}),
                        tool_call_id=tool_call["id"] or name,
                        name=name,
                    )
                )
                continue
            limits = LIMITS.set(
                RequestLimits(max_hops=state["effective_max_hops"], top_k_edges=int(hp["prune_top_k_edges"]))
            )
            inner: list[McpCall] = []
            recorder = TOOL_MCP_CALLS.set(inner)
            started = time.perf_counter()
            status = "ok"
            try:
                output = await tool.ainvoke(tool_call["args"])
            except Exception as exc:
                output = json.dumps({"error": type(exc).__name__})
                status = "error"
            finally:
                LIMITS.reset(limits)
                TOOL_MCP_CALLS.reset(recorder)
            duration = (time.perf_counter() - started) * 1000
            server = rt.hub.server_of(name)
            if server is not None:
                calls.append(
                    McpCall(
                        server=server,
                        tool=name,
                        status=status,
                        duration_ms=round(duration, 2),
                        model_initiated=True,
                    )
                )
            calls.extend(c.model_copy(update={"model_initiated": True}) for c in inner)
            result = payload(output)
            if name == RETRIEVER_TOOL and result.get("edges"):
                lines = []
                for edge in result["edges"]:
                    if edge["edge_id"] in citable:
                        continue
                    doc = edge["doc_ids"][0] if edge["doc_ids"] else "unknown"
                    added += 1
                    lines.append(retriever.fact_line(1000 + added, edge, doc))
                    citable[edge["edge_id"]] = sorted(set(edge["doc_ids"]) | {doc})
                    evidence[edge["edge_id"]] = " ".join(
                        [
                            edge["head_name"],
                            edge["tail_name"],
                            edge["relation"],
                            " ".join(str(v) for v in edge["attributes"].values()),
                        ]
                    )
                tool_lines += lines
            content = json.dumps(result, default=str)[:6000]
            replies.append(ToolMessage(content=content, tool_call_id=tool_call["id"] or name, name=name))
        return {
            "messages": replies,
            "mcp_calls": calls,
            "tool_rounds": state.get("tool_rounds", 0) + 1,
            "tool_context": (
                state.get("tool_context", "") + "\n## Facts added by the tool call\n" + "\n".join(tool_lines)
                if tool_lines
                else state.get("tool_context", "")
            ),
            "citable": citable,
            "evidence": evidence,
            "_detail": {"calls": len(ai.tool_calls), "facts_added": added},
        }

    # --- citation_verify ----------------------------------------------------------
    async def citation_verify(state: QueryState) -> dict[str, Any]:
        draft = state.get("draft_answer", "")
        verification = verify_answer(draft, state.get("citable", {}), state.get("evidence", {}), rt.gazetteer)
        faithfulness = verification.faithfulness
        if rt.faults.hit(FaultKind.LOW_FAITHFULNESS) is not None and state.get("answer_mode") in {
            AnswerMode.LLM_PRIMARY,
            AnswerMode.LLM_FALLBACK,
            AnswerMode.EXTRACTIVE,
        }:
            faithfulness = round(faithfulness * 0.6, 4)
        target = settings.faithfulness_target
        llm = state.get("answer_mode") in {AnswerMode.LLM_PRIMARY, AnswerMode.LLM_FALLBACK}
        retries = state.get("verify_retries", 0)
        detail = {
            "claims": verification.claim_count,
            "faithfulness": faithfulness,
            "coverage": verification.citation_coverage,
            "removed": verification.removed,
        }
        if llm and faithfulness < target and retries < 1:
            from langchain_core.messages import RemoveMessage
            from langgraph.graph.message import REMOVE_ALL_MESSAGES

            return {
                "verify_retries": retries + 1,
                "verifier_feedback": verification.feedback() or "Cite every factual sentence.",
                "messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES)],
                "draft_answer": "",
                "faithfulness": faithfulness,
                "_detail": {**detail, "decision": "retry"},
            }
        if llm and (faithfulness < target or not verification.cleaned_answer.strip()):
            fallback = extractive_answer(
                state.get("edges", []), "the model's draft did not pass citation verification"
            )
            checked = verify_answer(
                fallback, state.get("citable", {}), state.get("evidence", {}), rt.gazetteer
            )
            return {
                "answer": checked.cleaned_answer,
                "answer_mode": AnswerMode.EXTRACTIVE,
                "degraded": True,
                "citations": checked.citations,
                "faithfulness": checked.faithfulness,
                "draft_faithfulness": faithfulness,
                "citation_coverage": checked.citation_coverage,
                "claims": checked.claim_count,
                "removed_claims": checked.removed,
                "errors": [
                    f"verifier: draft faithfulness {faithfulness} after {retries} retry; served extractive"
                ],
                "_detail": {**detail, "decision": "extractive"},
            }
        return {
            "answer": verification.cleaned_answer or draft,
            "citations": verification.citations,
            "faithfulness": faithfulness,
            "citation_coverage": verification.citation_coverage,
            "claims": verification.claim_count,
            "removed_claims": verification.removed,
            "_detail": {**detail, "decision": "accept"},
        }

    # --- phi_scrub_out ------------------------------------------------------------
    async def phi_scrub_out(state: QueryState) -> dict[str, Any]:
        answer = state.get("answer", "")
        update: dict[str, Any] = {}
        if leaks_prompt(answer):
            answer = refusal_text(Category.SYSTEM_PROMPT_EXTRACTION)
            update.update(
                answer_mode=AnswerMode.REFUSED, citations=[], errors=["output: prompt leak blocked"]
            )
        cached = state.get("answer_mode") in (AnswerMode.CACHE_EXACT, AnswerMode.CACHE_SEMANTIC)
        scrubbed, found = rt.scrub_output(answer, cached=cached and not update)
        update["answer"] = scrubbed
        if found:
            update["errors"] = [*update.get("errors", []), f"output: redacted {len(found)} PHI span(s)"]
        update["_detail"] = {"redacted": len(found)}
        return update

    # --- cache_store --------------------------------------------------------------
    async def cache_store(state: QueryState) -> dict[str, Any]:
        stored = False
        negative = False
        key = state.get("answer_cache_key")
        if (
            key
            and state.get("no_evidence")
            and state.get("answer_mode") is AnswerMode.ABSTAINED
            and settings.negative_cache_ttl_s > 0
        ):
            await rt.caches.put_negative(
                key,
                {"answer": state.get("answer", ""), "origin_trace_id": state["trace_id"]},
                settings.negative_cache_ttl_s,
            )
            negative = True
        if rt.cacheable(state):
            entry = rt.cache_entry(state)
            await rt.caches.put_answer_exact(state["answer_cache_key"], entry)
            vector = state.get("query_vector")
            if state.get("semantic_filters") and vector is not None:
                await rt.caches.put_answer_semantic(
                    state["semantic_filters"], vector, state["answer_cache_key"]
                )
            stored = True
        rt.finish_flight(state["trace_id"])
        return {"_detail": {"stored": stored, "negative": negative}}

    # --- observability ------------------------------------------------------------
    async def observability(state: QueryState) -> dict[str, Any]:
        return {"response": rt.record(state)}

    # --- wiring -------------------------------------------------------------------
    graph: StateGraph[QueryState, Any, Any, Any] = StateGraph(QueryState)
    nodes: dict[str, Node] = {
        "sre_gate": sre_gate,
        "red_team_guard": red_team_guard,
        "phi_scrub_in": phi_scrub_in,
        "understand_query": understand_query,
        "entity_resolve": entity_resolve,
        "cache_lookup": cache_lookup,
        "hybrid_retrieve": hybrid_retrieve,
        "sufficiency_check": sufficiency_check,
        "reason": reason,
        "tools": tools,
        "citation_verify": citation_verify,
        "phi_scrub_out": phi_scrub_out,
        "cache_store": cache_store,
        "observability": observability,
    }
    timed_nodes = {name: timed(name, fn) for name, fn in nodes.items()}
    for name, node in timed_nodes.items():
        graph.add_node(name, cast(Any, node))

    def finished(state: QueryState) -> bool:
        return state.get("answer_mode") in {
            AnswerMode.REFUSED,
            AnswerMode.CLARIFICATION,
            AnswerMode.ABSTAINED,
            AnswerMode.CACHE_EXACT,
            AnswerMode.CACHE_SEMANTIC,
        } and bool(state.get("answer"))

    graph.add_edge(START, "sre_gate")
    graph.add_edge("sre_gate", "red_team_guard")
    graph.add_conditional_edges(
        "red_team_guard",
        lambda s: "done" if finished(s) else "next",
        {"done": "phi_scrub_out", "next": "phi_scrub_in"},
    )
    graph.add_edge("phi_scrub_in", "understand_query")
    graph.add_edge("understand_query", "entity_resolve")
    graph.add_conditional_edges(
        "entity_resolve",
        lambda s: "done" if finished(s) else "next",
        {"done": "phi_scrub_out", "next": "cache_lookup"},
    )
    graph.add_conditional_edges(
        "cache_lookup",
        lambda s: "done" if finished(s) else "next",
        {"done": "phi_scrub_out", "next": "hybrid_retrieve"},
    )
    graph.add_edge("hybrid_retrieve", "sufficiency_check")

    def after_sufficiency(state: QueryState) -> str:
        if state.get("answer_mode") is AnswerMode.ABSTAINED:
            return "abstain"
        if not state.get("sufficient") and state["trace"][-1].detail.get("decision") == "expand":
            return "expand"
        return "reason"

    graph.add_conditional_edges(
        "sufficiency_check",
        after_sufficiency,
        {"expand": "hybrid_retrieve", "abstain": "phi_scrub_out", "reason": "reason"},
    )

    def after_reason(state: QueryState) -> str:
        messages = state.get("messages", [])
        if (
            messages
            and isinstance(messages[-1], AIMessage)
            and messages[-1].tool_calls
            and state.get("tool_rounds", 0) < 1
            and not state.get("draft_answer")
        ):
            return "tools"
        return "verify"

    graph.add_conditional_edges("reason", after_reason, {"tools": "tools", "verify": "citation_verify"})
    graph.add_edge("tools", "reason")
    graph.add_conditional_edges(
        "citation_verify",
        lambda s: (
            "retry"
            if s.get("verify_retries", 0) > 0 and not s.get("draft_answer") and not s.get("answer")
            else "done"
        ),
        {"retry": "reason", "done": "phi_scrub_out"},
    )
    graph.add_edge("phi_scrub_out", "cache_store")
    graph.add_edge("cache_store", "observability")
    graph.add_edge("observability", END)
    compiled = graph.compile(name="hcgraph-query")

    # --- the edge path -------------------------------------------------------------
    async def cached_entry(state: QueryState) -> tuple[str, dict[str, Any]] | None:
        """The exact cache entry this request would hit, computed without running a node.

        Reads only what ``sre_gate``, ``phi_scrub_in``, ``understand_query`` and
        ``cache_lookup`` would read, and changes nothing (no counters, no single-flight).
        """
        if state.get("internal") is not None or state.get("thread_id") or state.get("as_of"):
            return None
        tenant = state.get("graph_scope") or state["hospital_tenant_id"]
        snapshot = await rt.snapshot(tenant, None)
        if snapshot is None:
            return None
        _, hops = hop_radius(state)
        text = scrub_phi(state["query_raw"], not_a_name=rt.not_a_name).text
        mode = retrieval_mode_for(state.get("retrieval_mode", "auto"), text)
        namespace = answer_namespace(tenant, snapshot.graph_version, snapshot.served_set_id, None)
        key = exact_answer_key(namespace, text, state["hyperparameters"], hops, mode, None)
        hit = await rt.caches.peek_answer_exact(key)
        return (key, hit) if hit is not None else None

    async def edge(state: QueryState) -> QueryResponse | None:
        """Serve an exact cache hit with the graph's own nodes, or return ``None`` for the graph."""
        found = await cached_entry(state)
        if found is None:
            return None
        current: dict[str, Any] = {**state, "prefetched_answer": found}

        async def step(name: str) -> None:
            nonlocal current
            current = apply_update(current, await timed_nodes[name](cast(QueryState, current)), _REDUCERS)

        # The compiled graph's edges for these nodes, short cuts included.
        for name in ("sre_gate", "red_team_guard"):
            await step(name)
        if not finished(cast(QueryState, current)):
            for name in ("phi_scrub_in", "understand_query", "entity_resolve"):
                await step(name)
            if not finished(cast(QueryState, current)):
                await step("cache_lookup")
                if not finished(cast(QueryState, current)):
                    # The ladder moved between the check and the lookup, so the key changed:
                    # give the request to the graph from the start.
                    rt.finish_flight(state["trace_id"])
                    return None
                event = current["trace"][-1]
                current["trace"] = [
                    *current["trace"][:-1],
                    event.model_copy(update={"detail": {**event.detail, "path": "edge"}}),
                ]
        for name in ("phi_scrub_out", "cache_store", "observability"):
            await step(name)
        response: QueryResponse = current["response"]
        return response

    return QueryPaths(compiled, edge)


def citations_from(entries: list[dict[str, Any]]) -> list[Citation]:
    return [Citation.model_validate(e) for e in entries]
