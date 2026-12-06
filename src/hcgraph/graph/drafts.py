"""The answer as it is being written: token chunks from the reason node, made safe to show.

The model streams its answer before ``citation_verify`` and ``phi_scrub_out`` have run, so what
reaches the browser is held to the same output checks, a sentence at a time:

- text is released only up to the last sentence or line break, so an identifier is never shown
  half-written (the PHI scrubber needs the whole token to recognise it);
- every release re-scrubs the whole draft so far and sends it whole (the browser replaces its
  copy), so a later sentence that makes an earlier span recognisable redacts that span too;
- a draft that starts to quote the system prompt is withheld for the rest of that attempt.

Each model message is one *attempt*: a tool round or the verifier's retry starts a new one,
and the browser clears its draft. The verified answer in the final ``response`` event always
replaces the draft.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessageChunk

from hcgraph.graph.costar import leaks_prompt

#: Where a draft may be cut: a sentence end followed by a space (not "2.5 mg"), or a line break.
_BOUNDARY = re.compile(r"[.!?]\s|\n")
#: At most one draft event per interval (the final flush is always sent).
MIN_INTERVAL_S = 0.05


def chunk_text(chunk: AIMessageChunk) -> str:
    """The visible text of a chunk: text blocks only (thinking and tool-call blocks are skipped)."""
    content = chunk.content
    if isinstance(content, str):
        return content
    parts: list[str] = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(str(block.get("text", "")))
    return "".join(parts)


class AnswerDraft:
    """Feeds on the reason node's chunks; returns draft events ready to send, or ``None``."""

    def __init__(self, scrub: Callable[[str], str], min_interval_s: float = MIN_INTERVAL_S) -> None:
        self.scrub = scrub
        self.min_interval_s = min_interval_s
        self.attempt = 0
        self.message_id: str | None = None
        self.raw = ""
        self.released = 0
        self.sent = ""
        self.withheld = False
        self.last_sent = 0.0
        self.events = 0

    def feed(self, chunk: AIMessageChunk) -> dict[str, Any] | None:
        if chunk.id != self.message_id or self.attempt == 0:
            self.message_id = chunk.id
            self.attempt += 1
            self.raw, self.released, self.sent, self.withheld = "", 0, "", False
        self.raw += chunk_text(chunk)
        if self.withheld:
            return None
        cut = 0
        for match in _BOUNDARY.finditer(self.raw, self.released):
            cut = match.end()
        if cut <= self.released or time.monotonic() - self.last_sent < self.min_interval_s:
            return None
        return self._release(cut)

    def flush(self) -> dict[str, Any] | None:
        """The reason node finished: release whatever is left of the last attempt."""
        if self.attempt == 0 or self.withheld or len(self.raw) <= self.released:
            return None
        return self._release(len(self.raw))

    def _release(self, cut: int) -> dict[str, Any] | None:
        self.released = cut
        text = self.raw[:cut]
        if leaks_prompt(text):
            self.withheld = True
            self.sent = ""
            return self._event("", withheld=True)
        scrubbed = self.scrub(text).strip()
        if not scrubbed or scrubbed == self.sent:
            return None
        self.sent = scrubbed
        return self._event(scrubbed)

    def _event(self, text: str, *, withheld: bool = False) -> dict[str, Any]:
        self.last_sent = time.monotonic()
        self.events += 1
        event: dict[str, Any] = {"type": "draft", "attempt": self.attempt, "text": text}
        if withheld:
            event["withheld"] = True
        return event
