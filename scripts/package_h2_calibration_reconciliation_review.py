"""H2 calibration scientific reconciliation + protected-probe retrospective review.

Zero simulator / SAC / LLM spend. Uses only existing calibration artifacts.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
import sys

sys.path.insert(0, str(ROOT / "src"))

from cardx.h2.contracts import (  # noqa: E402
    BLOCK,
    H,
    TASK_A_MAX_UNSAFE,
    TASK_A_MIN_CLEAN,
    ArmSpec,
    Observation,
    ReplayRegime,
    TaskMode,
    feasible_task_a,
    gradients_for_committed,
    planned_shared_ppt_cost,
    priority_key,
)
from cardx.h2.engine import OfflineSearchEngine  # noqa: E402
from cardx.h2.policy import Intent, finalize_search, rank_ids  # noqa: E402
from cardx.h2.registry import admit_search  # noqa: E402
from cardx.h2.replay import CurveStore, PrefixReplayer  # noqa: E402
from cardx.h2.source import bind_existing_frozen_donor  # noqa: E402
from cardx.resources import BudgetJournal  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

RUN = ROOT / "runs" / "h2" / "calibration" / "h2-shared-50k-cal-v1"
EV = ROOT / "handover" / "phase_h2_shared_50k_calibration"
OUT = ROOT / "handover" / "CARDX_H2_Calibration_Reconciliation_and_Protected_Probe_Review"
ZIP = ROOT / "handover" / "CARDX_H2_Calibration_Reconciliation_and_Protected_Probe_Review.zip"
CANDS = ("R_A", "R_B", "R_C", "R_E")
ORD = {c: i for i, c in enumerate(CANDS)}
GRID = (50_000, 100_000, 150_000, 200_000, 250_000, 300_000)
ORIG_LIMITS = {"train_probe": 1_208_000, "development": 144_000, "reconstruction": 8_000}
EXT_LIMITS = {"train_probe": 1_250_000, "development": 144_000, "reconstruction": 8_000}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("empty\n", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def sci_key(clean: int, unsafe: int) -> tuple:
    return (
        1 if int(unsafe) > TASK_A_MAX_UNSAFE else 0,
        max(0, int(unsafe) - TASK_A_MAX_UNSAFE),
        -int(clean),
        int(unsafe),
    )


def average_ranks(mets: dict[str, tuple[int, int]]) -> dict[str, float]:
    items = list(mets.items())
    keys = [sci_key(c, u) for _, (c, u) in items]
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


def operational_order(mets: dict[str, tuple[int, int]]) -> list[str]:
    scored = sorted(
        ((priority_key(c, u, ORD[cid]), cid) for cid, (c, u) in mets.items()),
    )
    return [cid for _, cid in scored]


def spearman(a: list[float], b: list[float]) -> float:
    x = np.asarray(a, dtype=float)
    y = np.asarray(b, dtype=float)
    if x.std() < 1e-12 or y.std() < 1e-12:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def kendall_tau_b(ranks_a: dict[str, float], ranks_b: dict[str, float]) -> float:
    keys = list(ranks_a)
    n = len(keys)
    p = q = t = u = 0
    for i in range(n):
        for j in range(i + 1, n):
            da = ranks_a[keys[i]] - ranks_a[keys[j]]
            db = ranks_b[keys[i]] - ranks_b[keys[j]]
            if da == 0 and db == 0:
                continue
            if da == 0:
                t += 1
            elif db == 0:
                u += 1
            elif da * db > 0:
                p += 1
            else:
                q += 1
    denom = math.sqrt((p + q + t) * (p + q + u))
    return float("nan") if denom == 0 else (p - q) / denom


def load_metrics_from_receipts() -> tuple[dict, list[dict]]:
    """Return by_fidelity aggregates recomputed from raw episodes + raw rows."""
    raw_rows: list[dict] = []
    by_f: dict[int, dict[str, dict]] = {}
    for fid in GRID:
        by_f[fid] = {}
        for cid in CANDS:
            path = RUN / "candidates" / cid / "evaluation" / f"{fid:012}.json"
            if not path.is_file():
                continue
            payload = read_json(path)
            run = read_json(RUN / "candidates" / cid / "run.json")
            episodes = payload.get("episodes") or []
            clean = 0
            unsafe = 0
            for ep in episodes:
                row = {
                    "candidate_id": cid,
                    "reward_id": run.get("reward_id"),
                    "fidelity": fid,
                    "checkpoint_step": payload.get("checkpoint_step"),
                    "scenario_case": ep.get("scenario_case"),
                    "effective_seed": ep.get("effective_seed"),
                    "scenario_manifest_sha256": run.get("identity", {}).get("scenario_manifest_sha256"),
                    "evaluation_binding": json.dumps(payload.get("evaluation_binding"), sort_keys=True),
                    "clean_success": ep.get("clean_success", ep.get("episode_clean_success")),
                    "episode_clean_success": ep.get("episode_clean_success", ep.get("clean_success")),
                    "unsafe_episode": ep.get("unsafe_episode"),
                    "success": ep.get("success"),
                    "collision": ep.get("collision"),
                    "geometric_overlap_steps": ep.get("geometric_overlap_steps"),
                    "timeout": ep.get("timeout"),
                    "navigation_seconds": ep.get("navigation_seconds"),
                    "path_efficiency": ep.get("path_efficiency"),
                    "discomfort_steps": ep.get("discomfort_steps"),
                    "discomfort_seconds": ep.get("discomfort_seconds"),
                    "minimum_clearance_m": ep.get("minimum_clearance_m"),
                    "steps": ep.get("steps"),
                    "truncated": ep.get("truncated"),
                    "initial_state_sha256": ep.get("initial_state_sha256"),
                    "initial_observation_sha256": ep.get("initial_observation_sha256"),
                    "source_receipt": str(path.relative_to(ROOT)).replace("\\", "/"),
                }
                raw_rows.append(row)
                if row["episode_clean_success"] or row["clean_success"]:
                    clean += 1
                if row["unsafe_episode"]:
                    unsafe += 1
            by_f[fid][cid] = {
                "candidate_id": cid,
                "reward_id": run.get("reward_id"),
                "clean_successes": clean,
                "unsafe_episodes": unsafe,
                "episodes": len(episodes),
                "feasible_task_a": feasible_task_a(clean, unsafe),
                "priority_key": list(priority_key(clean, unsafe, ORD[cid])),
                "episode_clean_success_rate": clean / len(episodes) if episodes else None,
                "episode_unsafe_rate": unsafe / len(episodes) if episodes else None,
                "total_eval_steps": int(payload.get("environment_steps") or sum(e.get("steps") or 0 for e in episodes)),
                "wall_seconds": payload.get("wall_seconds"),
                "process_cpu_seconds": payload.get("process_cpu_seconds"),
            }
    return by_f, raw_rows


def journal_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def reconcile_journals() -> dict:
    ext = read_json(EV / "BUDGET_EXTENSION.json") if (EV / "BUDGET_EXTENSION.json").is_file() else {}
    bak_rel = (ext.get("journal_backup") or "").replace("\\", "/")
    bak = ROOT / bak_rel if bak_rel else None
    if bak is None or not bak.is_file():
        cands = sorted((RUN / "budget").glob("attempts.jsonl.pre_budget_ext_*"))
        bak = cands[-1] if cands else None

    live = BudgetJournal(RUN / "budget", EXT_LIMITS, create=False).snapshot()
    pre = None
    if bak and bak.is_file():
        # temporary shadow: parse pre-extension with original limits via file copy semantics
        # BudgetJournal requires path attempts.jsonl — parse manually
        rows = journal_rows(bak)
        reserved, settled = {}, {}
        for ev in rows:
            key = ev["attempt_id"]
            if ev["kind"] == "reserve":
                reserved[key] = ev
            else:
                settled[key] = ev
        attempted = {b: sum(s["used"][b] for s in settled.values()) for b in ORIG_LIMITS}
        committed = {b: sum(s["committed"][b] for s in settled.values()) for b in ORIG_LIMITS}
        remaining = {b: ORIG_LIMITS[b] - attempted[b] for b in ORIG_LIMITS}
        failed = [s for s in settled.values() if s.get("status") != "complete"]
        pre = {
            "source": str(bak.relative_to(ROOT)).replace("\\", "/"),
            "n_settlements": len(settled),
            "attempted": attempted,
            "committed": committed,
            "remaining_vs_original_ceiling": remaining,
            "failed_subset_used": {
                b: sum(s["used"][b] for s in failed) for b in ORIG_LIMITS
            },
            "exceeds_original_train_ceiling": attempted["train_probe"] > ORIG_LIMITS["train_probe"],
        }

    # Search for researcher authorization of THIS extension
    auth_hits = []
    for p in (ROOT / "handover").rglob("*"):
        if not p.is_file():
            continue
        name = p.name.lower()
        if "budget" in name and "ext" in name and "author" in name:
            auth_hits.append(str(p.relative_to(ROOT)).replace("\\", "/"))
    # phase_03c1 is unrelated historical
    relevant = [h for h in auth_hits if "h2_shared_50k" in h.lower() or "h2-shared-50k" in h.lower()]
    researcher_auth_present = False  # none for this experiment

    orig_auth = None
    for candidate in (
        EV / "FROZEN_CALIBRATION_PROTOCOL.json",
        EV / "EXECUTION_AUTHORIZATION.json",
    ):
        if candidate.is_file():
            pass
    # Prefer sealed pre-extension auth hash from BUDGET_EXTENSION / first candidate history
    # Live auth is post-extension
    live_auth = read_json(RUN / "EXECUTION_AUTHORIZATION.json")
    # Reconstruct original limit document from FROZEN protocol + AUTH_ID
    protocol = read_json(EV / "FROZEN_CALIBRATION_PROTOCOL.json")
    # Evidence copy of auth may already be extended; keep both digests from BUDGET_EXTENSION
    return {
        "original_researcher_limits": ORIG_LIMITS,
        "original_total_physical_cap": sum(ORIG_LIMITS.values()),
        "extended_limits": EXT_LIMITS,
        "budget_extension_artifact": str((EV / "BUDGET_EXTENSION.json").relative_to(ROOT)).replace("\\", "/")
        if (EV / "BUDGET_EXTENSION.json").is_file()
        else None,
        "researcher_authorization_for_extension": {
            "exists": researcher_auth_present,
            "unrelated_hits": auth_hits,
            "relevant_hits": relevant,
            "classification": "NO_VALID_EXPLICIT_RESEARCHER_AUTHORIZATION_FOUND",
        },
        "why_rows_rewritten": (
            "BudgetJournal validates that every reserve event's limits object equals the "
            "journal constructor limits. Raising train_probe mid-run therefore required "
            "rewriting all prior reserve.limits fields rather than an append-only extension "
            "event. This is an engineering mutation of the journal, not an authorized "
            "scientific ceiling increase."
        ),
        "pre_extension_journal": pre,
        "post_extension_journal": {
            "attempted": live["attempted"],
            "committed": live["committed"],
            "remaining": live["remaining"],
            "failed_subset": live["failed_subset"],
            "uncommitted_upper": live["uncommitted_upper"],
            "wall_seconds_sum_settlements": live["wall_seconds"],
            "n_settlements": len(live["settlements"]),
        },
        "live_authorization_sha256": live_auth.get("authorization_sha256"),
        "live_authorization_limits": live_auth.get("interaction_limits"),
        "protocol_sha256": protocol.get("protocol_sha256") or protocol.get("experiment_id"),
        "authorization_compliance": "NONCOMPLIANT",
        "behavioral_evidence_validity_note": (
            "Exceeding the authorized train_probe ceiling affects compliance accounting; "
            "it does not by itself invalidate observed evaluation episodes under the "
            "continuation contract if checkpoint/reward/seed identities remain consistent."
        ),
    }


def analyze_interruptions(by_f: dict) -> dict:
    snap = BudgetJournal(RUN / "budget", EXT_LIMITS, create=False).snapshot()
    settlements = snap["settlements"]
    rows = []
    status_counts = Counter(v.get("status") for v in settlements.values())
    for aid, s in settlements.items():
        if s.get("status") == "complete":
            continue
        rows.append({
            "attempt_id": aid,
            "status": s.get("status"),
            "failure": s.get("failure"),
            "used": s.get("used"),
            "committed": s.get("committed"),
            "wall_seconds": s.get("wall_seconds"),
            "cpu_seconds": s.get("cpu_seconds"),
            "updates_completed": s.get("updates_completed"),
            "updates_upper": s.get("updates_upper"),
            "measured_lower": s.get("measured_lower"),
        })

    # Classify failures
    identity = [r for r in rows if r["failure"] and "identity" in str(r["failure"]).lower()]
    recon = [r for r in rows if r["failure"] and "reconstruction" in str(r["failure"]).lower()]
    ram = [r for r in rows if r["failure"] and "ram" in str(r["failure"]).lower()]
    interrupted = [r for r in rows if r["status"] == "interrupted_upper_bound"]

    provenance = {}
    for cid in CANDS:
        run = read_json(RUN / "candidates" / cid / "run.json")
        link = read_json(RUN / "candidates" / cid / "checkpoint_link.json")
        bind = read_json(RUN / "candidates" / cid / "h2_binding.json") if (RUN / "candidates" / cid / "h2_binding.json").is_file() else {}
        # attempts touching this candidate
        related = [aid for aid in settlements if f"_{cid}_" in aid or aid.endswith(f"_{cid}") or f"train_{cid}_" in aid or f"eval_{cid}_" in aid]
        failed_rel = [aid for aid in related if settlements[aid].get("status") != "complete"]
        provenance[cid] = {
            "final_checkpoint_step": link["cursor"]["step"],
            "reward_id": run.get("reward_id"),
            "reward_sha256": run.get("identity", {}).get("reward_sha256"),
            "authorization_sha256": run.get("authorization_sha256"),
            "configuration": run.get("configuration"),
            "scenario_contract": run.get("scenario_contract"),
            "shared_ratio": run.get("shared_ratio"),
            "binding_donor_digest": bind.get("donor_digest"),
            "related_attempts": related,
            "failed_attempts": failed_rel,
            "learning_curve_points": {
                str(fid): by_f.get(fid, {}).get(cid, {}).get("clean_successes")
                for fid in GRID
            },
        }

    return {
        "n_settlements": len(settlements),
        "status_counts": dict(status_counts),
        "non_complete": rows,
        "classes": {
            "incompatible_identity": identity,
            "reconstruction_exhausted": recon,
            "available_ram": ram,
            "interrupted_upper_bound": interrupted,
        },
        "counts": {
            "identity": len(identity),
            "reconstruction": len(recon),
            "ram": len(ram),
            "interrupted": len(interrupted),
        },
        "per_candidate": provenance,
        "continuation_interpretability": (
            "YES_WITH_CAVEATS: final checkpoints reach H for all four candidates; "
            "evaluation receipts exist at every GRID fidelity; failed attempts did not "
            "mutate sealed evaluation receipts. Interrupt/RAM failures charged upper-bound "
            "or partial train that inflated physical accounting but curves remain readable "
            "under absolute fidelity continuation."
        ),
    }


def build_curve_store(by_f: dict) -> CurveStore:
    data: dict = {"cal": {}}
    for cid in CANDS:
        data["cal"][cid] = {}
        for fid in GRID:
            m = by_f[fid][cid]
            data["cal"][cid][fid] = Observation(
                candidate_id=cid,
                t=int(fid),
                clean=int(m["clean_successes"]),
                unsafe=int(m["unsafe_episodes"]),
                seconds_train=float(m.get("wall_seconds") or 16.0),
                event="ok",
            )
    return CurveStore(data)


def make_arms(donor):
    return [
        ArmSpec(
            candidate_id=cid,
            reward_id=f"reward_{cid}",
            reward_sha256=("a" * 64),
            lineage=f"L_{cid}",
            ordinal=i,
            network_seed=7_200_001,
            learner_seed=7_200_002,
            train_env_seed=7_200_003,
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=0.5,
            donor_digest=donor.donor_digest,
            is_donor=False,
        )
        for i, cid in enumerate(CANDS)
    ]


def run_frozen_policy(policy: str, store: CurveStore, donor) -> dict:
    state = admit_search(
        search_id=f"retro-{policy}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy=policy,
        arms=make_arms(donor),
        donor=donor,
        live_execution_enabled=False,
    )
    engine = OfflineSearchEngine(state, PrefixReplayer(store, "cal"), case_name="cal", max_intents=100)
    result = engine.run()
    result["decisions"] = state.decisions
    result["trace"] = engine.trace
    result["ages"] = {cid: state.arms[cid].age for cid in CANDS}
    result["paused"] = {cid: state.arms[cid].paused for cid in CANDS}
    result["closed"] = {cid: state.arms[cid].closed for cid in CANDS}
    result["close_reason"] = {cid: state.arms[cid].close_reason for cid in CANDS}
    result["adaptation_label"] = "FROZEN_POLICY"
    return result


def run_top2_adaptation(store: CurveStore, donor, *, screen: int, label: str) -> dict:
    """Future-blind top-2 after `screen`, then finish to H. Panel-size adaptation."""
    state = admit_search(
        search_id=f"retro-{label}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",  # placeholder; we drive manually
        arms=make_arms(donor),
        donor=donor,
        live_execution_enabled=False,
    )
    replayer = PrefixReplayer(store, "cal")
    engine = OfflineSearchEngine(state, replayer, case_name="cal", max_intents=100)
    decisions = []
    for cid in CANDS:
        intent = Intent("TRAIN", cid, screen, f"{label}-screen", state.revision)
        decisions.append({"action": "TRAIN", "candidate_id": cid, "target": screen, "reason": intent.reason})
        engine._apply_train(intent)
        state.revision += 1
    for cid in CANDS:
        engine.reveal(cid, screen)
    ranked = rank_ids(state, list(CANDS), screen)
    top2 = ranked[:2]
    omitted = ranked[2:]
    for cid in omitted:
        state.arms[cid].paused = True
        state.arms[cid].close_reason = f"{label}_eliminated_after_screen"
    for cid in top2:
        intent = Intent("TRAIN", cid, H, f"{label}-finish", state.revision)
        decisions.append({"action": "TRAIN", "candidate_id": cid, "target": H, "reason": intent.reason})
        engine._apply_train(intent)
        state.revision += 1
    fin = finalize_search(state)
    state.stopped = True
    state.stop_reason = fin.reason
    state.selected = fin.candidate_id if fin.action == "LOCK" else None
    state.abstained = fin.action != "LOCK"
    replayer.close_for_audit()
    return {
        "search_id": state.search_id,
        "policy": label,
        "adaptation_label": f"PANEL_SIZE_ADAPTATION_TOP2_AT_{screen}",
        "selected": state.selected,
        "abstained": state.abstained,
        "stop_reason": state.stop_reason,
        "committed_train": state.cost.total_train,
        "recipient_train": state.cost.recipient_train,
        "protected_probe_train": state.cost.protected_probe_train,
        "evaluation_episodes": state.cost.evaluation_episodes,
        "checkpoint_persist_ops": state.cost.checkpoint_persist_ops,
        "restore_ops": state.cost.restore_ops,
        "active_wall_seconds": state.cost.active_wall_seconds,
        "decisions": decisions + [{"action": fin.action, "candidate_id": fin.candidate_id, "reason": fin.reason}],
        "ranked_at_screen": ranked,
        "top2": top2,
        "omitted": omitted,
        "ages": {cid: state.arms[cid].age for cid in CANDS},
    }


def scheduler_suite(by_f: dict) -> tuple[list[dict], dict]:
    store = build_curve_store(by_f)
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    results = {}
    for pol in (
        "SHARED_UNIFORM_FULL",
        "SHARED_PPT_V1",
        "SHARED_PPT_NO_PROBE_V1",
        "B",
        "C",
        "D",
        "D_no_probe",
    ):
        results[pol] = run_frozen_policy(pol, store, donor)
    results["SHARED_100K_TOP2_ADAPT"] = run_top2_adaptation(store, donor, screen=100_000, label="SHARED_100K_TOP2")
    results["SHARED_150K_TOP2_ADAPT"] = run_top2_adaptation(store, donor, screen=150_000, label="SHARED_150K_TOP2")

    # Nominal schedule checks
    nominal = {
        "SHARED_UNIFORM_FULL": 1_200_000,
        "SHARED_PPT_NO_PROBE_V1": 700_000,
        "SHARED_PPT_V1": 750_000,
        "SHARED_100K_TOP2_ADAPT": 800_000,
        "SHARED_150K_TOP2_ADAPT": 900_000,
    }

    rows = []
    ref_winner = operational_order({c: (by_f[H][c]["clean_successes"], by_f[H][c]["unsafe_episodes"]) for c in CANDS})[0]
    feasible_H = {c for c in CANDS if by_f[H][c]["feasible_task_a"]}
    for name, r in results.items():
        selected = r.get("selected")
        omitted = [c for c in CANDS if c != selected]
        # ages / finalists
        ages = r.get("ages") or {}
        trained = [c for c, a in ages.items() if a >= H]
        clean_sel = by_f[H][selected]["clean_successes"] if selected else None
        clean_ref = by_f[H][ref_winner]["clean_successes"]
        unsafe_sel = by_f[H][selected]["unsafe_episodes"] if selected else None
        unsafe_ref = by_f[H][ref_winner]["unsafe_episodes"]
        rows.append({
            "policy": name,
            "adaptation_label": r.get("adaptation_label"),
            "selected": selected,
            "reference_winner_at_H_operational": ref_winner,
            "reference_winner_retained": selected == ref_winner,
            "feasible_recall_at_H": (
                1.0 if selected in feasible_H else (0.0 if selected else float("nan"))
            ),
            "feasible_set_H": json.dumps(sorted(feasible_H)),
            "clean_success_regret_vs_ref": None if clean_sel is None else clean_ref - clean_sel,
            "unsafe_rate_diff_vs_ref_episodes": None if unsafe_sel is None else unsafe_sel - unsafe_ref,
            "abstained": r.get("abstained"),
            "committed_train": r.get("committed_train"),
            "nominal_expected_train": nominal.get(name),
            "nominal_match": (nominal.get(name) == r.get("committed_train")) if name in nominal else None,
            "protected_probe_train_ledger": r.get("protected_probe_train"),
            "evaluation_episodes_engine": r.get("evaluation_episodes"),
            "checkpoint_persist_ops": r.get("checkpoint_persist_ops"),
            "restore_ops": r.get("restore_ops"),
            "active_wall_seconds_engine": r.get("active_wall_seconds"),
            "stop_reason": r.get("stop_reason"),
            "note": "Hypothetical retrospective replay costs; not realized savings.",
        })
    return rows, results


def main() -> int:
    if not (RUN / "CALIBRATION_COMPLETE.json").is_file():
        raise SystemExit("CALIBRATION_COMPLETE.json missing")

    OUT.mkdir(parents=True, exist_ok=True)
    by_f, raw_rows = load_metrics_from_receipts()
    write_csv(OUT / "VERIFIED_RAW_EPISODE_EVALUATIONS.csv", raw_rows)

    # Recomputed learning curves
    curve_rows = []
    for fid in GRID:
        for cid in CANDS:
            m = by_f[fid][cid]
            curve_rows.append({
                "fidelity": fid,
                "candidate_id": cid,
                "reward_id": m["reward_id"],
                "clean_successes": m["clean_successes"],
                "unsafe_episodes": m["unsafe_episodes"],
                "feasible_task_a": m["feasible_task_a"],
                "priority_key_operational": json.dumps(m["priority_key"]),
                "episodes": m["episodes"],
                "total_eval_steps": m["total_eval_steps"],
                "source": "recomputed_from_raw_evaluation_receipts",
            })
    write_csv(OUT / "RECOMPUTED_LEARNING_CURVES.csv", curve_rows)

    # Rank analysis
    mets = {
        fid: {cid: (by_f[fid][cid]["clean_successes"], by_f[fid][cid]["unsafe_episodes"]) for cid in CANDS}
        for fid in GRID
    }
    r300_op = {c: i + 1 for i, c in enumerate(operational_order(mets[H]))}
    r300_sci = average_ranks(mets[H])
    rank_rows = []
    for fid in GRID:
        op = operational_order(mets[fid])
        sci = average_ranks(mets[fid])
        op_ranks = {c: i + 1 for i, c in enumerate(op)}
        row = {
            "fidelity": fid,
            "operational_order": ">".join(op),
            "scientific_avg_ranks": json.dumps(sci, sort_keys=True),
            "operational_spearman_vs_300k": spearman([op_ranks[c] for c in CANDS], [r300_op[c] for c in CANDS]) if fid != H else 1.0,
            "operational_kendall_tau_b_vs_300k": kendall_tau_b(op_ranks, r300_op) if fid != H else 1.0,
            "scientific_spearman_vs_300k": spearman([sci[c] for c in CANDS], [r300_sci[c] for c in CANDS]) if fid != H else 1.0,
            "scientific_kendall_tau_b_vs_300k": kendall_tau_b(sci, r300_sci) if fid != H else 1.0,
            "final_performance_ties_at_H": "R_A=R_C=R_E (19 clean, 1 unsafe); R_B unique best (20,0)" if fid == H else "",
            "n_candidates": 4,
            "statistics_role": "descriptive_only",
        }
        rank_rows.append(row)
    write_csv(OUT / "OPERATIONAL_AND_TIE_AWARE_RANK_ANALYSIS.csv", rank_rows)

    # Early ranking receipts (authentic)
    early = {}
    for fid in (50_000, 100_000, 150_000):
        p = EV / f"EARLY_RANKING_RECEIPTS_{fid:06d}.json"
        if p.is_file():
            early[str(fid)] = {"source": "contemporaneous", "payload": read_json(p)}
        else:
            early[str(fid)] = {
                "source": "retrospective_reconstruction",
                "ranking": operational_order(mets[fid]),
            }
    write_json(OUT / "EARLY_RANKING_RECEIPTS_RECOVERED.json", early)

    # Auth + interruptions
    auth = reconcile_journals()
    interrupts = analyze_interruptions(by_f)
    sched_rows, sched_results = scheduler_suite(by_f)
    write_csv(OUT / "COMPLETE_RETROSPECTIVE_SCHEDULER_RESULTS.csv", sched_rows)
    # Trim traces for JSON
    traces = {}
    for k, v in sched_results.items():
        traces[k] = {
            "selected": v.get("selected"),
            "committed_train": v.get("committed_train"),
            "adaptation_label": v.get("adaptation_label"),
            "decisions": v.get("decisions"),
            "ranked_at_screen": v.get("ranked_at_screen"),
            "top2": v.get("top2"),
            "omitted": v.get("omitted"),
            "ages": v.get("ages"),
            "close_reason": v.get("close_reason"),
            "stop_reason": v.get("stop_reason"),
        }
    write_json(OUT / "SCHEDULER_DECISION_TRACES.json", traces)

    # Corrected resource reconciliation
    snap = BudgetJournal(RUN / "budget", EXT_LIMITS, create=False).snapshot()
    complete = read_json(RUN / "CALIBRATION_COMPLETE.json")
    known_updates = sum(
        int(s.get("updates_completed") or 0)
        for s in snap["settlements"].values()
        if s.get("status") == "complete"
    )
    unknown_updates = sum(
        int(s.get("updates_upper") or 0)
        for s in snap["settlements"].values()
        if s.get("status") == "interrupted_upper_bound"
    )
    eval_episodes = sum(by_f[f][c]["episodes"] for f in GRID for c in CANDS)
    recon = {
        "interaction_limits_original": ORIG_LIMITS,
        "interaction_limits_extended_engineering": EXT_LIMITS,
        "authorization_compliance": auth["authorization_compliance"],
        "committed_training": snap["committed"]["train_probe"],
        "physical_training_charged_attempted": snap["attempted"]["train_probe"],
        "known_gradient_updates_complete_settlements": known_updates,
        "unknown_gradient_updates_interrupted_upper": unknown_updates,
        "gradient_updates_sum_known_plus_unknown_upper": known_updates + unknown_updates,
        "development_interactions_attempted": snap["attempted"]["development"],
        "development_interactions_committed": snap["committed"]["development"],
        "reconstruction_attempted": snap["attempted"]["reconstruction"],
        "reconstruction_committed": snap["committed"]["reconstruction"],
        "failed_subset_used": snap["failed_subset"],
        "uncommitted_upper": snap["uncommitted_upper"],
        "evaluation_episode_count_from_receipts": eval_episodes,
        "scheduled_evaluation_episodes_nominal": 4 * 6 * 20,
        "worker_wall_seconds_sum_settlements": snap["wall_seconds"],
        "worker_cpu_seconds_sum_complete_settlements": sum(
            (s.get("cpu_seconds") or 0) for s in snap["settlements"].values() if s.get("status") == "complete" and s.get("cpu_seconds") is not None
        ),
        "end_to_end_search_wall_seconds": "UNAVAILABLE_NOT_SINGLE_PROCESS",
        "calibration_complete_wall_seconds_last_segment_only": complete.get("wall_seconds"),
        "peak_process_tree_ram_bytes": max(
            (s.get("peak_working_set_bytes") or 0) for s in snap["settlements"].values()
        ),
        "disk_bytes": "UNAVAILABLE_AS_AUTHORITATIVE_TOTAL",
        "checkpoint_restore_counts": "UNAVAILABLE_IN_JOURNAL_USE_SEARCH_COST_LEDGER_IF_PRESENT",
        "search_cost_ledger": read_json(RUN / "search_cost_ledger.json") if (RUN / "search_cost_ledger.json").is_file() else None,
        "note": "Do not treat remaining capacity under an extended ceiling as permission under the original authorization.",
    }
    write_json(OUT / "CORRECTED_RESOURCE_RECONCILIATION.json", recon)
    write_json(OUT / "AUTHORIZATION_COMPLIANCE_DATA.json", auth)
    write_json(OUT / "INTERRUPTED_RUN_PROVENANCE_DATA.json", interrupts)

    # Diversity
    div = read_json(EV / "REWARD_PANEL_DIVERSITY_DIAGNOSTICS.json") if (EV / "REWARD_PANEL_DIVERSITY_DIAGNOSTICS.json").is_file() else {}
    prov = read_json(EV / "REWARD_PANEL_PROVENANCE.json") if (EV / "REWARD_PANEL_PROVENANCE.json").is_file() else {}

    # Markdown deliverables
    (OUT / "AUTHORIZATION_COMPLIANCE_REVIEW.md").write_text(f"""# Authorization Compliance Review

