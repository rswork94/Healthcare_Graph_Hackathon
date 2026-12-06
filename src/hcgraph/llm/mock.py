"""A deterministic stand-in for Claude in mock mode: no network, no key, no cost.

It reads the evidence block of the CO-STAR prompt and answers with cited
sentences built from the graph facts that best match the question, the way a
careful model would. When tools are bound and the question carries a code it
cannot see in the evidence, it calls a terminology tool first, so the
model-initiated tool path runs in mock mode too.

It is not a language model and makes no attempt to sound like one. It exists so
that tests, a keyless clone and the load test exercise every node of the graph.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncIterator, Sequence
from typing import Any

from langchain_anthropic.chat_models import convert_to_anthropic_tool
from langchain_core.callbacks import AsyncCallbackManagerForLLMRun, CallbackManagerForLLMRun
from langchain_core.language_models import LanguageModelInput
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool

from hcgraph.schemas.ontology import relation_phrase

MOCK_MODEL_ID = "mock-claude"

FACT_LINE = re.compile(
    r"^\[F(?P<n>\d+)\] (?P<head>.+?) \((?P<ht>[A-Za-z]+)\) -\[(?P<rel>[A-Z_]+)\]-> (?P<tail>.+?) "
    r"\((?P<tt>[A-Za-z]+)\)(?: \| (?P<attrs>.*?))? \| (?P<cite>\[Source: [^\]]+\])$"
)
#: A line of the "Source hospitals" list that ends the evidence for an admin (ADR 0013).
HOSPITAL_LINE = re.compile(r"^- (?P<doc>[A-Za-z0-9._-]+): (?P<hospital>.+)$")
_CITED_DOC = re.compile(r"\[Source: (?P<doc>[^|\]]+?) \|")
_WORD = re.compile(r"[a-z0-9][a-z0-9/-]+")
_ICD = re.compile(r"\b[A-TV-Z]\d{2}\.[0-9A-Z]{1,4}\b")
_CPT = re.compile(r"\b(?:CPT\s*)?(\d{5})\b")
_STOP = frozenset(
    [
        "the", "a", "an", "of", "and", "or", "for", "with", "in", "on", "to", "is", "are", "what",
        "which", "does", "do", "how", "when", "should", "be", "by", "under", "from", "as", "at", "this",
        "that", "it", "its", "can", "there", "any", "if", "patient", "patients",
    ]
)  # fmt: skip


def _text(message: BaseMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    return " ".join(str(b.get("text", "")) if isinstance(b, dict) else str(b) for b in content)


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.casefold()) if w not in _STOP}


def _clip(text: str, limit: int = 160) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(",;:")


class MockChatModel(BaseChatModel):
    """Answers from the evidence in its prompt. ``latency_ms`` simulates model time."""

    latency_ms: int = 0
    max_facts: int = 6
    model: str = MOCK_MODEL_ID

    @property
    def _llm_type(self) -> str:
        return "hcgraph-mock"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> Runnable[LanguageModelInput, AIMessage]:
        specs = [convert_to_anthropic_tool(t) if isinstance(t, BaseTool) else t for t in tools]
        return self.bind(tools=specs, **kwargs)

    # --- answering ------------------------------------------------------------

    def _answer(self, messages: list[BaseMessage], tools: list[dict[str, Any]] | None) -> AIMessage:
        system = "\n".join(_text(m) for m in messages if isinstance(m, SystemMessage))
        question = next((_text(m) for m in reversed(messages) if isinstance(m, HumanMessage)), "")
        tool_results = [m for m in messages if isinstance(m, ToolMessage)]
        tool_names = {str(t["name"]) for t in tools or []}

        if tools and not tool_results:
            call = self._tool_call(question, system, tool_names)
            if call is not None:
                return AIMessage(
                    content="", tool_calls=[call], usage_metadata=self._usage(system, question, "")
                )

        facts = [m for line in system.splitlines() if (m := FACT_LINE.match(line.strip()))]
        wanted = _words(question)

        def score(m: re.Match[str]) -> float:
            ends = len(wanted & _words(f"{m['head']} {m['tail']}"))
            relation = len(wanted & _words(m["rel"].replace("_", " ")))
            details = len(wanted & _words(m["attrs"] or ""))
            # Facts are listed best first (path edges, then by fused rank), so order breaks ties.
            return 3.0 * ends + 1.5 * relation + 0.75 * details - 0.05 * int(m["n"])

        ranked = sorted(facts, key=lambda m: (-score(m), int(m["n"])))
        chosen = [m for m in ranked if wanted & _words(f"{m['head']} {m['tail']}")][: self.max_facts]
        if not chosen:
            chosen = ranked[: min(3, len(ranked))]
        if not chosen:
            text = (
                "The retrieved evidence does not contain the information needed to answer this question. "
                "No graph facts matched the entities in the question."
            )
            return AIMessage(content=text, usage_metadata=self._usage(system, question, text))

        hospitals = self._hospitals(system)
        sentences: list[str] = []
        for m in chosen:
            details = f" ({_clip(m['attrs'])})" if m["attrs"] else ""
            body = f"{m['head']} {relation_phrase(m['rel'])} {m['tail']}{details}"
            cited = _CITED_DOC.match(m["cite"])
            hospital = hospitals.get(cited["doc"]) if cited else None
            if hospital:
                # Evidence from several hospitals: say whose rule it is, as the prompt asks.
                body = f"at {hospital}, {body}"
            sentences.append(f"{body[:1].upper()}{body[1:]} {m['cite']}.")
        lead = sentences[0]
        rest = "\n".join(f"- {s}" for s in sentences[1:])
        text = lead + ("\n\nSupporting chain:\n" + rest if rest else "")
        text += "\n\nCaveat: protocol-level summary of the cited documents; apply clinical judgement."
        return AIMessage(content=text, usage_metadata=self._usage(system, question, text))

    @staticmethod
    def _hospitals(system: str) -> dict[str, str]:
        """Document -> hospital from the "Source hospitals" list; the shared library is no hospital's."""
        _, found, legend = system.partition("## Source hospitals")
        if not found:
            return {}
        out: dict[str, str] = {}
        for line in legend.splitlines():
            m = HOSPITAL_LINE.match(line.strip())
            if m and not m["hospital"].startswith("shared library"):
                out[m["doc"]] = m["hospital"]
        return out

    @staticmethod
    def _tool_call(question: str, system: str, tool_names: set[str]) -> dict[str, Any] | None:
        icd = _ICD.search(question)
        if icd and "lookup_icd10" in tool_names and icd.group(0) not in system:
            return {"name": "lookup_icd10", "args": {"code_or_term": icd.group(0)}, "id": "mock_call_icd10"}
        cpt = _CPT.search(question)
        if cpt and "lookup_cpt" in tool_names and cpt.group(1) not in system:
            return {"name": "lookup_cpt", "args": {"code_or_term": cpt.group(1)}, "id": "mock_call_cpt"}
        if "rxnorm" in question.casefold() and "lookup_rxnorm" in tool_names:
            words = [w for w in _WORD.findall(question.casefold()) if len(w) > 5 and w not in _STOP]
            if words:
                return {"name": "lookup_rxnorm", "args": {"name": words[-1]}, "id": "mock_call_rxnorm"}
        return None

    @staticmethod
    def _usage(system: str, question: str, answer: str) -> Any:
        prompt = (len(system) + len(question)) // 4
        output = len(answer) // 4
        return {"input_tokens": prompt, "output_tokens": output, "total_tokens": prompt + output}

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        message = self._answer(messages, kwargs.get("tools"))
        message.response_metadata = {"model": self.model, "stop_reason": "end_turn"}
        return ChatResult(generations=[ChatGeneration(message=message)])

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        if self.latency_ms:
            await asyncio.sleep(self.latency_ms / 1000)
        return self._generate(messages, stop, None, **kwargs)

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        """The same answer in word-sized chunks, the way a live model streams it.

        ``latency_ms`` is spread over the stream: a third before the first chunk, the rest
        across the words, so the load test's simulated model time is unchanged.
        """
        message = self._answer(messages, kwargs.get("tools"))
        metadata = {"model": self.model, "stop_reason": "end_turn"}
        if message.tool_calls:
            if self.latency_ms:
                await asyncio.sleep(self.latency_ms / 1000)
            chunks = [
                {"name": c["name"], "args": json.dumps(c["args"]), "id": c["id"], "index": i}
                for i, c in enumerate(message.tool_calls)
            ]
            yield ChatGenerationChunk(
                message=AIMessageChunk(
                    content="",
                    tool_call_chunks=chunks,
                    usage_metadata=message.usage_metadata,
                    response_metadata={**metadata, "stop_reason": "tool_use"},
                )
            )
            return
        text = message.content if isinstance(message.content, str) else ""
        words = re.findall(r"\S+\s*|\s+", text)
        first = self.latency_ms / 3000 if self.latency_ms else 0.0
        step = (self.latency_ms / 1000 - first) / max(1, len(words)) if self.latency_ms else 0.0
        if first:
            await asyncio.sleep(first)
        for i, word in enumerate(words):
            last = i == len(words) - 1
            yield ChatGenerationChunk(
                message=AIMessageChunk(
                    content=word,
                    usage_metadata=message.usage_metadata if last else None,
                    response_metadata=metadata if last else {},
                )
            )
            if step:
                await asyncio.sleep(step)
