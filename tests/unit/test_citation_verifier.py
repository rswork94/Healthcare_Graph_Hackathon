"""The claim-level citation verifier: sentence splitting, what counts as a claim, and support."""

from __future__ import annotations

import pytest

from hcgraph.terminology.gazetteer import Gazetteer, load_gazetteer
from hcgraph.tools.citation_verifier import split_sentences, verify_answer

CITABLE = {"e:ix": ["REF-DDI-MATRIX-006"], "FORM-ALPHA-2026Q2::c0003": ["FORM-ALPHA-2026Q2"]}
EVIDENCE = {
    "e:ix": "Warfarin interacts with fluconazole. Reduce the warfarin dose by 25% to 50% and recheck the INR "
    "within 3 to 5 days.",
    "FORM-ALPHA-2026Q2::c0003": "Apixaban Tier 2 prior authorization not required, 60 tablets per 30 days.",
}


@pytest.fixture(scope="module")
def gazetteer() -> Gazetteer:
    return load_gazetteer()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "**Apixaban does not require prior authorization.** [Source: F | c3] The evidence does not "
            "state a rule.",
            [
                "**Apixaban does not require prior authorization.** [Source: F | c3]",
                "The evidence does not state a rule.",
            ],
        ),
        (
            "**RD-07 is the rule.** It applies below 20 mL/min [Source: R | e:1].",
            ["**RD-07 is the rule.**", "It applies below 20 mL/min [Source: R | e:1]."],
        ),
        (
            "Warfarin interacts with fluconazole [Source: A | e:2] and the INR rises [Source: B | e:3]. "
            "Next [Source: A | e:2].",
            [
                "Warfarin interacts with fluconazole [Source: A | e:2] and the INR rises [Source: B | e:3].",
                "Next [Source: A | e:2].",
            ],
        ),
        (
            "The dose is 2.5 mg twice daily [Source: X | e:9]. [Source: Y | e:8] Next one.",
            ["The dose is 2.5 mg twice daily [Source: X | e:9]. [Source: Y | e:8]", "Next one."],
        ),
    ],
)
def test_sentences_split_after_closing_markup_and_after_a_citation(text: str, expected: list[str]) -> None:
    assert [s for _, s in split_sentences(text)] == expected


def test_a_cited_supported_answer_scores_one(gazetteer: Gazetteer) -> None:
    answer = (
        "Reduce the warfarin dose by 25% to 50% when fluconazole starts "
        "[Source: REF-DDI-MATRIX-006 | e:ix].\n"
        "- Recheck the INR within 3 to 5 days [Source: REF-DDI-MATRIX-006 | e:ix]."
    )
    result = verify_answer(answer, CITABLE, EVIDENCE, gazetteer)
    assert result.faithfulness == 1.0 and result.citation_coverage == 1.0 and result.removed == 0


def test_headings_and_absence_statements_are_not_claims(gazetteer: Gazetteer) -> None:
    answer = (
        "**How warfarin and fluconazole interact:**\n"
        "- Reduce the warfarin dose by 25% to 50% [Source: REF-DDI-MATRIX-006 | e:ix].\n"
        "The evidence does not state a separate rule for fluconazole given as a single dose."
    )
    result = verify_answer(answer, CITABLE, EVIDENCE, gazetteer)
    assert result.claim_count == 1 and result.faithfulness == 1.0
    assert "How warfarin and fluconazole interact" in result.cleaned_answer


def test_an_uncited_or_unsupported_sentence_is_removed_and_scored(gazetteer: Gazetteer) -> None:
    answer = (
        "Warfarin is monitored by INR every 4 weeks.\n"
        "Reduce the warfarin dose by 30% [Source: REF-DDI-MATRIX-006 | e:ix].\n"
        "Recheck the INR within 3 to 5 days [Source: REF-DDI-MATRIX-006 | e:ix]."
    )
    result = verify_answer(answer, CITABLE, EVIDENCE, gazetteer)
    issues = {c.sentence[:20]: c.issues for c in result.claims if not c.supported}
    assert result.claim_count == 3 and result.faithfulness == pytest.approx(1 / 3, abs=1e-3)
    assert any("no citation" in i for i in issues["Warfarin is monitore"])
    assert any("numbers not in the cited evidence" in i for i in issues["Reduce the warfarin "])
    assert "every 4 weeks" not in result.cleaned_answer and "3 to 5 days" in result.cleaned_answer
