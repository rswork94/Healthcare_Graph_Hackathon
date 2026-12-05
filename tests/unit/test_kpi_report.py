"""The KPI report renders the committed evaluation results, with and without a load-test summary."""

from __future__ import annotations

import json
from typing import Any

from hcgraph.config import REPO_ROOT
from hcgraph.improvement.evaluation import render_kpi_report

RESULTS = REPO_ROOT / "tests" / "eval" / "results"

LOAD: dict[str, Any] = {
    "generated_at": "2026-12-06T00:00:00+00:00",
    "tool": "k6",
    "tools": ["k6", "JMeter"],
    "peak_vus": 1000,
    "p95_ms": 2100.0,
    "cache_hit_p95_ms": 180.0,
    "answer_modes": {"cache_exact": 900, "llm_fallback": 80, "extractive": 20},
    "breaker_opened": True,
    "ladder_steps_seen": ["normal", "elevated", "open"],
    "mock_llm": True,
    "note": "mock model, 2.5 s simulated model latency",
    "k6": {"peak_vus": 1000, "requests": 1000, "throughput_rps": 40.1, "p95_ms": 2100.0, "error_rate": 0.0},
    "jmeter": {
        "peak_vus": 300,
        "requests": 5000,
        "p95_ms": 900.0,
        "error_rate": 0.001,
        "by_thread_group": {
            "peak": {"requests": 4000, "p95_ms": 950.0, "error_rate": 0.0, "peak_threads": 300}
        },
    },
    "collector": [{"file": "collector_timeline_k6.jsonl", "polls": 90, "transitions": [{}]}],
}


def _main() -> dict[str, Any]:
    path = RESULTS / "live-test.json"
    if not path.exists():
        path = RESULTS / "mock-test.json"
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def test_without_a_load_test_the_latency_kpi_is_pending() -> None:
    text = render_kpi_report(_main())
    assert "pending the load test" in text
    assert "## Load test" not in text


def test_the_load_section_states_the_mock_model_and_every_run() -> None:
    text = render_kpi_report(_main(), load=LOAD)
    assert "| 4 | P95 latency at 1000 VUs; cache hits |" in text
    assert "**The model was the mock model**" in text
    assert "| k6 stress (50 -> 500 -> 1,000 VUs) | 1000 | 1,000 |" in text
    assert "| JMeter: peak | 300 | 4,000 |" in text
    assert "cache_exact 900 (90%)" in text
    assert "normal -> elevated -> open; breaker opened: yes" in text
