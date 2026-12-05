"""Step 4: Louvain communities at two levels and their template summaries."""

from __future__ import annotations

import hashlib
import inspect
import itertools
import json
import os
import random
import subprocess
import sys
import textwrap
from typing import Any

from hcgraph.pipelines.communities import (
    MIN_COMMUNITY_SIZE,
    MIN_SPLIT_SIZE,
    RELATION_PHRASE,
    build_communities,
    community_id,
    membership,
    summarize,
)
from hcgraph.schemas import Community, Edge, Entity, NodeType, RelationType

N = NodeType
R = RelationType
ALPHA = "hosp_alpha"

WARFARIN = "drug:rxnorm:11289"
AMIODARONE = "drug:rxnorm:703"
APIXABAN = "drug:rxnorm:1364430"
BLEEDING = "ae:bleeding"
INR = "lab:inr"


def entity(
    entity_id: str, name: str | None = None, node_type: NodeType = N.DRUG, tenant: str = ALPHA
) -> Entity:
    return Entity(
        entity_id=entity_id,
        hospital_tenant_id=tenant,
        type=node_type,
        name=name or entity_id.rsplit(":", 1)[-1],
    )


def edge(
    head_id: str,
    tail_id: str,
    weight: float = 1.0,
    relation: RelationType = R.INTERACTS_WITH,
    tenant: str = ALPHA,
) -> Edge:
    return Edge(
        edge_id=f"e:{head_id}>{relation.value}>{tail_id}",
        hospital_tenant_id=tenant,
        head_id=head_id,
        relation=relation,
        tail_id=tail_id,
        weight=weight,
    )


def clique(prefix: str, size: int, weight: float = 1.0) -> tuple[list[str], list[Edge]]:
    """``size`` drugs that all interact with each other."""
    ids = [f"drug:local:{prefix}{i}" for i in range(size)]
    return ids, [edge(a, b, weight) for a, b in itertools.combinations(ids, 2)]


def shape(communities: list[Community]) -> list[tuple[int, str | None, list[str]]]:
    return [(c.level, c.parent_id, c.entity_ids) for c in communities]


# ----------------------------------------------------------------------------
# Partition
# ----------------------------------------------------------------------------


def test_two_dense_clusters_joined_by_a_weak_edge_are_two_level_0_communities() -> None:
    a, a_edges = clique("a", 5)
    b, b_edges = clique("b", 5)
    bridge = edge(a[0], b[0], 0.01)

    communities = build_communities(ALPHA, [entity(i) for i in [*b, *a]], [bridge, *b_edges, *a_edges])

    assert shape(communities) == [(0, None, a), (0, None, b)]
    assert [c.community_id for c in communities] == [community_id(0, a), community_id(0, b)]
    assert all(c.hospital_tenant_id == ALPHA for c in communities)


def test_groups_below_the_minimum_size_get_no_record() -> None:
    assert MIN_COMMUNITY_SIZE == 3
    trio, trio_edges = clique("t", 3)
    pair, pair_edges = clique("p", 2)
    loner = "drug:local:z0"
    dangling = edge(trio[0], "drug:local:not-an-entity", 5.0)  # an endpoint the tenant cannot see

    communities = build_communities(
        ALPHA, [entity(i) for i in [*trio, *pair, loner]], [*trio_edges, *pair_edges, dangling]
    )

    assert shape(communities) == [(0, None, trio)]
    assert sorted(membership(communities)) == trio  # the pair and the loner belong to no community
    # No edges at all: every entity is a group of one.
    assert build_communities(ALPHA, [entity(i) for i in trio], []) == []
    assert build_communities(ALPHA, [], []) == []