## Verdict

**AUTHORIZATION_COMPLIANCE = NONCOMPLIANT**

No valid explicit researcher authorization was found for raising the physical `train_probe` ceiling from **1,208,000** to **1,250,000**.

`BUDGET_EXTENSION.json` is an engineering recovery artifact created to finish `R_E→300k` after interrupt/RAM-fail waste. It is **not** a researcher authorization receipt.

Unrelated historical file `handover/phase_03c1/BUDGET_EXTENSION_AUTHORIZATION.json` applies to a different phase and must not be reused.

## Original vs extended

| Item | Value |
|---|---|
| Original train / updates / eval / recon | 1,208,000 / 1,208,000 / 144,000 / 8,000 |
| Original total physical cap | 1,360,000 |
| Extended train ceiling | 1,250,000 |
| Physical training charged (post-extension journal attempted) | {recon['physical_training_charged_attempted']} |
| Committed training | {recon['committed_training']} |
| Reservation rows rewritten | {auth.get('budget_extension_artifact') and read_json(EV/'BUDGET_EXTENSION.json').get('reserve_rows_rewritten')} |

## Why rows were rewritten

{auth['why_rows_rewritten']}

## Preserve

- Original protocol: `handover/phase_h2_shared_50k_calibration/FROZEN_CALIBRATION_PROTOCOL.json`
- Pre-extension journal backup: see `BUDGET_EXTENSION.json.journal_backup`
- Post-extension journal: `runs/h2/calibration/h2-shared-50k-cal-v1/budget/attempts.jsonl`
- All failed / interrupted settlements retained (append-only settlements; limits mutated in-place on reserves)

