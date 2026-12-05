"""The three typed tools the reasoning model is given, with the signatures the case study fixes:

- ``phi_redaction_scrubber(text)``
- ``multi_hop_subgraph_retriever(seed_entities, max_hops)``
- ``citation_verifier(claim, subgraph_context)``

They are built per engine (``build_typed_tools``) around its gazetteer and MCP
hub. The tenant and the hop limit of the current request come from context
variables the query graph sets, never from the model's arguments: a model can
ask for three hops, but it gets at most what the SRE ladder allows.
"""

from __future__ import annotations

import contextvars
import json
from dataclasses import dataclass
from typing import Any

from langchain_core.tools import BaseTool, tool

from hcgraph.mcp_servers.hub import GRAPH, McpHub
from hcgraph.schemas import McpCall
from hcgraph.schemas.ontology import fact_attributes
from hcgraph.security.phi import scrub_phi
from hcgraph.terminology.gazetteer import Gazetteer
from hcgraph.tools.citation_verifier import parse_context, verify_answer

PHI_TOOL = "phi_redaction_scrubber"
RETRIEVER_TOOL = "multi_hop_subgraph_retriever"
VERIFIER_TOOL = "citation_verifier"


@dataclass
class RequestLimits:
    max_hops: int = 2
    top_k_edges: int = 15


LIMITS: contextvars.ContextVar[RequestLimits] = contextvars.ContextVar(
    "hcgraph_tool_limits",
    default=RequestLimits(),  # noqa: B039 - a fresh object is set per tool call; the default is never mutated
)
#: MCP calls made by tools during the current request (the graph copies them into the trace).
TOOL_MCP_CALLS: contextvars.ContextVar[list[McpCall] | None] = contextvars.ContextVar(
    "hcgraph_tool_mcp", default=None
)


def clinical_term_check(gazetteer: Gazetteer) -> Any:
    def clinical_term(phrase: str) -> bool:
        return bool(gazetteer.find_mentions(phrase))

    return clinical_term


def build_typed_tools(gazetteer: Gazetteer, hub: McpHub) -> list[BaseTool]:
    not_a_name = clinical_term_check(gazetteer)

    @tool(PHI_TOOL)
    def phi_redaction_scrubber(text: str) -> str:
        """Redact protected health information (names, record numbers, dates of birth, contact details,
        government IDs such as SSN, Aadhaar, ABHA and PAN) from text. Returns the redacted text and counts."""
        result = scrub_phi(text, not_a_name=not_a_name)
        return json.dumps({"text": result.text, "redacted": result.counts})

    @tool(RETRIEVER_TOOL)
    async def multi_hop_subgraph_retriever(seed_entities: list[str], max_hops: int = 2) -> str:
        """Retrieve knowledge-graph facts around seed entities (drug, condition, code or rule names, or
        canonical IDs) up to max_hops hops away. Use it when the evidence lacks a link in the chain.
        Returns facts, each with the exact citation to use."""
        limits = LIMITS.get()
        hops = max(1, min(int(max_hops), limits.max_hops))
        ids: list[str] = []
        unresolved: list[str] = []
        for seed in seed_entities[:6]:
            if gazetteer.get(seed) is not None or ":" in seed:
                ids.append(seed)
                continue
            resolution = gazetteer.resolve(seed)
            if resolution.entity_id:
                ids.append(resolution.entity_id)
            else:
                unresolved.append(seed[:60])
        if not ids:
            return json.dumps({"facts": [], "unresolved": unresolved})
        result, call = await hub.call(
            GRAPH,
            "traverse_subgraph",
            {"seed_entity_ids": ids, "max_hops": hops, "top_k_edges_per_node": limits.top_k_edges},
        )
        calls = TOOL_MCP_CALLS.get()
        if calls is not None:
            calls.append(call)
        edges = sorted(result.get("edges", []), key=lambda e: (e["hop"], -e["weight"]))[
            : limits.top_k_edges * 2
        ]
        facts = []
        for edge in edges:
            doc = edge["doc_ids"][0] if edge["doc_ids"] else "unknown"
            attrs = "; ".join(f"{k}: {v}" for k, v in fact_attributes(edge["attributes"]))[:200]
            facts.append(
                f"{edge['head_name']} -[{edge['relation']}]-> {edge['tail_name']}"
                + (f" | {attrs}" if attrs else "")
                + f" | [Source: {doc} | {edge['edge_id']}]"
            )
        return json.dumps({"hops": hops, "facts": facts, "edges": edges, "unresolved": unresolved})

    @tool(VERIFIER_TOOL)
    def citation_verifier(claim: str, subgraph_context: str) -> str:
        """Check one claim against the evidence it cites. subgraph_context is the evidence text (lines that
        end with their [Source: Doc_ID | Node/Edge_ID]). Returns whether the claim is cited and supported."""
        citable, evidence = parse_context(subgraph_context)
        verification = verify_answer(claim, citable, evidence, gazetteer)
        if not verification.claims:
            return json.dumps({"claim": claim[:200], "is_claim": False, "supported": True})
        check = verification.claims[0]
        return json.dumps(
            {
                "claim": claim[:200],
                "is_claim": True,
                "cited": check.cited,
                "supported": check.supported,
                "issues": check.issues,
            }
        )

    return [phi_redaction_scrubber, multi_hop_subgraph_retriever, citation_verifier]
