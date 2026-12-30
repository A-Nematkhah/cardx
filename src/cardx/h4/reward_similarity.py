"""Descriptive measurements on occupied training replay only. Never used as a gate."""
from itertools import combinations

import numpy as np


def similarity_report(pool):
    n = len(pool)
    if not n or len(pool.hashes) != 3:
        raise ValueError("Expected occupied training population")
    report = dict(generation=pool.generation, rows=n, digests=dict(pool.hashes))
    for label in ("raw", "training"):
        columns = getattr(pool, label)
        pairs = []
        for left, right in combinations(sorted(pool.hashes), 2):
            x, y = (np.asarray(columns[k][:n], dtype=np.float64) for k in (left, right))
            if any(a.shape != (n,) or not np.isfinite(a).all() for a in (x, y)):
                raise ValueError("Invalid reward column")
            rho = float(np.corrcoef(x, y)[0, 1]) if np.ptp(x) and np.ptp(y) else None
            pairs.append(dict(left=left, right=right, pearson=rho,
                              mean_absolute_difference=float(np.abs(x-y).mean()),
                              equal_rows=int(np.count_nonzero(x == y))))
        report[label] = pairs
    return report