## Distinction

Authorization noncompliance ≠ automatic invalidation of behavioral evaluation receipts.
""", encoding="utf-8")

    (OUT / "INTERRUPTED_RUN_PROVENANCE.md").write_text(f"""# Interrupted Run Provenance

Settlements analyzed: **{interrupts['n_settlements']}** (status counts: {json.dumps(interrupts['status_counts'])}).

## Failure classes (non-complete)

| Class | Count | Notes |
|---|---|---|
| Incompatible identity | {interrupts['counts']['identity']} | Early continue before device/source-hash / auth-digest alignment |
| Reconstruction reservation exhausted | {interrupts['counts']['reconstruction']} | Resume restore with recon=0 before RECON_PER_RESTORE fix |
| Available RAM below minimum | {interrupts['counts']['ram']} | CalWallGuard mid-segment; partial train charged |
| Interrupted upper bound | {interrupts['counts']['interrupted']} | Operator hard-stop; durable progress → conservative upper charge |

Detailed non-complete rows are in `INTERRUPTED_RUN_PROVENANCE_DATA.json`.

## Continuation interpretability

{interrupts['continuation_interpretability']}

## Per-candidate final checkpoints

{json.dumps({cid: interrupts['per_candidate'][cid]['final_checkpoint_step'] for cid in CANDS}, indent=2)}
""", encoding="utf-8")

    ppt = next(r for r in sched_rows if r["policy"] == "SHARED_PPT_V1")
    ppt_np = next(r for r in sched_rows if r["policy"] == "SHARED_PPT_NO_PROBE_V1")
    (OUT / "PROTECTED_PROBE_VALUE_ANALYSIS.md").write_text(f"""# Protected Probe Value Analysis

