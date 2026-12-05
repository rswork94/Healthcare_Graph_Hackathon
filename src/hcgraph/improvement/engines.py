"""Query engines built for one evaluation: a champion, a challenger, a pinned graph version.

The served engine follows the version registry and the live configuration. An
evaluation needs an engine that serves something else on purpose (a candidate
graph version, a challenger prompt or configuration, the versions a past trace
was answered with) without touching what users are served. Each one is built,
started, used and closed here, with its own caches, so nothing leaks between them.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from hcgraph.config import FeatureFlags, Hyperparameters, Settings, load_flags, load_hyperparameters
from hcgraph.graph.costar import costar_prompt
from hcgraph.graph.engine import QueryEngine


@asynccontextmanager
async def scoped_engine(
    settings: Settings,
    *,
    tenants: list[str],
    hyperparameters: Hyperparameters | None = None,
    flags: FeatureFlags | None = None,
    pins: dict[str, str] | None = None,
    override_seq: dict[str, int] | None = None,
    prompts_dir: Path | None = None,
    costar_version: int | None = None,
) -> AsyncIterator[QueryEngine]:
    cfg = settings.model_copy(update={"prompts_dir": prompts_dir}) if prompts_dir is not None else settings
    engine = QueryEngine(
        cfg,
        hyperparameters or load_hyperparameters(cfg.hyperparameters_file),
        flags or load_flags(cfg.flags_file),
        run_background=False,
    )
    engine.pinned_versions.update(pins or {})
    engine.pinned_overrides.update(override_seq or {})
    if costar_version is not None:
        engine.costar = costar_prompt(cfg.prompts_dir, costar_version)
        engine.prompt_ids = {**engine.prompt_ids, "costar": engine.costar.identity}
    await engine.start(tenants)
    try:
        yield engine
    finally:
        await engine.close()