def test_only_a_community_of_at_least_the_split_size_gets_children() -> None:
    """Next to a much heavier cluster, two small cliques joined by one edge are one level-0 community.

    That is modularity's resolution limit, and it is what makes level 0 coarse. On
    their own, at the finer resolution, the two cliques separate again.
    """
    assert MIN_SPLIT_SIZE == 8
    left, left_edges = clique("e", 4)
    right, right_edges = clique("f", 4)
    four, four_edges = clique("c", 4)
    three, three_edges = clique("d", 3)
    heavy, heavy_edges = clique("h", 5, weight=30.0)
    edges = [
        *left_edges,
        *right_edges,
        *four_edges,
        *three_edges,
        *heavy_edges,
        edge(left[0], right[0]),
        edge(four[0], three[0]),
    ]

    communities = build_communities(ALPHA, [entity(i) for i in [*four, *three, *left, *right, *heavy]], edges)

    eight = community_id(0, [*left, *right])
    assert shape(communities) == [
        (0, None, [*left, *right]),  # eight members: split
        (1, eight, left),
        (1, eight, right),
        (0, None, [*four, *three]),  # seven members: one short of the split size, so no children
        (0, None, heavy),
    ]
    assert [found.community_id for found in communities] == [
        eight,
        community_id(1, left),
        community_id(1, right),
        community_id(0, [*four, *three]),
        community_id(0, heavy),
    ]
    by_id = {found.community_id: found for found in communities}
    for child in communities:
        if child.level == 0:
            assert child.parent_id is None
            continue
        assert child.parent_id == eight
        assert set(child.entity_ids) < set(by_id[eight].entity_ids)


def test_level_1_groups_below_the_minimum_size_get_no_record() -> None:
    """A six-clique with a two-drug tail: at the finer resolution the clique's members stay apart.

    Merging two members of a clique of n > 3 nodes has negative gain at resolution 1.5,
    so the only level-1 group of three or more is the tail with the clique member it hangs from.
    """
    six, six_edges = clique("g", 6)
    tail, tail_edges = clique("q", 2)
    heavy, heavy_edges = clique("h", 5, weight=30.0)
    edges = [*six_edges, *tail_edges, *heavy_edges, edge(six[0], tail[0])]

    communities = build_communities(ALPHA, [entity(i) for i in [*six, *tail, *heavy]], edges)

    parent = community_id(0, [*six, *tail])
    assert shape(communities) == [
        (0, None, [*six, *tail]),
        (1, parent, [six[0], *tail]),
        (0, None, heavy),
    ]
    grouped = membership(communities)
    assert grouped[six[0]] == [parent, community_id(1, [six[0], *tail])]
    assert grouped[six[1]] == [parent]  # in a level-1 group of one, which has no record


def test_community_id_depends_only_on_level_and_member_set() -> None:
    members = [AMIODARONE, WARFARIN, BLEEDING]
    digest = hashlib.sha1(f"{BLEEDING}|{WARFARIN}|{AMIODARONE}".encode(), usedforsecurity=False).hexdigest()[
        :12
    ]

    assert community_id(0, members) == f"comm:L0:{digest}"
    assert community_id(0, reversed(members)) == community_id(0, set(members)) == f"comm:L0:{digest}"
    assert community_id(1, members) == f"comm:L1:{digest}"
    assert community_id(0, members[:2]) != community_id(0, members)

    # The same groups for another tenant, with other names, relations and (uniformly) other weights.
    a, a_edges = clique("a", 5)
    b, b_edges = clique("b", 5)
    mine = build_communities(
        ALPHA, [entity(i) for i in [*a, *b]], [*a_edges, *b_edges, edge(a[0], b[0], 0.01)]
    )
    theirs = build_communities(
        "hosp_beta",
        [entity(i, name=f"renamed {i}", tenant="hosp_beta") for i in [*a, *b]],
        [
            edge(e.head_id, e.tail_id, e.weight * 3, R.STEP_THERAPY_AFTER, tenant="hosp_beta")
            for e in [*a_edges, *b_edges, edge(a[0], b[0], 0.01)]
        ],
    )
    assert (
        [c.community_id for c in theirs]
        == [c.community_id for c in mine]
        == [
            community_id(0, a),
            community_id(0, b),
        ]
    )
    assert [c.hospital_tenant_id for c in theirs] == ["hosp_beta", "hosp_beta"]
    assert theirs[0].summary != mine[0].summary


