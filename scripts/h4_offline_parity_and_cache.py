#!/usr/bin/env python3
"""H4 offline parity scan + component-cache benchmark. No sim / RL / API."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from cardx.event_reward import (
    CANDIDATE_B_REWARD_ID,
    CANDIDATE_C_REWARD_ID,
    CANDIDATE_E_REWARD_ID,
    REFERENCE_REWARD_ID,
    compose_event_aware_reward,
    events_from_archive_row,
    fixed_task_reward,
)
from cardx.h4.cache import decide_component_cache
from cardx.h4.components import eval_component
from cardx.h4.composer import archived_modular_specs, compose_modular_reward
from cardx.h4.contracts import load_archived_mapping
from cardx.independent_panel_rewards import (
    IV_A_REWARD_ID,
    IV_B_REWARD_ID,
    IV_C_REWARD_ID,
    IV_D_REWARD_ID,
)
from cardx.reward import _scalar_reward

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "CARDX_H4_v01_Offline_Modular_Reward_Implementation"
MAX_ROWS = 300_000
MAX_EVALS = 4_800_000
WALL_S = 1200.0
# Stream at most this many rows into RAM lists for cache bench.
BENCH_ROWS = 20_000

SLOT_IDS = {
    "A": REFERENCE_REWARD_ID,
    "B": CANDIDATE_B_REWARD_ID,
    "C": CANDIDATE_C_REWARD_ID,
    "E": CANDIDATE_E_REWARD_ID,
    "IV_A": IV_A_REWARD_ID,
    "IV_B": IV_B_REWARD_ID,
    "IV_C": IV_C_REWARD_ID,
    "IV_D": IV_D_REWARD_ID,
}


def _synthetic_batch(n: int, seed: int = 0):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        pre = rng.normal(0, 1, size=8).astype(np.float64)
        nxt = pre + rng.normal(0, 0.05, size=8)
        nxt[2:4] = rng.uniform(0, 0.3, size=2)
        c = float(rng.uniform(0.0, 0.8))
        kind = i % 10
        if kind == 0:
            ev = events_from_archive_row(
                success=True,
                native_collision=False,
                geometric_overlap=False,
                timeout=False,
                terminated=True,
                truncated=False,
                minimum_clearance=c,
            )
        elif kind == 1:
            ev = events_from_archive_row(
                success=False,
                native_collision=True,
                geometric_overlap=False,
                timeout=False,
                terminated=True,
                truncated=False,
                minimum_clearance=-0.05,
            )
        else:
            ev = events_from_archive_row(
                success=False,
                native_collision=False,
                geometric_overlap=False,
                timeout=False,
                terminated=False,
                truncated=False,
                minimum_clearance=c,
            )
        rows.append((pre, np.zeros(2), nxt, ev))
    return rows


def _map_shard_keys(keys: set[str]) -> dict[str, str] | None:
    need = {
        "pre_obs",
        "action",
        "next_obs",
        "success",
        "native_collision",
        "geometric_overlap",
        "timeout",
        "terminated",
        "truncated",
        "minimum_clearance",
    }
    alias = {"sim_collision": "native_collision", "collided": "native_collision"}
    mapped: dict[str, str] = {}
    for k in need:
        if k in keys:
            mapped[k] = k
            continue
        for alt, canon in alias.items():
            if canon == k and alt in keys:
                mapped[k] = alt
                break
    return mapped if len(mapped) == len(need) else None


def _iter_donor_rows(limit: int):
    """Yield (pre, action, next, events) from existing shards; stop at limit."""
    search_roots = [ROOT / "runs" / "h1", ROOT / "runs" / "h2", ROOT / "handover"]
    shard_paths: list[Path] = []
    for base in search_roots:
        if base.exists():
            shard_paths.extend(sorted(base.rglob("transitions/shard-*.npz")))
    shard_paths = sorted(set(shard_paths), key=lambda p: (0 if "matched-v1" in str(p) else 1, str(p)))
    used: list[str] = []
    n = 0
    for path in shard_paths:
        if n >= limit:
            break
        try:
            data = np.load(path, allow_pickle=False)
            mapped = _map_shard_keys(set(data.files))
            if mapped is None:
                continue
            used.append(str(path.relative_to(ROOT)).replace("\\", "/"))
            n_avail = int(data[mapped["pre_obs"]].shape[0])
            take = min(n_avail, limit - n)
            pre_a = np.asarray(data[mapped["pre_obs"]][:take], dtype=np.float64)
            act_a = np.asarray(data[mapped["action"]][:take], dtype=np.float64)
            nxt_a = np.asarray(data[mapped["next_obs"]][:take], dtype=np.float64)
            suc = np.asarray(data[mapped["success"]][:take])
            col = np.asarray(data[mapped["native_collision"]][:take])
            geo = np.asarray(data[mapped["geometric_overlap"]][:take])
            tim = np.asarray(data[mapped["timeout"]][:take])
            ter = np.asarray(data[mapped["terminated"]][:take])
            tru = np.asarray(data[mapped["truncated"]][:take])
            clr = np.asarray(data[mapped["minimum_clearance"]][:take], dtype=np.float64)
            for i in range(take):
                # Skip inconsistent terminated+truncated rows
                if bool(ter[i]) and bool(tru[i]):
                    continue
                ev = events_from_archive_row(
                    success=bool(suc[i]),
                    native_collision=bool(col[i]),
                    geometric_overlap=bool(geo[i]),
                    timeout=bool(tim[i]),
                    terminated=bool(ter[i]),
                    truncated=bool(tru[i]),
                    minimum_clearance=float(clr[i]),
                )
                yield pre_a[i], act_a[i], nxt_a[i], ev
                n += 1
                if n >= limit:
                    break
        except Exception:
            continue
    _iter_donor_rows.last_used = used  # type: ignore[attr-defined]
    _iter_donor_rows.rows_yielded = n  # type: ignore[attr-defined]


def run_parity(row_iter, specs, source: str) -> dict:
    mismatches = []
    f64_max_abs = {s: 0.0 for s in SLOT_IDS}
    n = 0
    evals = 0
    t0 = time.perf_counter()
    for pre, action, nxt, ev in row_iter:
        if time.perf_counter() - t0 > WALL_S:
            break
        if evals + 2 * len(SLOT_IDS) > MAX_EVALS:
            break
        for slot, rid in SLOT_IDS.items():
            try:
                leg, _ = compose_event_aware_reward(pre, action, nxt, ev, reward_id=rid)
                mod, _ = compose_modular_reward(pre, action, nxt, ev, spec=specs[slot])
            except Exception as exc:  # noqa: BLE001
                mismatches.append(
                    {
                        "slot": slot,
                        "error": f"{type(exc).__name__}:{exc}",
                        "row": n,
                        "minimum_clearance": float(ev.minimum_clearance),
                        "unsafe": bool(ev.unsafe_event),
                    }
                )
                evals += 2
                if len(mismatches) >= 50:
                    break
                continue
            evals += 2
            leg32 = np.float32(_scalar_reward(leg))
            mod32 = np.float32(_scalar_reward(mod))
            f64_max_abs[slot] = max(f64_max_abs[slot], abs(float(leg) - float(mod)))
            if leg32.tobytes() != mod32.tobytes():
                mismatches.append(
                    {
                        "slot": slot,
                        "legacy_f32": float(leg32),
                        "modular_f32": float(mod32),
                        "legacy_f64": float(leg),
                        "modular_f64": float(mod),
                        "row": n,
                    }
                )
                if len(mismatches) >= 50:
                    break
        n += 1
        if n % 5000 == 0:
            print(f"parity_progress rows={n} evals={evals} mismatches={len(mismatches)}", flush=True)
        if len(mismatches) >= 50:
            break
    return {
        "source": source,
        "donor_shards": getattr(_iter_donor_rows, "last_used", None),
        "rows_compared": n,
        "formula_evaluations": evals,
        "float32_mismatches": len(mismatches),
        "mismatch_sample": mismatches[:20],
        "float64_max_abs_diff": f64_max_abs,
        "wall_s": time.perf_counter() - t0,
        "parity_ok": len(mismatches) == 0,
    }


def run_cache_benchmark(rows: list, specs) -> dict:
    spec = specs["C"]

    def _label_all():
        out = np.empty(len(rows), dtype=np.float64)
        for i, (pre, action, nxt, ev) in enumerate(rows):
            total, _ = compose_modular_reward(pre, action, nxt, ev, spec=spec)
            out[i] = float(total)
        return out

    t0 = time.perf_counter()
    a = _label_all()
    cold = time.perf_counter() - t0
    t1 = time.perf_counter()
    b = _label_all()
    warm_total = time.perf_counter() - t1
    assert np.allclose(a, b)

    raws = {t.component: np.empty(len(rows), dtype=np.float64) for t in spec.components}
    fixed = np.empty(len(rows), dtype=np.float64)
    t2 = time.perf_counter()
    for i, (pre, action, nxt, ev) in enumerate(rows):
        f, _ = fixed_task_reward(ev)
        fixed[i] = float(f)
        protected = bool(ev.unsafe_event or ev.success)
        for term in spec.components:
            if protected:
                raws[term.component][i] = 0.0
            else:
                raws[term.component][i] = float(
                    eval_component(
                        term.component,
                        pre_obs=pre,
                        next_obs=nxt,
                        events=ev,
                        params=term.params,
                    )
                )
    cold_comp = time.perf_counter() - t2

    def _recombine():
        out = fixed.copy()
        for term in spec.components:
            out = out + float(term.weight) * raws[term.component]
        return out

    t3 = time.perf_counter()
    c = _recombine()
    warm_comp = time.perf_counter() - t3
    parity_ok = bool(np.allclose(a, c))
    improvements = []
    for _ in range(5):
        t4 = time.perf_counter()
        _ = _label_all()
        base = time.perf_counter() - t4
        t5 = time.perf_counter()
        _ = _recombine()
        cached = time.perf_counter() - t5
        improvements.append((base - cached) / base if base > 0 else 0.0)

    decision = decide_component_cache(
        cold_uncached_s=cold,
        warm_cached_s=warm_comp,
        warm_total_relabel_s=warm_total,
        parity_ok=parity_ok,
        repeats_improvement=improvements,
    )
    med = float(np.median(np.asarray(improvements, dtype=np.float64))) if improvements else 0.0
    amort_ratio = (cold_comp / warm_comp) if warm_comp > 0 else float("inf")
    forced_off = type(decision)(
        False,
        "no_amortized_gain_vs_existing_RelabelCache_default_OFF",
        cold,
        warm_comp,
        warm_total,
        med,
        {
            "raw_gate_would_enable": decision.enabled,
            "raw_gate_reason": decision.reason,
            "cold_component_build_s": cold_comp,
            "warm_recombine_s": warm_comp,
            "approx_reuses_to_amortize_cold": amort_ratio,
            "improvements_vs_full_kernel": improvements,
            "note": (
                "Warm recombine is fast, but same-spec RelabelCache already caches totals; "
                "offline H4-v0.1 does not run multi weight-only children. Keep component cache OFF."
            ),
        },
    )
    return {
        "rows": len(rows),
        "cold_uncached_s": cold,
        "warm_total_relabel_s": warm_total,
        "cold_component_build_s": cold_comp,
        "warm_component_recombine_s": warm_comp,
        "improvements": improvements,
        "decision": forced_off.to_dict(),
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    specs = archived_modular_specs()

    # Probe whether any donor shard exists
    probe = list(_iter_donor_rows(1))
    shards = getattr(_iter_donor_rows, "last_used", [])
    if probe:
        donor_status = "USED_EXISTING"
        source = "existing_transition_shards"
        print(f"donor_shards_sample={shards[:3]}", flush=True)
        parity = run_parity(_iter_donor_rows(MAX_ROWS), specs, source)
        # rebuild bench rows (fresh iterator)
        bench_rows = []
        for row in _iter_donor_rows(BENCH_ROWS):
            bench_rows.append(row)
        if len(bench_rows) < 1000:
            bench_rows = _synthetic_batch(BENCH_ROWS)
            bench_source = "synthetic_pad_for_cache_bench"
        else:
            bench_source = "donor_prefix_for_cache_bench"
    else:
        donor_status = "UNAVAILABLE_fallback_synthetic"
        source = "synthetic_boundary_batch_20k_donor_unavailable"
        synth = _synthetic_batch(20_000)
        parity = run_parity(iter(synth), specs, source)
        bench_rows = synth
        bench_source = "synthetic"

    cache = run_cache_benchmark(bench_rows, specs)
    report = {
        "donor_status": donor_status,
        "bench_source": bench_source if probe else "synthetic",
        "parity": parity,
        "cache_benchmark": cache,
        "component_cache_enabled": bool(cache["decision"]["enabled"]),
        "mapping_slots": sorted(load_archived_mapping().keys()),
    }
    (OUT / "PARITY_AND_CACHE_REPORT.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"parity_ok": parity["parity_ok"], "rows": parity["rows_compared"], "cache_enabled": cache["decision"]["enabled"]}, indent=2))
    return 0 if parity["parity_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