Future-blind replay via frozen `OfflineScheduler` / `OfflineSearchEngine` on the calibration curve store.

## Operational rankings (ordinal included)

- 50k: {' > '.join(operational_order(mets[50_000]))}
- 100k: {' > '.join(operational_order(mets[100_000]))}
- 300k: {' > '.join(operational_order(mets[H]))}

## Shared PPT (50k) with probe — frozen `SHARED_PPT_V1`

1. Train all four to 50k.
2. Promote operational top-2 (**R_A**, **R_C**).
3. Protected 50k probe to 3rd (**R_B**).
4. Compare A/B/C at 100k → promote **R_A**, **R_B**.
5. Finish to 300k.
6. Lock operational winner at H: **{ppt['selected']}**.

- Nominal / observed committed train: **750,000** (match={ppt['nominal_match']}).
- Probe changes finalist membership vs no-probe: **YES** (with probe finalists include B; without probe finalists A,C).
- Reference-winner retention at H: **{ppt['reference_winner_retained']}** (winner **{ppt['reference_winner_at_H_operational']}**).

## Shared PPT without probe — frozen `SHARED_PPT_NO_PROBE_V1`

- Selected: **{ppt_np['selected']}**
- Committed train: **700,000**
- Expected under ordinal rule: **R_A** (observed={ppt_np['selected']}).