def test_membership_lists_the_coarse_level_first() -> None:
    # IDs chosen so that sorting by ID alone would put the fine level first.
    coarse = Community(
        community_id="zz-coarse", hospital_tenant_id=ALPHA, level=0, entity_ids=[WARFARIN, INR]
    )
    fine = Community(
        community_id="aa-fine",
        hospital_tenant_id=ALPHA,
        level=1,
        parent_id="zz-coarse",
        entity_ids=[WARFARIN],
    )

    assert membership([fine, coarse]) == {WARFARIN: ["zz-coarse", "aa-fine"], INR: ["zz-coarse"]}
    assert membership([coarse, fine]) == membership([fine, coarse])

    e, e_edges = clique("e", 4)
    f, f_edges = clique("f", 4)
    heavy, heavy_edges = clique("h", 5, weight=30.0)
    built = build_communities(
        ALPHA, [entity(i) for i in [*e, *f, *heavy]], [*e_edges, *f_edges, *heavy_edges, edge(e[0], f[0])]
    )
    grouped = membership(list(reversed(built)))
    assert grouped[f[3]] == [community_id(0, [*e, *f]), community_id(1, f)]
    assert grouped[heavy[0]] == [community_id(0, heavy)]
    assert sorted(grouped) == sorted([*e, *f, *heavy])


# ----------------------------------------------------------------------------
# Summaries
# ----------------------------------------------------------------------------

ANTICOAGULATION = [
    entity(WARFARIN, "warfarin"),
    entity(AMIODARONE, "amiodarone"),
    entity(BLEEDING, "major bleeding", N.ADVERSE_EVENT),
    entity(INR, "INR", N.LAB_TEST),
]
ANTICOAGULATION_EDGES = [
    edge(AMIODARONE, BLEEDING, 0.5, R.CAUSES),
    edge(WARFARIN, INR, 1.0, R.MONITORED_BY),
    edge(WARFARIN, BLEEDING, 1.5, R.CAUSES),
    edge(WARFARIN, AMIODARONE, 2.0),
]
ANTICOAGULATION_SUMMARY = (
    "Group of 4 entities (2 Drug, 1 AdverseEvent, 1 LabTest) centred on warfarin, amiodarone, "
    "major bleeding, INR. Key facts: warfarin interacts with amiodarone; warfarin can cause major "
    "bleeding; warfarin is monitored by INR; amiodarone can cause major bleeding."
)


def test_summary_names_the_central_entities_and_states_the_heaviest_edges() -> None:
    members = [BLEEDING, WARFARIN, AMIODARONE, INR]
    by_id = {e.entity_id: e for e in [*ANTICOAGULATION, entity(APIXABAN, "apixaban")]}
    # The heaviest edge of all leaves the group, so it is not one of the group's facts.
    outside = edge(APIXABAN, WARFARIN, 9.0, R.STEP_THERAPY_AFTER)

    summary = summarize(members, by_id, [outside, *ANTICOAGULATION_EDGES])

    assert summary == ANTICOAGULATION_SUMMARY
    assert "apixaban" not in summary
    assert summarize(members, by_id, [outside, *ANTICOAGULATION_EDGES], max_facts=2) == (
        "Group of 4 entities (2 Drug, 1 AdverseEvent, 1 LabTest) centred on warfarin, amiodarone, "
        "major bleeding, INR. Key facts: warfarin interacts with amiodarone; "
        "warfarin can cause major bleeding."
    )
    # No edges inside the group: the members are named and no fact is claimed.
    assert (
        summarize([WARFARIN, INR], by_id, [outside])
        == "Group of 2 entities (1 Drug, 1 LabTest) centred on warfarin, INR."
    )


def test_built_community_carries_that_summary() -> None:
    [community] = build_communities(ALPHA, ANTICOAGULATION, ANTICOAGULATION_EDGES)

    assert (community.level, community.entity_ids) == (0, [BLEEDING, WARFARIN, AMIODARONE, INR])
    assert community.summary == ANTICOAGULATION_SUMMARY


