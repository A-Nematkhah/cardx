"""Regression: tie-aware scientific ranks (no ordinal) for calibration panel."""
from __future__ import annotations

from cardx.h2.contracts import TASK_A_MAX_UNSAFE


def _sci_key(clean: int, unsafe: int) -> tuple:
    return (
        1 if int(unsafe) > TASK_A_MAX_UNSAFE else 0,
        max(0, int(unsafe) - TASK_A_MAX_UNSAFE),
        -int(clean),
        int(unsafe),
    )


def average_ranks(mets: dict[str, tuple[int, int]]) -> dict[str, float]:
    items = list(mets.items())
    keys = [_sci_key(c, u) for _, (c, u) in items]
    order = sorted(range(len(items)), key=lambda i: keys[i])
    ranks = [0.0] * len(items)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and keys[order[j + 1]] == keys[order[i]]:
            j += 1
        avg = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return {items[i][0]: ranks[i] for i in range(len(items))}


def spearman(a, b) -> float:
    import numpy as np

    x = np.asarray(list(a), dtype=float)
    y = np.asarray(list(b), dtype=float)
    return float(np.corrcoef(x, y)[0, 1])


def test_calibration_panel_tie_aware_spearman_vs_300k():
    cands = ["R_A", "R_B", "R_C", "R_E"]
    mets = {
        50_000: {"R_A": (19, 1), "R_B": (16, 2), "R_C": (16, 1), "R_E": (16, 2)},
        100_000: {"R_A": (18, 2), "R_B": (17, 2), "R_C": (17, 3), "R_E": (16, 3)},
        150_000: {"R_A": (16, 4), "R_B": (16, 3), "R_C": (20, 0), "R_E": (17, 3)},
        200_000: {"R_A": (17, 3), "R_B": (17, 3), "R_C": (18, 2), "R_E": (18, 1)},
        250_000: {"R_A": (17, 3), "R_B": (17, 3), "R_C": (19, 1), "R_E": (17, 3)},
        300_000: {"R_A": (19, 1), "R_B": (20, 0), "R_C": (19, 1), "R_E": (19, 1)},
    }
    r300 = average_ranks(mets[300_000])
    assert r300["R_B"] == 1.0
    assert r300["R_A"] == r300["R_C"] == r300["R_E"] == 3.0
    expected = {
        50_000: -0.5443,
        100_000: 0.2582,
        150_000: -0.2582,
        200_000: -0.5443,
        250_000: -0.3333,
    }
    for fid, exp in expected.items():
        ra = average_ranks(mets[fid])
        sp = spearman([ra[c] for c in cands], [r300[c] for c in cands])
        assert abs(sp - exp) < 5e-4, (fid, sp, exp)
