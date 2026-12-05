"""Versioned prompt files: ``prompts/<name>.v<N>.md``.

A prompt is identified by name, version number and content hash. The identity
goes into every trace and every cache key, so editing a prompt file without
bumping its version is still detected (the hash changes) and still retires
cached answers.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from hcgraph.config import get_settings

_FILENAME = re.compile(r"^(?P<name>[a-z][a-z0-9_]*)\.v(?P<version>\d+)\.md$")


@dataclass(frozen=True)
class Prompt:
    name: str
    version: int
    text: str
    content_hash: str

    @property
    def identity(self) -> str:
        """``v<N>:<hash-prefix>``, as stored in provenance records."""
        return f"v{self.version}:{self.content_hash[:10]}"


def _scan(prompts_dir: Path) -> dict[str, dict[int, Path]]:
    found: dict[str, dict[int, Path]] = {}
    if not prompts_dir.is_dir():
        return found
    for path in sorted(prompts_dir.iterdir()):
        match = _FILENAME.match(path.name)
        if match:
            found.setdefault(match["name"], {})[int(match["version"])] = path
    return found


@lru_cache(maxsize=64)
def _load(path: Path, name: str, version: int) -> Prompt:
    text = path.read_text(encoding="utf-8")
    return Prompt(
        name=name, version=version, text=text, content_hash=hashlib.sha256(text.encode()).hexdigest()
    )


def load_prompt(name: str, version: int | None = None, prompts_dir: Path | None = None) -> Prompt:
    """Load ``name`` at ``version`` (latest when omitted)."""
    directory = prompts_dir or get_settings().prompts_dir
    versions = _scan(directory).get(name)
    if not versions:
        raise FileNotFoundError(f"no prompt named {name!r} in {directory}")
    chosen = max(versions) if version is None else version
    if chosen not in versions:
        raise FileNotFoundError(f"prompt {name!r} has no version {chosen} (have {sorted(versions)})")
    return _load(versions[chosen], name, chosen)


def prompt_identities(prompts_dir: Path | None = None) -> dict[str, str]:
    """Latest identity of every prompt, for the version tuple."""
    directory = prompts_dir or get_settings().prompts_dir
    return {name: load_prompt(name, prompts_dir=directory).identity for name in sorted(_scan(directory))}
