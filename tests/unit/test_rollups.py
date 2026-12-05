"""Telemetry rollups: the per-request reading agrees with the dashboard summary, and windows are exact."""

from __future__ import annotations

import random
from collections import Counter

import pytest

from hcgraph.storage.telemetry import BUCKET_S, Rollups, _Bucket

NOW = 1_800_000_000.0


def _filled(seed: int = 3, count: int = 400) -> Rollups:
    rng = random.Random(seed)
    rollups = Rollups()
    start = int((NOW - count * BUCKET_S) // BUCKET_S) * BUCKET_S
    for i in range(count):
        bucket = _Bucket(start=start + i * BUCKET_S)
        bucket.requests = rng.randint(0, 50)
        hits = rng.randint(0, bucket.requests)
        refused = rng.randint(0, bucket.requests - hits)
        bucket.modes = Counter(
            {"cache_exact": hits, "refused": refused, "llm_primary": bucket.requests - hits - refused}
        )
        bucket.faith_n = rng.randint(0, 5)
        bucket.faith_sum = bucket.faith_n * rng.random()
        bucket.recall_n = rng.randint(0, 5)
        bucket.recall_sum = bucket.recall_n * rng.random()
        rollups._buckets.append(bucket)
    return rollups


@pytest.mark.parametrize("window_s", [10, 60, 300, 3600, 100_000])
def test_light_reports_what_summary_reports(window_s: int) -> None:
    rollups = _filled()
    light = rollups.light(window_s, now=NOW)
    summary = rollups.summary(window_s, now=NOW)
    for field in ("requests", "throughput_rps", "cache_hit_ratio", "faithfulness", "context_recall"):
        assert light[field] == summary[field], field


@pytest.mark.parametrize("window_s", [5, 10, 25, 60, 300, 3600, 100_000])
@pytest.mark.parametrize("offset", [0.0, 3.0, -1234.0])
def test_the_window_stops_early_but_matches_a_full_scan(window_s: int, offset: float) -> None:
    rollups = _filled()
    end = NOW + offset
    full_scan = [b for b in rollups._buckets if end - window_s <= b.start + BUCKET_S and b.start <= end]
    assert rollups._window(window_s, end) == full_scan
