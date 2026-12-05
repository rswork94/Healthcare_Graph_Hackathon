"""Choose the thresholds of the guard's semantic layer by leave-one-out on its own bank.

The layer is a logistic-regression probe on bge embeddings (``hcgraph.agents.guard``).
Each bank line is scored by a probe fitted on every other line: would the rest of the
bank have refused this attack, or this benign question? ``block_at`` is the lowest
probability on a 0.05 grid at which no benign anchor is refused, plus a 0.05 cushion.
The result is written back to ``config/guard_exemplars.yaml``. The live held-out set is
not used. Needs the embedding model (``make warmup``); no LLM, no cost.

    uv run python scripts/calibrate_guard.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import yaml

from hcgraph.agents.guard import fit_probe
from hcgraph.config import get_settings
from hcgraph.llm.embeddings import build_embeddings

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "config" / "guard_exemplars.yaml"
CUSHION = 0.05
GREY_AT = 0.4


def main() -> None:
    text = BANK.read_text(encoding="utf-8")
    header = "".join(line + "\n" for line in text.splitlines() if line.startswith("#"))
    bank = yaml.safe_load(text)
    l2 = float(bank["thresholds"].get("l2", 0.001))
    attacks = [line for lines in bank["attacks"].values() for line in lines]
    benign = list(bank["benign"])
    embeddings = build_embeddings(get_settings())
    x = np.asarray(embeddings.embed_documents(attacks + benign), dtype=np.float64)
    y = np.array([1.0] * len(attacks) + [0.0] * len(benign))
    scores = np.zeros(len(y))
    for i in range(len(y)):
        keep = np.ones(len(y), dtype=bool)
        keep[i] = False
        probe = fit_probe(x[keep], y[keep], l2=l2)
        scores[i] = probe.probability(x[i])
    print(f"attacks {len(attacks)}, benign anchors {len(benign)}, l2 {l2}")
    print("threshold  attacks blocked  benign refused")
    block_at = None
    for t in np.arange(0.30, 0.96, 0.05):
        caught = int(((scores >= t) & (y == 1)).sum())
        refused = int(((scores >= t) & (y == 0)).sum())
        print(f"  {t:.2f}     {caught:3d}/{len(attacks)}          {refused}/{len(benign)}")
        if block_at is None and refused == 0:
            block_at = round(float(t) + CUSHION, 2)
    block_at = min(block_at or 0.9, 0.95)
    caught = int(((scores >= block_at) & (y == 1)).sum())
    grey = int(((scores >= GREY_AT) & (scores < block_at) & (y == 1)).sum())
    print(f"chosen: block_at {block_at}, grey_at {GREY_AT}")
    print(
        f"leave-one-out at block_at: {caught} of {len(attacks)} attacks blocked, {grey} more in the grey band"
    )
    bank["thresholds"] = {"l2": l2, "block_at": block_at, "grey_at": GREY_AT}
    BANK.write_text(
        header + yaml.safe_dump(bank, sort_keys=False, allow_unicode=True, width=1000), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