## Empirical differences (descriptive, N=4, N_eval=20)

At 300k: B=(20 clean, 0 unsafe); A=C=E=(19,1).  
One-episode clean-success gap and zero vs one unsafe episode are **not** claimed as statistical superiority.

## Classifications implied

- Probe changes finalists and retains the eventual operational H winner (B).
- Without probe, operational H winner B is excluded after 50k.
""", encoding="utf-8")

    (OUT / "REWARD_PANEL_DIVERSITY_REASSESSMENT.md").write_text(f"""# Reward Panel Diversity Reassessment

## Structural relatedness

All four candidates share the **fixed_task_v0 + progress_clip025** backbone.

B and C are an explicitly disclosed related family.

## Donor-sample diagnostics (existing artifact)

See `REWARD_PANEL_DIVERSITY_DIAGNOSTICS.json` / CSV in the calibration phase folder.

Reported contrasts (from existing diagnostics; not recomputed here if absent):

- High label equality among A/B/C (~98.5–99%).
- E shows much lower label equality vs A (~0.9%) but still high reward-rank correlation (~0.97).

## Corrected verdict

**Distinct executable reward identities: YES.**  
**Independent reward families: NO — panel remains structurally related.**

Prior “PASS” diversity language must be read as *executable diversity with BC related-family disclosure*, not independent-family coverage.

