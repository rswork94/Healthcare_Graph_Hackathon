"""``mcp-clinical-terminology``: RxNorm, ICD-10 and CPT lookups, normalization, synonyms.

Terminology is the same for every hospital, but the server still refuses a call
that carries no tenant, so the three servers behave alike.
"""

from __future__ import annotations

import re
from typing import Any

from fastmcp import FastMCP

from hcgraph.mcp_servers.context import current_tenant
from hcgraph.schemas import NodeType
from hcgraph.terminology.gazetteer import Concept, Gazetteer

SERVER_NAME = "mcp-clinical-terminology"

_CPT = re.compile(r"^\d{5}$|^[A-Z]\d{4}$")


def _concept_view(concept: Concept, gazetteer: Gazetteer) -> dict[str, Any]:
    view: dict[str, Any] = {
        "entity_id": concept.entity_id,
        "name": concept.name,
        "type": concept.type.value,
        "aliases": list(concept.aliases[:10]),
        "codes": dict(concept.codes),
    }
    if concept.description:
        view["description"] = concept.description
    if concept.class_key:
        view["drug_class"] = gazetteer.by_key(concept.class_key).name
    return view


def lookup_rxnorm(gazetteer: Gazetteer, name: str) -> dict[str, Any]:
    resolution = gazetteer.resolve(name, NodeType.DRUG)
    concept = gazetteer.get(resolution.entity_id) if resolution.entity_id else None
    if concept is None or "rxnorm" not in concept.codes:
        return {"found": False, "query": name[:80]}
    return {
        "found": True,
        "rxcui": concept.codes["rxnorm"],
        "method": resolution.method,
        **_concept_view(concept, gazetteer),
    }


def lookup_icd10(gazetteer: Gazetteer, code_or_term: str) -> dict[str, Any]:
    resolution = gazetteer.resolve(code_or_term, NodeType.CONDITION)
    concept = gazetteer.get(resolution.entity_id) if resolution.entity_id else None
    if concept is None:
        return {"found": False, "query": code_or_term[:80]}
    return {
        "found": True,
        "icd10": concept.codes.get("icd10", ""),
        "method": resolution.method,
        **_concept_view(concept, gazetteer),
    }


def lookup_cpt(gazetteer: Gazetteer, code_or_term: str) -> dict[str, Any]:
    text = code_or_term.strip()
    concept: Concept | None = None
    if _CPT.match(text.upper()):
        concept = next(
            (
                c
                for c in gazetteer.concepts.values()
                if c.type is NodeType.BILLING_CODE and text.upper() in {v.upper() for v in c.codes.values()}
            ),
            None,
        )
    if concept is None:
        resolution = gazetteer.resolve(text, NodeType.BILLING_CODE)
        concept = gazetteer.get(resolution.entity_id) if resolution.entity_id else None
    if concept is None or concept.type is not NodeType.BILLING_CODE:
        return {"found": False, "query": text[:80]}
    return {"found": True, **_concept_view(concept, gazetteer)}


def normalize_entity(gazetteer: Gazetteer, mention: str, type_hint: str | None = None) -> dict[str, Any]:
    hint: NodeType | None = None
    if type_hint:
        hint = next((t for t in NodeType if t.value.casefold() == type_hint.casefold()), None)
    resolution = gazetteer.resolve(mention, hint)
    result: dict[str, Any] = {
        "mention": mention[:120],
        "resolved": resolution.resolved,
        "entity_id": resolution.entity_id,
        "name": resolution.name if resolution.resolved else "",
        "type": resolution.type.value if resolution.type else None,
        "method": resolution.method,
        "score": resolution.score,
    }
    if resolution.candidates:
        result["candidates"] = [
            {"entity_id": c, "name": gazetteer.name_of(c)} for c in resolution.candidates[:6]
        ]
    return result


def expand_synonyms(gazetteer: Gazetteer, term: str) -> dict[str, Any]:
    resolution = gazetteer.resolve(term)
    concept = gazetteer.get(resolution.entity_id) if resolution.entity_id else None
    if concept is None:
        return {"found": False, "query": term[:80], "synonyms": []}
    synonyms = list(dict.fromkeys(concept.surface_forms))
    result: dict[str, Any] = {"found": True, "entity_id": concept.entity_id, "synonyms": synonyms}
    members = gazetteer.class_members(concept.key)
    if members:
        result["class_members"] = [m.name for m in members]
    return result


def build_server(gazetteer: Gazetteer, auth: Any = None) -> FastMCP:
    server = FastMCP(SERVER_NAME, auth=auth)

    @server.tool(name="lookup_rxnorm")
    def _lookup_rxnorm(name: str) -> dict[str, Any]:
        """Return the RxNorm concept (RxCUI, generic name, brand names, drug class) for a drug name."""
        current_tenant()
        return lookup_rxnorm(gazetteer, name)

    @server.tool(name="lookup_icd10")
    def _lookup_icd10(code_or_term: str) -> dict[str, Any]:
        """Return the ICD-10-CM concept for a code such as N18.4 or a condition name."""
        current_tenant()
        return lookup_icd10(gazetteer, code_or_term)

    @server.tool(name="lookup_cpt")
    def _lookup_cpt(code_or_term: str) -> dict[str, Any]:
        """Return the CPT or HCPCS billing code concept for a code or a procedure name."""
        current_tenant()
        return lookup_cpt(gazetteer, code_or_term)

    @server.tool(name="normalize_entity")
    def _normalize_entity(mention: str, type_hint: str | None = None) -> dict[str, Any]:
        """Map a mention as written (brand name, abbreviation, code) to the canonical graph node ID."""
        current_tenant()
        return normalize_entity(gazetteer, mention, type_hint)

    @server.tool(name="expand_synonyms")
    def _expand_synonyms(term: str) -> dict[str, Any]:
        """List the synonyms of a clinical term, and the member drugs when the term is a drug class."""
        current_tenant()
        return expand_synonyms(gazetteer, term)

    return server
