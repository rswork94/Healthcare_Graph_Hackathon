"""The read-only Gremlin subset of ``mcp-azure-cosmos-graph``, on the committed graph snapshot.

Each traversal's answer is checked against the snapshot's own adjacency, so the
tests do not pin graph contents; the refusals cover every way to write or to
escape the subset; and the tool is reached through the MCP hub with the tenant
taken from the caller's scope.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from hcgraph.config import Settings, load_flags, load_hyperparameters
from hcgraph.graph.engine import QueryEngine
from hcgraph.mcp_servers import gremlin
from hcgraph.mcp_servers.context import tenant_scope
from hcgraph.mcp_servers.hub import GRAPH
from hcgraph.schemas import NodeType, RelationType
from hcgraph.storage.snapshot import GraphSnapshot


@pytest.fixture
async def engine(isolated_settings: Settings) -> AsyncIterator[QueryEngine]:
    built = QueryEngine(isolated_settings, load_hyperparameters(), load_flags(), run_background=False)
    await built.start(["hosp_alpha", "hosp_beta"])
    yield built
    await built.close()


@pytest.fixture
async def alpha(engine: QueryEngine) -> GraphSnapshot:
    snapshot = await engine.snapshot("hosp_alpha")
    assert snapshot is not None
    return snapshot


def entity_named(snapshot: GraphSnapshot, name: str) -> str:
    return next(e.entity_id for e in snapshot.entities.values() if e.name.casefold() == name)


def busiest(snapshot: GraphSnapshot, node_type: NodeType) -> str:
    """The entity of a type with the most outgoing edges: a stable subject for a traversal."""
    candidates = [e for e in snapshot.entities.values() if e.type is node_type]
    return max(
        candidates,
        key=lambda e: (
            sum(edge.head_id == e.entity_id for edge in snapshot.neighbors(e.entity_id)),
            e.entity_id,
        ),
    ).name


def test_out_by_label_matches_the_adjacency(alpha: GraphSnapshot) -> None:
    drug = busiest(alpha, NodeType.DRUG)
    drug_id = entity_named(alpha, drug.casefold())
    relation = next(e.relation for e in alpha.neighbors(drug_id) if e.head_id == drug_id)
    expected = sorted(
        {
            alpha.entities[e.tail_id].name
            for e in alpha.neighbors(drug_id)
            if e.head_id == drug_id and e.relation is relation
        }
    )
    query = f"g.V().has('Drug', 'name', '{drug}').out('{relation.value}').dedup().values('name').limit(200)"
    result = gremlin.run(alpha, query)
    assert sorted(result["results"]) == expected
    assert result["language"] == "gremlin" and result["graph_version"] == alpha.graph_version

    # The same hop written with edges: outE + inV gives the same vertices; inE + outV walks back.
    by_edges = gremlin.run(
        alpha, f"g.V('{drug_id}').outE('{relation.value}').inV().dedup().values('name').limit(200)"
    )
    assert sorted(by_edges["results"]) == expected
    back = gremlin.run(
        alpha, f"g.V('{drug_id}').outE('{relation.value}').inV().inE('{relation.value}').outV().id()"
    )
    assert drug_id in back["results"]


def test_filters_predicates_count_and_aliases(alpha: GraphSnapshot) -> None:
    enzymes = [e for e in alpha.entities.values() if e.type is NodeType.ENZYME]
    cyp = [e for e in enzymes if any("cyp" in n.casefold() for n in [e.name, *e.aliases])]
    assert gremlin.run(alpha, "g.V().hasLabel('Enzyme').count()")["results"] == [len(enzymes)]
    counted = gremlin.run(alpha, "g.V().hasLabel('Enzyme').has('name', containing('CYP')).count()")
    assert counted["results"] == [len(cyp)]
    starting = gremlin.run(alpha, "g.V().has('Enzyme', 'name', TextP.startingWith('cyp')).count()")
    assert starting["results"][0] <= len(cyp)

    aliased = next(e for e in alpha.entities.values() if e.aliases)
    found = gremlin.run(alpha, f"g.V().has('name', '{aliased.aliases[0]}').id().limit(200)")
    assert aliased.entity_id in found["results"]


def test_path_valuemap_and_limits(alpha: GraphSnapshot) -> None:
    drug_id = entity_named(alpha, busiest(alpha, NodeType.DRUG).casefold())
    paths = gremlin.run(alpha, f"g.V('{drug_id}').outE().inV().path().limit(3)")
    assert paths["result_count"] == 3
    for vertex, edge, other in paths["results"]:
        assert vertex["id"] == drug_id and edge["outV"] == drug_id and other["id"] == edge["inV"]
        assert edge["label"] in {r.value for r in RelationType} and edge["doc_ids"]

    everything = gremlin.run(alpha, "g.V().valueMap()")
    assert everything["result_count"] == gremlin.DEFAULT_LIMIT and everything["truncated"]
    assert set(everything["results"][0]) == {"id", "label", "name"}
    capped = gremlin.run(alpha, "g.V().id().limit(100000)")
    assert capped["limit"] == gremlin.MAX_LIMIT


@pytest.mark.parametrize(
    ("query", "reason"),
    [
        ("g.addV('Drug').property('name', 'x')", "starts with g.V()"),
        ("g.V().drop()", "drop() is not supported"),
        ("g.V().property('name', 'x')", "property() is not supported"),
        ("g.V().sideEffect(drop())", "sideEffect() is not supported"),
        ("g.E().limit(1)", "starts with g.V()"),
        ("g.V().has('weight', '1')", "has() filters on"),
        ("g.V().has('name', gt('a'))", "unsupported argument"),
        ("g.V().has('name', 'a\\'b')", "escapes"),
        ("g.V().count().out()", "cannot follow a projection"),
        ("g.V().limit('5')", "limit() takes one number"),
        ("g.V().hasLabel('Drug'); g.V().drop()", "expected '.'"),
        ("g.V().out('NOT_A_RELATION')", "unknown edge label"),
        ("g.V().has('Planet', 'name', 'x')", "unknown vertex label"),
        ("g.V()" + ".out()" * 20, "at most"),
        ("g.V().has('name', '" + "x" * 700 + "')", "longer than"),
    ],
)
def test_anything_outside_the_read_only_subset_is_refused(
    alpha: GraphSnapshot, query: str, reason: str
) -> None:
    with pytest.raises(gremlin.GremlinError, match=reason.replace("(", r"\(").replace(")", r"\)")):
        gremlin.run(alpha, query)


async def test_the_tool_answers_through_the_hub_for_the_callers_tenant(engine: QueryEngine) -> None:
    beta = await engine.snapshot("hosp_beta")
    assert beta is not None
    with tenant_scope("hosp_beta"):
        result, call = await engine.hub.call(GRAPH, "gremlin_query", {"query": "g.V().outE().limit(200)"})
    assert call.server == "mcp-azure-cosmos-graph" and call.status == "ok"
    assert result["result_count"] == 200
    for edge in result["results"]:
        for doc_id in edge["doc_ids"]:
            assert beta.documents[doc_id].hospital_tenant_id in {"hosp_beta", "shared"}

    with tenant_scope("hosp_beta"):
        rejected, _ = await engine.hub.call(GRAPH, "gremlin_query", {"query": "g.V().drop()"})
    assert rejected["error"] == "query_rejected" and rejected["result_count"] == 0