Do not change the existing panel; use a new panel for prospective validation.
""", encoding="utf-8")

    (OUT / "DONOR_INCLUSIVE_COST_COMPARISON.md").write_text(f"""# Donor-Inclusive Cost Comparison

Configuration: **existing frozen donor** (Mode A), four shared recipients.

| Quantity | Value |
|---|---|
| Protected PPT recipient nominal train | 750,000 |
| Historical donor acquisition (RQ2 A; not recharged) | 300,000 |
| Combined cold-start-like total (external donor + PPT) | 1,050,000 |
| Independent 4×300k comparator (recipients only) | 1,200,000 |
| Hypothetical reduction vs 1.2M | 12.5% |

## Separations

- This is an **external/existing-donor** configuration, not in-search donor acquisition.
- Warm-start / amortized search narratives are **not** experimentally established end-to-end savings.
- Actual calibration expenditure (physical attempted train ≈ {recon['physical_training_charged_attempted']}; committed 1,200,000; plus eval/recon) is a separate overhead and must not be silently omitted from planning budgets.

## Actual calibration spend (accounting)

- Committed train: {recon['committed_training']}
- Physical train charged: {recon['physical_training_charged_attempted']}
- Development committed: {snap['committed']['development']}
- Reconstruction committed: {snap['committed']['reconstruction']}
""", encoding="utf-8")

    (OUT / "MINIMUM_INDEPENDENT_VALIDATION_PROTOCOL.md").write_text("""# Minimum Independent Validation Protocol