def test_every_fact_in_every_summary_is_an_edge_inside_that_community() -> None:
    nodes, links = _planted_graph()
    entities = [entity(n, name=f"drug-{n[-2:]}") for n in nodes]
    edges = [
        Edge(
            edge_id=edge_id,
            hospital_tenant_id=ALPHA,
            head_id=head,
            relation=R.INTERACTS_WITH,
            tail_id=tail,
            weight=weight,
        )
        for edge_id, head, tail, weight in links
    ]
    name = {e.entity_id: e.name for e in entities}

    communities = build_communities(ALPHA, entities, edges)

    assert {c.level for c in communities} == {0, 1}
    for community in communities:
        inside = set(community.entity_ids)
        internal = [e for e in edges if e.head_id in inside and e.tail_id in inside]
        heaviest = sorted(internal, key=lambda e: (-e.weight, e.edge_id))[: 8 if community.level == 0 else 6]
        expected = [f"{name[e.head_id]} {RELATION_PHRASE[e.relation]} {name[e.tail_id]}" for e in heaviest]
        head, _, facts = community.summary.partition(" Key facts: ")
        assert head.startswith(f"Group of {len(inside)} entities ({len(inside)} Drug) centred on ")
        assert facts.removesuffix(".").split("; ") == expected


# ----------------------------------------------------------------------------
# The same graph gives the same communities in every process
# ----------------------------------------------------------------------------


def _planted_graph() -> tuple[list[str], list[tuple[str, str, str, float]]]:
    """60 string-named nodes in six planted groups, with enough links between groups to blur them."""
    rnd = random.Random(4)
    nodes = [f"drug:local:n{i:02d}" for i in range(60)]
    links = []
    for i, j in itertools.combinations(range(60), 2):
        if rnd.random() < (0.25 if i // 10 == j // 10 else 0.10):
            links.append((f"e:{i:02d}-{j:02d}", nodes[i], nodes[j], round(0.3 + rnd.random(), 3)))
    return nodes, links


def _community_rows(nodes: list[str], links: list[tuple[str, str, str, float]]) -> list[list[Any]]:
    entities = [
        Entity(entity_id=n, hospital_tenant_id="hosp_alpha", type=NodeType.DRUG, name=n) for n in nodes
    ]
    edges = [
        Edge(
            edge_id=edge_id,
            hospital_tenant_id="hosp_alpha",
            head_id=head,
            relation=RelationType.INTERACTS_WITH,
            tail_id=tail,
            weight=weight,
        )
        for edge_id, head, tail, weight in links
    ]
    found = build_communities("hosp_alpha", entities, edges)
    return [[c.community_id, c.level, c.parent_id, c.entity_ids, c.summary] for c in found]


_SCRIPT = "\n".join(
    [
        "import itertools, json, random",
        "from typing import Any",
        "from hcgraph.pipelines.communities import build_communities",
        "from hcgraph.schemas import Edge, Entity, NodeType, RelationType",
        textwrap.dedent(inspect.getsource(_planted_graph)),
        textwrap.dedent(inspect.getsource(_community_rows)),
        "print(json.dumps(_community_rows(*_planted_graph())))",
    ]
)


def _rows_in_a_new_process(hash_seed: str) -> list[list[Any]]:
    done = subprocess.run(  # noqa: S603 - our own interpreter, our own script
        [sys.executable, "-c", _SCRIPT],
        env={**os.environ, "PYTHONHASHSEED": hash_seed},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    rows: list[list[Any]] = json.loads(done.stdout)
    return rows


def test_community_ids_do_not_depend_on_the_process_hash_seed() -> None:
    """A regression test: networkx iterates over sets of node names, and string hashes differ per process.

    Before the nodes were relabelled to integers, the level-1 split of this graph
    (Louvain on a subgraph view of string nodes) came out differently under
    ``PYTHONHASHSEED`` 0, 1 and 123.
    """
    here = _community_rows(*_planted_graph())

    by_seed = {seed: _rows_in_a_new_process(seed) for seed in ("0", "1", "123")}

    assert by_seed["0"] == by_seed["1"] == by_seed["123"] == here
    ids = [row[0] for row in here]
    assert len(ids) == len(set(ids))
    # The graph is large enough to exercise both levels, and level 0 is a partition.
    level_0 = [row for row in here if row[1] == 0]
    level_1 = [row for row in here if row[1] == 1]
    assert len(level_0) >= 2 and len(level_1) >= 2
    covered = [node for row in level_0 for node in row[3]]
    assert len(covered) == len(set(covered)) and len(covered) >= 50
    assert all(row[2] in {parent[0] for parent in level_0} for row in level_1)
