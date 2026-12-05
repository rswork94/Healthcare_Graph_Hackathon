from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from hcgraph.config import (
    DEFAULT_FLAGS,
    HYPERPARAMETER_REGISTRY,
    Hyperparameters,
    Settings,
    get_settings,
    load_flags,
    load_hyperparameters,
)


def test_defaults_are_the_case_study_values() -> None:
    hp = Hyperparameters()
    assert (hp.chunk_size_tokens, hp.chunk_overlap_tokens) == (500, 50)
    assert hp.max_hops == 2
    assert hp.prune_top_k_edges == 15
    assert hp.rrf_k == 60
    assert (hp.synthesis_temperature, hp.extraction_temperature) == (0.0, 0.1)
    assert hp.cache_cosine_threshold == 0.94


def test_committed_yaml_matches_defaults(repo_root: Path) -> None:
    assert load_hyperparameters(repo_root / "config" / "hyperparameters.yaml") == Hyperparameters()


@pytest.mark.parametrize(
    ("name", "bad"),
    [
        ("max_hops", 0),
        ("max_hops", 4),
        ("prune_top_k_edges", 4),
        ("rrf_k", 0),
        ("cache_cosine_threshold", 0.5),
        ("chunk_size_tokens", 100),
        ("synthesis_temperature", 1.5),
    ],
)
def test_out_of_range_values_are_rejected(name: str, bad: float) -> None:
    with pytest.raises(ValidationError):
        Hyperparameters.model_validate({name: bad})


def test_ranges_keep_overlap_below_chunk_size() -> None:
    size, overlap = (
        HYPERPARAMETER_REGISTRY["chunk_size_tokens"],
        HYPERPARAMETER_REGISTRY["chunk_overlap_tokens"],
    )
    assert overlap.maximum < size.minimum


def test_registry_covers_every_field_with_matching_bounds() -> None:
    assert set(HYPERPARAMETER_REGISTRY) == set(Hyperparameters.model_fields)
    spec = HYPERPARAMETER_REGISTRY["max_hops"]
    assert (spec.minimum, spec.maximum, spec.default) == (1, 3, 2)
    assert spec.per_request


def test_per_request_overrides_are_limited_and_range_checked() -> None:
    hp = Hyperparameters()
    assert hp.with_overrides(max_hops=3, rrf_k=None).max_hops == 3
    with pytest.raises(ValueError, match="not overridable"):
        hp.with_overrides(cache_cosine_threshold=0.9)
    with pytest.raises(ValidationError):
        hp.with_overrides(max_hops=9)


def test_snapshot_id_tracks_values() -> None:
    assert Hyperparameters().snapshot_id() == Hyperparameters().snapshot_id()
    assert Hyperparameters().snapshot_id() != Hyperparameters(max_hops=3).snapshot_id()


def test_unknown_flag_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "flags.yaml"
    path.write_text("not_a_flag: true\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown feature flags"):
        load_flags(path)


def test_flag_overrides_apply(tmp_path: Path) -> None:
    path = tmp_path / "flags.yaml"
    path.write_text("chaos: true\n", encoding="utf-8")
    flags = load_flags(path)
    assert flags.enabled("chaos") and not DEFAULT_FLAGS["chaos"]
    with pytest.raises(KeyError):
        flags.enabled("nope")


def test_shell_anthropic_base_url_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    """The developer shell may export ANTHROPIC_BASE_URL for other tools. We must not use it."""
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9/hijack")
    get_settings.cache_clear()
    assert get_settings().anthropic_base_url == "https://api.anthropic.com"


def test_tests_run_in_mock_mode_without_a_key() -> None:
    settings = get_settings()
    assert settings.mock_llm and settings.anthropic_api_key is None and settings.env == "test"


def test_prod_live_mode_requires_a_key() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, env="prod", mock_llm=False)  # type: ignore[call-arg]


def test_settings_built_directly_never_read_the_dotenv_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only ``get_settings`` names the dotenv file, so a test that builds ``Settings`` cannot load the key."""
    assert Settings.model_config.get("env_file") is None

    dotenv = tmp_path / ".env"
    dotenv.write_text("HCGRAPH_LLM_BUDGET_USD_PER_HOUR=1.25\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert Settings().llm_budget_usd_per_hour == 5.0
    assert Settings(_env_file=dotenv).llm_budget_usd_per_hour == 1.25  # type: ignore[call-arg]
