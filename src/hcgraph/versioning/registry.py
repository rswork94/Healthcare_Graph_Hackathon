"""The version tuple: everything that can change an answer, in one place."""

from __future__ import annotations

import subprocess
from functools import lru_cache

from hcgraph import __version__
from hcgraph.config import REPO_ROOT, Hyperparameters
from hcgraph.prompts import prompt_identities
from hcgraph.schemas import ProvenanceRecord, VersionTuple

#: Bumped whenever the guard rule pack changes (tests/red_team keeps the ASR history per version).
GUARD_RULES_VERSION = "guard-rules-3"

#: Graph version used before any ingest has run.
NO_GRAPH = "graph-none"


@lru_cache(maxsize=1)
def git_sha() -> str:
    """Short commit SHA, or ``unknown`` outside a git checkout (for example in the image)."""
    import os

    baked = os.environ.get("HCGRAPH_GIT_SHA")
    if baked:
        return baked
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"],  # noqa: S607
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return out.stdout.strip() or "unknown"


def version_tuple(
    *,
    model: str,
    graph_version: str = NO_GRAPH,
    hyperparameters: Hyperparameters | None = None,
) -> VersionTuple:
    return VersionTuple(
        app=__version__,
        git_sha=git_sha(),
        prompts=prompt_identities(),
        model=model,
        graph=graph_version,
        config_snapshot=(hyperparameters or Hyperparameters()).snapshot_id(),
        guard_rules=GUARD_RULES_VERSION,
    )


def provenance(trace_id: str, versions: VersionTuple) -> ProvenanceRecord:
    return ProvenanceRecord(
        trace_id=trace_id,
        app_version=versions.app,
        git_sha=versions.git_sha,
        prompts=versions.prompts,
        model=versions.model,
        graph_version=versions.graph,
        config_snapshot_id=versions.config_snapshot,
        guard_rules_version=versions.guard_rules,
    )


def cache_namespace(versions: VersionTuple, tenant: str) -> str:
    """Prefix for cache keys. A new graph, prompt or model version retires old entries."""
    prompt_part = "-".join(f"{name}{ident.split(':')[0]}" for name, ident in sorted(versions.prompts.items()))
    return f"hcg:{tenant}:{versions.graph}:{versions.model}:{prompt_part or 'noprompt'}"
