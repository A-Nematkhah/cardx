"""Offline clearance-shaping diagnostics on authorized RQ-2 training archives.

No simulator interactions. Does not claim Reward B learnability.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from cardx.event_reward import (
    CANDIDATE_B_REWARD_ID,
    CLEARANCE_COEFF,
    CLEARANCE_MARGIN_M,
    REFERENCE_REWARD_ID,
    candidate_b_reward_identity,
    compose_candidate_b_reward,
    compose_total_reward,
    events_from_archive_row,
    reference_reward_identity,
)
from cardx.transitions import iter_shards

ROOT = Path("runs/rq2/scout/attempt-fresh-postfrq/transitions")
OUT = Path("handover/phase_rq3_reward_b_prep/CLEARANCE_SHAPING_DIAGNOSTICS.json")


def _pct(arr, q):
    return float(np.percentile(arr, q)) if len(arr) else None


def _progress_batch(pre, nxt, gate):
    d_pre = np.linalg.norm(pre[:, 0:2] - pre[:, 4:6], axis=1)
    d_next = np.linalg.norm(nxt[:, 0:2] - nxt[:, 4:6], axis=1)
    raw = 2.0 * np.clip(d_pre - d_next, -0.25, 0.25)
    return np.where(gate, 0.0, raw)


def _clearance_batch(clearance, gate):
    raw = -CLEARANCE_COEFF * np.clip((CLEARANCE_MARGIN_M - clearance) / CLEARANCE_MARGIN_M, 0.0, 1.0)
    return np.where(gate, 0.0, raw)


def main():
    clear_parts = []
    prog_parts = []
    fixed_parts = []
    gated_n = 0
    active_n = 0
    n = 0
    parity_ok = True
    checked = 0

    for _meta, batch in iter_shards(ROOT):
        success = np.asarray(batch["success"], dtype=bool)
        sim_collision = np.asarray(batch["sim_collision"], dtype=bool)
        geometric = np.asarray(batch["geometric_overlap"], dtype=bool)
        clearance = np.asarray(batch["minimum_clearance"], dtype=np.float64)
        pre = np.asarray(batch["pre_obs"], dtype=np.float64)
        nxt = np.asarray(batch["next_obs"], dtype=np.float64)
        unsafe = sim_collision | geometric
        gate = unsafe | success
        fixed = np.where(unsafe, -20.0, np.where(success, 10.0, 0.0))
        progress = _progress_batch(pre, nxt, gate)
        clear = _clearance_batch(clearance, gate)
        clear_parts.append(clear)
        prog_parts.append(progress)
        fixed_parts.append(fixed)
        gated_n += int(gate.sum())
        active_n += int(((~gate) & (clear != 0.0)).sum())
        n += len(clearance)

        # Spot-check scalar composers against vectorized path (first/mid/last of shard).
        act = np.asarray(batch["action"])
        timeout = np.asarray(batch["timeout"], dtype=bool)
        terminated = np.asarray(batch["terminated"], dtype=bool)
        truncated = np.asarray(batch["truncated"], dtype=bool)
        for i in (0, len(clearance) // 2, len(clearance) - 1):
            events = events_from_archive_row(
                success=bool(success[i]),
                native_collision=bool(sim_collision[i]),
                geometric_overlap=bool(geometric[i]),
                timeout=bool(timeout[i]),
                terminated=bool(terminated[i]),
                truncated=bool(truncated[i]),
                minimum_clearance=float(clearance[i]),
            )
            a, _ = compose_total_reward(pre[i], act[i], nxt[i], events)
            b, bcomp = compose_candidate_b_reward(pre[i], act[i], nxt[i], events)
            if not np.isclose(a, fixed[i] + progress[i]):
                parity_ok = False
            if not np.isclose(b, fixed[i] + progress[i] + clear[i]):
                parity_ok = False
            if not np.isclose(bcomp["clearance_shaping"], clear[i]):
                parity_ok = False
            checked += 1

    clear_arr = np.concatenate(clear_parts)
    prog_arr = np.concatenate(prog_parts)
    fixed_arr = np.concatenate(fixed_parts)
    a_arr = fixed_arr + prog_arr
    b_arr = a_arr + clear_arr
    nonzero = clear_arr[clear_arr != 0.0]
    abs_c = np.abs(clear_arr)
    abs_p = np.abs(prog_arr)
    ratio = np.divide(abs_c, abs_p, out=np.full(n, np.nan), where=abs_p > 1e-12)

    report = {
        "status": "OFFLINE_DIAGNOSTIC_ONLY",
        "archive": str(ROOT).replace("\\", "/"),
        "n_transitions": int(n),
        "composer_spot_checks": int(checked),
        "composer_vectorized_parity_ok": bool(parity_ok),
        "reward_a_id": REFERENCE_REWARD_ID,
        "reward_a_composer_sha256": reference_reward_identity()["composer_sha256"],
        "reward_b_id": CANDIDATE_B_REWARD_ID,
        "reward_b_composer_sha256": candidate_b_reward_identity()["composer_sha256"],
        "clearance_shaping": {
            "sum": float(clear_arr.sum()),
            "mean": float(clear_arr.mean()),
            "std": float(clear_arr.std()),
            "min": float(clear_arr.min()),
            "max": float(clear_arr.max()),
            "frac_zero": float(np.mean(clear_arr == 0.0)),
            "frac_nonzero": float(np.mean(clear_arr != 0.0)),
            "n_gated_unsafe_or_success": int(gated_n),
            "n_active_nonzero_ordinary": int(active_n),
            "nonzero_mean": float(nonzero.mean()) if len(nonzero) else None,
            "nonzero_p10": _pct(nonzero, 10),
            "nonzero_p50": _pct(nonzero, 50),
            "nonzero_p90": _pct(nonzero, 90),
            "bound_ok": bool(clear_arr.min() >= -0.25 - 1e-12 and clear_arr.max() <= 0.0 + 1e-12),
            "all_finite": bool(np.all(np.isfinite(clear_arr))),
        },
        "progress_shaping": {
            "sum": float(prog_arr.sum()),
            "mean": float(prog_arr.mean()),
            "abs_mean": float(abs_p.mean()),
        },
        "relative_magnitude": {
            "mean_abs_clearance": float(abs_c.mean()),
            "mean_abs_progress": float(abs_p.mean()),
            "mean_abs_clearance_over_abs_progress_where_progress_nonzero": float(np.nanmean(ratio)),
            "clearance_sum_over_abs_progress_sum": float(abs_c.sum() / max(abs_p.sum(), 1e-12)),
            "note": "Diagnostic only; not a learnability claim for Reward B",
        },
        "totals": {
            "reward_a_mean": float(a_arr.mean()),
            "reward_b_mean": float(b_arr.mean()),
            "mean_delta_b_minus_a": float((b_arr - a_arr).mean()),
            "delta_equals_clearance": bool(np.allclose(b_arr - a_arr, clear_arr)),
        },
        "scientific_disclaimer": (
            "Offline reward sums and relative magnitudes do not establish that Reward B "
            "will learn better. Coefficient is a proposed research choice, not optimized."
        ),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "wrote": str(OUT).replace("\\", "/"),
        "n": n,
        "clearance_mean": report["clearance_shaping"]["mean"],
        "bound_ok": report["clearance_shaping"]["bound_ok"],
        "parity_ok": parity_ok,
    }, indent=2))


if __name__ == "__main__":
    main()
