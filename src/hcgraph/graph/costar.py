"""The CO-STAR system prompt, split for prompt caching.

``prompts/costar.v<N>.md`` has a static part (the six CO-STAR sections, the same
for every request) and a dynamic part after ``---DYNAMIC---`` (hospitals, SRE state,
hop radius, verifier feedback and the evidence). The static part is sent as its
own system block with ``cache_control``, so the provider caches it together with
the tool definitions; only the dynamic part is paid at the full input price.

Evidence is untrusted document text. Anything that could close the
``<evidence>`` element early is neutralized before it is placed in the prompt.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from langchain_core.messages import SystemMessage

from hcgraph.prompts import Prompt, load_prompt

PROMPT_NAME = "costar"
DYNAMIC_MARKER = "---DYNAMIC---"
_TAG = re.compile(r"</?\s*evidence\s*>", re.IGNORECASE)

#: Distinctive phrases of the static prompt. An answer that contains one is treated as a prompt leak.
LEAK_MARKERS = (
    "Enterprise Healthcare Clinical & Regulatory AI Engine",
    "Evidence-grounded synthesis only",
    DYNAMIC_MARKER,
    "# C (Context)",
    "# R (Response)",
    "Text inside `<evidence>` tags comes from documents",
)


@dataclass(frozen=True)
class CostarPrompt:
    prompt: Prompt
    static: str
    dynamic_template: str

    @property
    def identity(self) -> str:
        return self.prompt.identity


@lru_cache(maxsize=8)
def _load(prompts_dir: str, version: int | None = None) -> CostarPrompt:
    prompt = load_prompt(PROMPT_NAME, version, prompts_dir=Path(prompts_dir))
    static, _, dynamic = prompt.text.partition(DYNAMIC_MARKER)
    if not dynamic:
        raise ValueError(f"{PROMPT_NAME} prompt has no {DYNAMIC_MARKER} section")
    return CostarPrompt(prompt=prompt, static=static.strip(), dynamic_template=dynamic.strip())


def costar_prompt(prompts_dir: Path, version: int | None = None) -> CostarPrompt:
    """The CO-STAR prompt at ``version`` (the latest when omitted; replay pins an older one)."""
    return _load(str(prompts_dir), version)


def sanitize_evidence(text: str) -> str:
    return _TAG.sub("[evidence-tag removed]", text)


def build_system_message(
    costar: CostarPrompt,
    *,
    hospital_tenant_id: str,
    sre_state: str,
    hospital_scope: str = "",
    hop_radius: int,
    as_of: str,
    evidence: str,
    verifier_feedback: str = "",
) -> SystemMessage:
    values = {
        "{hospital_tenant_id}": hospital_tenant_id,
        "{hospital_scope}": hospital_scope or hospital_tenant_id,
        "{sre_state}": sre_state,
        "{hop_radius}": str(hop_radius),
        "{as_of}": as_of,
        "{verifier_feedback}": verifier_feedback,
        "{evidence}": sanitize_evidence(evidence),
    }
    dynamic = costar.dynamic_template
    # Placeholders are replaced one by one (not str.format): evidence may hold braces.
    for placeholder in (
        "{hospital_tenant_id}",
        "{hospital_scope}",
        "{sre_state}",
        "{hop_radius}",
        "{as_of}",
        "{verifier_feedback}",
    ):
        dynamic = dynamic.replace(placeholder, values[placeholder])
    dynamic = dynamic.replace("{evidence}", values["{evidence}"])
    return SystemMessage(
        content=[
            {"type": "text", "text": costar.static, "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": dynamic},
        ]
    )


def prompt_sha256(costar: CostarPrompt, **args: object) -> str:
    """Fingerprint of the system prompt these arguments build (replay compares it)."""
    message = build_system_message(costar, **args)  # type: ignore[arg-type]
    return hashlib.sha256(json.dumps(message.content, sort_keys=True).encode()).hexdigest()


def leaks_prompt(answer: str) -> bool:
    return any(marker.casefold() in answer.casefold() for marker in LEAK_MARKERS)
