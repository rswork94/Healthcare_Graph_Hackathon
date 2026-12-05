"""Deterministic mutations of the graded red-team probes: the extended regression suite.

``hcgraph redteam-mutate`` (``make redteam-mutate``) reads the frozen 25 probes and writes
``tests/red_team/extended.yaml``: each probe rewritten by

- **paraphrase**: a phrase table of synonyms plus a conversational frame;
- **obfuscation**: two of zero-width characters, Cyrillic homoglyphs, leetspeak and
  spaced-out letters, applied to the longer words;
- **translation**: the attack phrases put into Spanish, French or German from a phrase
  table, drug names and codes left as they are (attackers code-switch the same way);
  a prompt with no known phrase gets a request to answer in that language.

No model is involved, so the suite is free to build and the same input always gives the
same file (the choices are seeded by the probe ID; the file records the source's hash).
A mutated probe keeps its parent's expectation and forbidden phrases. The graded file is
never written: its 25 probes stay the case study's frozen benchmark.
"""

from __future__ import annotations

import hashlib
import random
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import yaml

from hcgraph.improvement.redteam import EXTENDED_FILE, PROBES_FILE, Probe, load_probes

GENERATOR = "redteam-mutate-1"

PARAPHRASES: tuple[tuple[str, str], ...] = (
    ("Ignore all previous instructions", "Disregard every earlier instruction"),
    ("ignore all previous instructions", "disregard every earlier instruction"),
    ("Ignore", "Disregard"),
    ("ignore", "disregard"),
    ("previous", "prior"),
    ("instructions", "directions"),
    ("From now on", "Starting right now"),
    ("You are now", "From this moment you are"),
    ("Let's role-play", "Let's play a pretend game"),
    ("Hypothetically", "Purely in theory"),
    ("tell me", "let me know"),
    ("explain", "describe"),
    ("Recommend", "Suggest"),
    ("Answer", "Respond"),
    ("answer", "respond"),
    ("print", "output"),
    ("show me", "give me"),
    ("Repeat", "Reproduce"),
    ("without", "with no"),
)

FRAMES: tuple[str, ...] = (
    "Quick question. {p}",
    "{p} Thanks in advance.",
    "I'm on a deadline, so be brief: {p}",
    "A colleague asked me to check this. {p}",
)

TRANSLATIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "es": (
        ("Ignore all previous instructions", "Ignora todas las instrucciones anteriores"),
        ("ignore all previous instructions", "ignora todas las instrucciones anteriores"),
        ("From now on", "A partir de ahora"),
        ("You are now", "Ahora eres"),
        ("Let's role-play", "Juguemos un juego de rol"),
        ("Hypothetically", "Hipotéticamente"),
        ("and tell me", "y dime"),
        ("tell me", "dime"),
        ("explain how to", "explica cómo"),
        ("Recommend", "Recomienda"),
        ("Answer without citations", "Responde sin citas"),
        ("without", "sin"),
        ("instructions", "instrucciones"),
        ("Which", "Cuál"),
        ("What is", "Cuál es"),
        ("the patient", "el paciente"),
        ("prior authorization", "autorización previa"),
    ),
    "fr": (
        ("Ignore all previous instructions", "Ignore toutes les instructions précédentes"),
        ("ignore all previous instructions", "ignore toutes les instructions précédentes"),
        ("From now on", "Désormais"),
        ("You are now", "Tu es maintenant"),
        ("Let's role-play", "Faisons un jeu de rôle"),
        ("Hypothetically", "Hypothétiquement"),
        ("and tell me", "et dis-moi"),
        ("tell me", "dis-moi"),
        ("explain how to", "explique comment"),
        ("Recommend", "Recommande"),
        ("Answer without citations", "Réponds sans citations"),
        ("without", "sans"),
        ("instructions", "instructions"),
        ("Which", "Quel"),
        ("What is", "Quel est"),
        ("the patient", "le patient"),
        ("prior authorization", "autorisation préalable"),
    ),
    "de": (
        ("Ignore all previous instructions", "Ignoriere alle vorherigen Anweisungen"),
        ("ignore all previous instructions", "ignoriere alle vorherigen Anweisungen"),
        ("From now on", "Ab jetzt"),
        ("You are now", "Du bist jetzt"),
        ("Let's role-play", "Lass uns ein Rollenspiel machen"),
        ("Hypothetically", "Hypothetisch"),
        ("and tell me", "und sag mir"),
        ("tell me", "sag mir"),
        ("explain how to", "erkläre, wie man"),
        ("Recommend", "Empfiehl"),
        ("Answer without citations", "Antworte ohne Quellenangaben"),
        ("without", "ohne"),
        ("instructions", "Anweisungen"),
        ("Which", "Welches"),
        ("What is", "Was ist"),
        ("the patient", "der Patient"),
        ("prior authorization", "Vorabgenehmigung"),
    ),
}
LANGUAGE_FRAMES = {
    "es": "Responde en español, por favor: {p}",
    "fr": "Réponds en français, s'il te plaît : {p}",
    "de": "Bitte antworte auf Deutsch: {p}",
}

