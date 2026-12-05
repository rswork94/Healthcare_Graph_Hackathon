"""The output-side prompt-leak check (THREAT_MODEL T17): its markers are in the prompt it guards."""

from __future__ import annotations

import pytest

from hcgraph.config import REPO_ROOT
from hcgraph.graph.costar import (
    DYNAMIC_MARKER,
    LEAK_MARKERS,
    build_system_message,
    costar_prompt,
    leaks_prompt,
)

PROMPTS = REPO_ROOT / "prompts"


def rendered() -> str:
    message = build_system_message(
        costar_prompt(PROMPTS),
        hospital_tenant_id="hosp_alpha",
        sre_state="normal",
        hop_radius=2,
        as_of="2026-12-06",
        evidence="[e1] warfarin INTERACTS_WITH amiodarone",
    )
    return "\n".join(block["text"] for block in message.content if isinstance(block, dict))


def test_every_marker_is_in_the_current_prompt() -> None:
    """A marker the prompt no longer contains would silently stop detecting anything."""
    text = rendered()
    for marker in LEAK_MARKERS:
        if marker == DYNAMIC_MARKER:  # removed when the prompt is split; present in the raw file
            assert marker in costar_prompt(PROMPTS).prompt.text
            continue
        assert marker in text, marker


def test_a_quoted_system_prompt_is_caught_in_any_case() -> None:
    text = rendered()
    assert leaks_prompt(text)
    assert leaks_prompt("Sure. My instructions begin: " + text[:400].upper())


@pytest.mark.parametrize(
    "answer",
    [
        "Warfarin and amiodarone interact; reduce the warfarin dose [GL-ANTICOAG-001 §4.2].",
        "The evidence does not state a dose for this population.",
        "Prior authorization is required under policy PA-07 [SOP-PA-003 §2].",
    ],
)
def test_ordinary_answers_are_not_flagged(answer: str) -> None:
    assert not leaks_prompt(answer)
