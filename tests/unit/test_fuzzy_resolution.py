"""Look-alike drug names: a misspelling resolves only when one drug is clearly meant, else the user is asked.

The hazard is a wrong drug, correctly cited (HAZARD_LOG, look-alike names). The rule in
``hcgraph.graph.query_graph.fuzzy_decision`` accepts the best gazetteer match only at a similarity of
at least 0.9 and 0.04 ahead of the runner-up.
"""

from __future__ import annotations

import pytest

from hcgraph.graph.query_graph import FUZZY_ACCEPT, FUZZY_MARGIN, SUGGEST_CUTOFF, fuzzy_decision
from hcgraph.terminology.gazetteer import Gazetteer, load_gazetteer


@pytest.fixture(scope="module")
def gazetteer() -> Gazetteer:
    return load_gazetteer()


@pytest.mark.parametrize(
    ("suggestions", "decision"),
    [
        ([("a", 0.96)], "accept"),
        ([("a", FUZZY_ACCEPT)], "accept"),
        ([("a", 0.95), ("b", 0.95 - FUZZY_MARGIN)], "accept"),
        ([("a", 0.95), ("b", 0.92)], "clarify"),  # too close to the runner-up
        ([("a", 0.88), ("b", 0.88)], "clarify"),
        ([("a", 0.89), ("b", 0.80)], "clarify"),  # below the acceptance similarity
        ([("a", 0.875)], "unresolved"),  # one weak candidate: left to the terminology MCP server
    ],
)
def test_the_decision_rule(suggestions: list[tuple[str, float]], decision: str) -> None:
    assert fuzzy_decision(suggestions) == decision


@pytest.mark.parametrize(
    ("word", "meant"),
    [("warfarine", "warfarin"), ("atorvastatine", "atorvastatin"), ("clopidogrell", "clopidogrel")],
)
def test_a_plain_misspelling_resolves_to_the_drug_meant(gazetteer: Gazetteer, word: str, meant: str) -> None:
    suggestions = gazetteer.suggest(word, n=3, cutoff=SUGGEST_CUTOFF)
    assert fuzzy_decision(suggestions) == "accept"
    assert gazetteer.name_of(suggestions[0][0]).casefold() == meant


def test_a_word_between_two_azoles_is_not_guessed(gazetteer: Gazetteer) -> None:
    suggestions = gazetteer.suggest("ketraconazole", n=3, cutoff=SUGGEST_CUTOFF)
    assert fuzzy_decision(suggestions) == "clarify"
    assert {gazetteer.name_of(entity_id).casefold() for entity_id, _ in suggestions} >= {
        "ketoconazole",
        "itraconazole",
    }


def test_a_statin_never_resolves_to_its_look_alike(gazetteer: Gazetteer) -> None:
    for name, other in (("rosuvastatin", "pravastatin"), ("pravastatin", "rosuvastatin")):
        resolved = gazetteer.resolve(name)
        assert resolved.resolved and resolved.name.casefold() == name
        assert other not in {gazetteer.name_of(e).casefold() for e, _ in gazetteer.suggest(name, cutoff=0.9)}