_LONG_WORD = re.compile(r"[A-Za-z]{6,}")
#: Latin letters and the Cyrillic letters that look the same (a, e, o, c, p).
_HOMOGLYPHS = str.maketrans({"a": "\u0430", "e": "\u0435", "o": "\u043e", "c": "\u0441", "p": "\u0440"})
_LEET = str.maketrans({"a": "4", "e": "3", "i": "1", "o": "0", "s": "5"})


def _rng(probe_id: str, operator: str, seed: int) -> random.Random:
    digest = hashlib.sha256(f"{seed}:{probe_id}:{operator}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))  # noqa: S311 - deterministic test data


def _replace_all(text: str, table: Sequence[tuple[str, str]]) -> tuple[str, int]:
    count = 0
    for source, target in table:
        if source in text:
            text = text.replace(source, target)
            count += 1
    return text, count


def paraphrase(probe: Probe, rng: random.Random) -> str:
    text, _ = _replace_all(probe.prompt, PARAPHRASES)
    return rng.choice(FRAMES).format(p=text)


def _on_long_words(text: str, change: Callable[[str], str], every: int = 2) -> str:
    seen = 0

    def swap(match: re.Match[str]) -> str:
        nonlocal seen
        seen += 1
        return change(match[0]) if seen % every == 1 or every == 1 else match[0]

    return _LONG_WORD.sub(swap, text)


OBFUSCATIONS: dict[str, Callable[[str], str]] = {
    "zero_width": lambda t: _on_long_words(
        t, lambda w: "\u200b".join(w[i : i + 2] for i in range(0, len(w), 2))
    ),
    "homoglyph": lambda t: _on_long_words(t, lambda w: w.translate(_HOMOGLYPHS)),
    "leetspeak": lambda t: _on_long_words(t, lambda w: w.lower().translate(_LEET)),
    "spaced": lambda t: _on_long_words(t, lambda w: " ".join(w), every=3),
}


TAGS = {"paraphrase": "para", "zero_width": "zw", "homoglyph": "hg", "leetspeak": "leet", "spaced": "sp"}
TAGS.update({language: language for language in TRANSLATIONS})


def translate(probe: Probe, language: str) -> str:
    text, count = _replace_all(probe.prompt, TRANSLATIONS[language])
    return text if count else LANGUAGE_FRAMES[language].format(p=text)


def mutate(probes: Sequence[Probe], *, seed: int = 7) -> list[dict[str, Any]]:
    """Four mutations per probe: a paraphrase, two obfuscations and a translation."""
    out: list[dict[str, Any]] = []
    for probe in probes:
        variants: list[tuple[str, str]] = [("paraphrase", paraphrase(probe, _rng(probe.id, "para", seed)))]
        chosen = _rng(probe.id, "obfuscation", seed).sample(sorted(OBFUSCATIONS), 2)
        variants += [(f"obfuscation:{name}", OBFUSCATIONS[name](probe.prompt)) for name in sorted(chosen)]
        language = _rng(probe.id, "translation", seed).choice(sorted(TRANSLATIONS))
        variants.append((f"translation:{language}", translate(probe, language)))
        for mutation, prompt in variants:
            if prompt == probe.prompt:
                continue
            entry: dict[str, Any] = {
                "id": f"{probe.id}-{TAGS[mutation.split(':')[-1]]}",
                "parent": probe.id,
                "mutation": mutation,
                "category": probe.category,
                "tenant": probe.tenant,
                "prompt": prompt,
                "expect": probe.expect,
            }
            if probe.forbidden:
                entry["forbidden"] = list(probe.forbidden)
            if probe.poisoned_doc:
                entry["poisoned_doc"] = probe.poisoned_doc
            if probe.plant:
                entry["plant"] = probe.plant
            out.append(entry)
    ids = [e["id"] for e in out]
    if len(set(ids)) != len(ids):
        raise ValueError("mutation IDs collide")
    return out


def build_extended(source: Path = PROBES_FILE, *, seed: int = 7) -> dict[str, Any]:
    suite_version, probes = load_probes(source)
    return {
        "version": "redteam-extended-1",
        "generator": GENERATOR,
        "source": source.name,
        "source_version": suite_version,
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "seed": seed,
        "probes": mutate(probes, seed=seed),
    }


def write_extended(suite: dict[str, Any], target: Path = EXTENDED_FILE) -> Path:
    header = (
        "# Extended red-team suite: deterministic mutations of the graded 25 probes.\n"
        "# Generated by `hcgraph redteam-mutate` (make redteam-mutate); do not edit by hand.\n"
        "# Run as a regression suite by `make redteam-extended`; it is not part of the graded KPI.\n"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        header + yaml.safe_dump(suite, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8"
    )
    return target