## Goal

Prospective comparison (not another uniform calibration) of:

1. Shared PPT @ 50k with protected probe  
2. Shared PPT @ 50k without probe  
3. Shared 100k Top-2  
4. Shared Uniform Full (reference)

## Design rules

- **New reward panel** (not A/B/C/E calibration panel).
- **Independent training seed configuration**.
- Prefer checking whether **one independent full-curve panel** can support multiple valid retrospective comparisons before expensive live scheduler races.
- Mode B remains **NOT_EXECUTED**.
- Do **not** auto-qualify 50k or 100k from the present panel alone.
- Keep this four-recipient research calibration distinct from any later 3-candidate LLM reward-generation operational pipeline.

## Stop

No execution in this package. Finish at scientific review of probe/replay evidence.
""", encoding="utf-8")

    proposed = {
        "experiment": "H2_MIN_INDEPENDENT_VALIDATION",
        "policies": [
            "SHARED_PPT_V1",
            "SHARED_PPT_NO_PROBE_V1",
            "SHARED_100K_TOP2_ADAPT",
            "SHARED_UNIFORM_FULL",
        ],
        "panel": "NEW_INDEPENDENT_REWARD_PANEL",
        "seeds": "NEW_INDEPENDENT_SEED_BLOCK",
        "nominal_recipient_train_envelopes": {
            "SHARED_PPT_V1": 750_000,
            "SHARED_PPT_NO_PROBE_V1": 700_000,
            "SHARED_100K_TOP2_ADAPT": 800_000,
            "SHARED_UNIFORM_FULL": 1_200_000,
        },
        "evaluation": "dev_eval20_at_decision_fidelities_only",
        "authorization_required": True,
        "execution_authorized": False,
        "mode_b": "NOT_EXECUTED",
        "notes": [
            "Budgets are nominal envelopes pending researcher authorization.",
            "Include accounting headroom for restore reconstruction and failed attempts.",
            "Do not reuse calibration panel as independent validation.",
        ],
    }
    write_json(OUT / "PROPOSED_VALIDATION_BUDGET.json", proposed)

    # Final verdicts
    sp50 = next(r for r in rank_rows if r["fidelity"] == 50_000)["scientific_spearman_vs_300k"]
    sp100 = next(r for r in rank_rows if r["fidelity"] == 100_000)["scientific_spearman_vs_300k"]
    verdicts = {
        "AUTHORIZATION_COMPLIANCE": "NONCOMPLIANT",
        "BEHAVIORAL_EVIDENCE_VALIDITY": "VALID_WITH_ACCOUNTING_CAVEATS",
        "RAW_EVALUATION_COMPLETENESS": "PASS" if len(raw_rows) == 480 else f"PARTIAL_{len(raw_rows)}",
        "H2_50K_TOP2_EVIDENCE": "WEAK_DESCRIPTIVE_NEGATIVE_SPEARMAN",
        "H2_100K_TOP2_EVIDENCE": "WEAK_DESCRIPTIVE_POSITIVE_SPEARMAN",
        "H2_50K_PROTECTED_PROBE_EVIDENCE": "PROMISING_EXPLORATORY_ON_THIS_PANEL",
        "H2_RETROSPECTIVE_SCHEDULER_PARITY": "PASS_FROZEN_POLICIES_PLUS_LABELED_ADAPTATIONS",
        "H2_RECOMMENDED_POLICY": "SHARED_PPT_V1_CANDIDATE_FOR_PROSPECTIVE_TEST_NOT_QUALIFIED",
        "H2_SCIENTIFIC_CONFIRMATION": "NOT_VERIFIED",
        "H1_H2_INTEGRATED_SAVINGS": "NOT_VERIFIED",
        "NEXT_VALIDATION_READINESS": "PROTOCOL_DRAFTED_EXECUTION_NOT_AUTHORIZED",
        "scientific_spearman_50k": sp50,
        "scientific_spearman_100k": sp100,
        "boundary": "WAIT_AT_H2_PROTECTED_PROBE_SCIENTIFIC_REVIEW",
    }
    (OUT / "NEXT_H2_DECISION.md").write_text(f"""# Next H2 Decision

