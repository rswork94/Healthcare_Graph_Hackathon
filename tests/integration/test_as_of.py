"""M8: "as of" questions answer from the documents in force on that date, end to end.

Alpha's first-quarter formulary had empagliflozin on Tier 3; the second-quarter one moved
it to Tier 2. The snapshot filter already knew this (``test_ingest``); these tests close
the two gaps that let today's graph leak into a dated answer: the MCP graph tools used
today's snapshot, and the semantic cache did not separate dated answers from today's.
"""

from __future__ import annotations

import asyncio
from datetime import date

from hcgraph.config import get_settings, load_flags, load_hyperparameters
from hcgraph.graph.engine import QueryEngine
from hcgraph.mcp_servers.context import as_of_scope, current_as_of
from hcgraph.schemas import AnswerMode, QueryRequest
from hcgraph.security import Principal, Role

ALPHA = Principal(key_id="k-viewer", hospital_tenant_id="hosp_alpha", role=Role.VIEWER)
QUESTION = "Which formulary tier is empagliflozin on at Alpha?"
FEBRUARY = date(2026, 2, 15)


def test_as_of_scope_is_scoped() -> None:
    assert current_as_of() is None
    with as_of_scope(FEBRUARY):
        assert current_as_of() == FEBRUARY
    assert current_as_of() is None


def test_as_of_answers_use_the_formulary_in_force_then() -> None:
    async def run() -> None:
        engine = QueryEngine(get_settings(), load_hyperparameters(), load_flags(), run_background=False)
        await engine.start(["hosp_alpha"])
        try:
            # The dated question first: its answer is cached before today's is asked.
            then = await engine.answer(ALPHA, QueryRequest(query=QUESTION, as_of=FEBRUARY))
            today = await engine.answer(ALPHA, QueryRequest(query=QUESTION))
            again = await engine.answer(ALPHA, QueryRequest(query=QUESTION, as_of=FEBRUARY))
        finally:
            await engine.close()
        assert "tier 3" in then.answer.casefold() and "tier 2" not in then.answer.casefold()
        cited_then = {c.doc_id for c in then.citations}
        assert "FORM-ALPHA-2026Q1" in cited_then
        assert not cited_then & {"FORM-ALPHA-2026Q2", "FHIR-FORM-ALPHA-013"}  # not in force in February
        # Today's identical question is not served the dated answer from the semantic cache.
        assert today.answer_mode is not AnswerMode.CACHE_SEMANTIC
        assert "tier 2" in today.answer.casefold() and "tier 3" not in today.answer.casefold()
        # The dated answer is reused for the same date.
        assert again.answer_mode is AnswerMode.CACHE_EXACT and "tier 3" in again.answer.casefold()

    asyncio.run(run())
