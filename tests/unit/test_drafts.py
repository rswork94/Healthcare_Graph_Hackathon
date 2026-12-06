"""The streamed answer draft: released a sentence at a time, scrubbed, and withheld on a prompt leak."""

from __future__ import annotations

import re

from langchain_core.messages import AIMessageChunk

from hcgraph.graph.costar import LEAK_MARKERS
from hcgraph.graph.drafts import AnswerDraft
from hcgraph.graph.query_graph import scrub_answer


def chunk(text: str, message_id: str = "msg_1") -> AIMessageChunk:
    return AIMessageChunk(content=text, id=message_id)


def plain() -> AnswerDraft:
    return AnswerDraft(lambda text: text, min_interval_s=0)


def test_the_draft_is_released_a_sentence_at_a_time() -> None:
    draft = plain()
    assert draft.feed(chunk("Fluconazole inhibits CYP2C9")) is None
    event = draft.feed(chunk(", raising warfarin exposure [Source: doc_1 §2]. Monitor"))
    assert event == {
        "type": "draft",
        "attempt": 1,
        "text": "Fluconazole inhibits CYP2C9, raising warfarin exposure [Source: doc_1 §2].",
    }
    final = draft.flush()
    assert final is not None and final["text"].endswith("Monitor")
    assert draft.flush() is None


def test_an_identifier_is_never_shown_half_written() -> None:
    draft = AnswerDraft(lambda t: scrub_answer(t, lambda _: False, [])[0], min_interval_s=0)
    assert draft.feed(chunk("Call the patient on 555-201-")) is None
    event = draft.feed(chunk("3344 before the dose change.\n"))
    assert event is not None and "555" not in event["text"] and "3344" not in event["text"]
    assert "REDACTED" in event["text"]


def test_a_new_model_message_starts_a_new_attempt() -> None:
    draft = plain()
    first = draft.feed(chunk("Let me look that code up.\n", "msg_1"))
    second = draft.feed(chunk("The code maps to chronic kidney disease.\n", "msg_2"))
    assert first is not None and first["attempt"] == 1
    assert second is not None and second["attempt"] == 2
    assert second["text"] == "The code maps to chronic kidney disease."


def test_a_draft_that_quotes_the_system_prompt_is_withheld() -> None:
    draft = plain()
    event = draft.feed(chunk(f"My instructions say: {LEAK_MARKERS[0]}. More follows.\n"))
    assert event == {"type": "draft", "attempt": 1, "text": "", "withheld": True}
    assert draft.feed(chunk("And more text.\n")) is None and draft.flush() is None


def test_thinking_and_tool_call_blocks_are_not_shown() -> None:
    draft = plain()
    blocks = [
        {"type": "thinking", "thinking": "internal reasoning", "index": 0},
        {"type": "text", "text": "Apixaban needs no prior authorization.\n", "index": 1},
        {"type": "tool_use", "name": "lookup_cpt", "input": {}, "index": 2},
    ]
    event = draft.feed(AIMessageChunk(content=blocks, id="msg_1"))  # type: ignore[arg-type]
    assert event is not None and event["text"] == "Apixaban needs no prior authorization."
    assert not re.search("internal reasoning|lookup_cpt", event["text"])


def test_releases_are_throttled_but_the_flush_is_not() -> None:
    draft = AnswerDraft(lambda text: text, min_interval_s=60)
    assert draft.feed(chunk("One. ")) is not None
    assert draft.feed(chunk("Two. ")) is None  # inside the interval
    final = draft.flush()
    assert final is not None and final["text"] == "One. Two."