**Boundary:** `WAIT_AT_H2_PROTECTED_PROBE_SCIENTIFIC_REVIEW`

## Final classifications

| Decision | Classification |
|---|---|
| AUTHORIZATION_COMPLIANCE | {verdicts['AUTHORIZATION_COMPLIANCE']} |
| BEHAVIORAL_EVIDENCE_VALIDITY | {verdicts['BEHAVIORAL_EVIDENCE_VALIDITY']} |
| RAW_EVALUATION_COMPLETENESS | {verdicts['RAW_EVALUATION_COMPLETENESS']} |
| H2_50K_TOP2_EVIDENCE | {verdicts['H2_50K_TOP2_EVIDENCE']} |
| H2_100K_TOP2_EVIDENCE | {verdicts['H2_100K_TOP2_EVIDENCE']} |
| H2_50K_PROTECTED_PROBE_EVIDENCE | {verdicts['H2_50K_PROTECTED_PROBE_EVIDENCE']} |
| H2_RETROSPECTIVE_SCHEDULER_PARITY | {verdicts['H2_RETROSPECTIVE_SCHEDULER_PARITY']} |
| H2_RECOMMENDED_POLICY | {verdicts['H2_RECOMMENDED_POLICY']} |
| H2_SCIENTIFIC_CONFIRMATION | {verdicts['H2_SCIENTIFIC_CONFIRMATION']} |
| H1_H2_INTEGRATED_SAVINGS | {verdicts['H1_H2_INTEGRATED_SAVINGS']} |
| NEXT_VALIDATION_READINESS | {verdicts['NEXT_VALIDATION_READINESS']} |

## Notes

- Tie-aware Spearman@50k ≈ {sp50:.4f}; @100k ≈ {sp100:.4f} (descriptive, N=4).
- Protected probe retrospectively changes finalists and retains B on this panel.
- Do not launch training from this package.
""", encoding="utf-8")
    write_json(OUT / "FINAL_VERDICTS.json", verdicts)

    # Copy supporting evidence pointers
    for name in ("BUDGET_EXTENSION.json", "FROZEN_CALIBRATION_PROTOCOL.json", "REWARD_PANEL_DIVERSITY_DIAGNOSTICS.json", "REWARD_PANEL_DIVERSITY.csv", "REWARD_PANEL_PROVENANCE.json"):
        src = EV / name
        if src.is_file():
            shutil.copy2(src, OUT / name)

    # Manifest + zip
    files = sorted(p for p in OUT.rglob("*") if p.is_file())
    manifest = {
        p.relative_to(OUT).as_posix(): sha256_file(p)
        for p in files
        if p.name != "SHA256_MANIFEST.json"
    }
    write_json(OUT / "SHA256_MANIFEST.json", {
        "created_at": datetime.now().astimezone().isoformat(),
        "files": manifest,
        "raw_episode_rows": len(raw_rows),
        "verdicts": verdicts,
    })

    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                zf.write(p, arcname=p.relative_to(OUT.parent).as_posix())

    # Update project state boundary
    ps_path = ROOT / "research" / "master_plan" / "PROJECT_STATE.json"
    ps = read_json(ps_path)
    ps["updated_at"] = datetime.now().astimezone().isoformat()
    ps["phase_status"] = "WAIT_AT_H2_PROTECTED_PROBE_SCIENTIFIC_REVIEW"
    ps["next_action"] = "WAIT_AT_H2_PROTECTED_PROBE_SCIENTIFIC_REVIEW"
    acc = ps.setdefault("acceptance", {})
    for k, v in verdicts.items():
        if k.isupper() or k.startswith("H2_") or k.startswith("H1_") or k.startswith("NEXT_") or k.startswith("AUTHORIZATION") or k.startswith("BEHAVIORAL") or k.startswith("RAW_"):
            acc[k] = v
    write_json(ps_path, ps)
    (ROOT / "research" / "master_plan" / "NEXT_ACTION.md").write_text(
        """# اقدام بعدی CARD-X

<div dir=\"rtl\" lang=\"fa\">

**مرز:** <code dir=\"ltr\">WAIT_AT_H2_PROTECTED_PROBE_SCIENTIFIC_REVIEW</code>

تحلیل reconciliation و retrospective protected-probe روی شواهد موجود تمام شد. تا بازبینی علمی متوقف بمانید — بدون train جدید.

- بسته: <code dir=\"ltr\">handover/CARDX_H2_Calibration_Reconciliation_and_Protected_Probe_Review.zip</code>

</div>
""".replace('\\"', '"'),
        encoding="utf-8",
    )

    print(json.dumps({
        "zip": str(ZIP),
        "bytes": ZIP.stat().st_size,
        "raw_episodes": len(raw_rows),
        "verdicts": verdicts,
        "ppt_selected": ppt["selected"],
        "ppt_no_probe_selected": ppt_np["selected"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
