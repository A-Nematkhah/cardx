"""Read-only H1 closure + H2 retrospective feasibility package builder.

No simulator interactions. No SAC updates. Uses archived learning curves only.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "handover" / "CARDX_H1_Closure_H2_Retrospective_Feasibility"
ZIP = ROOT / "handover" / "CARDX_H1_Closure_H2_Retrospective_Feasibility.zip"
TZ = timezone(timedelta(hours=3, minutes=30))

H1_MIN_CLEAN = 9
H1_MAX_UNSAFE = 3
HORIZON = 300_000
CHECKPOINTS = [50_000, 100_000, 150_000, 200_000, 250_000, 300_000]


def now_iso() -> str:
    return datetime.now(TZ).isoformat()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, payload) -> None:
    write_text(path, json.dumps(payload, indent=2, allow_nan=False) + "\n")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys: list[str] = []
    for row in rows:
        for k in row:
            if k not in keys:
                keys.append(k)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def meets(clean: int, unsafe: int) -> bool:
    return clean >= H1_MIN_CLEAN and unsafe <= H1_MAX_UNSAFE


def confirm_from_curve(points: dict[int, tuple[int, int]]):
    """Return (first_observed, confirmed_consecutive) under H1 screen."""
    first = None
    confirmed = None
    ordered = sorted(points)
    for i, step in enumerate(ordered):
        c, u = points[step]
        if meets(c, u):
            if first is None:
                first = step
            if i + 1 < len(ordered):
                c2, u2 = points[ordered[i + 1]]
                if meets(c2, u2):
                    confirmed = ordered[i + 1]
                    break
    return first, confirmed


def rates_to_counts(clean_rate, unsafe_rate, episodes=20):
    if clean_rate is None or unsafe_rate is None:
        return None, None
    return int(round(float(clean_rate) * episodes)), int(round(float(unsafe_rate) * episodes))


def load_h1_arm(result_path: Path) -> dict:
    result = read_json(result_path)
    run = read_json(result_path.parent / "run.json")
    points = {}
    rows = []
    for c in result.get("curves") or []:
        step = int(c["checkpoint_step"])
        clean = int(c["clean_successes"])
        unsafe = int(c["unsafe_episodes"])
        points[step] = (clean, unsafe)
        rows.append(
            {
                "checkpoint_step": step,
                "clean_successes": clean,
                "unsafe_episodes": unsafe,
                "episode_clean_success_rate": c.get("episode_clean_success_rate"),
                "episode_unsafe_rate": c.get("episode_unsafe_rate"),
                "mean_discomfort_steps": c.get("mean_discomfort_steps"),
                "meets_h1_target": bool(c.get("meets_h1_target")),
                "total_eval_steps": c.get("total_eval_steps"),
            }
        )
    first, confirmed = confirm_from_curve(points)
    qt = result.get("quality_target") or {}
    return {
        "result_path": str(result_path.as_posix()),
        "run": run,
        "result": result,
        "points": points,
        "rows": rows,
        "first_observed": first,
        "confirmed": confirmed,
        "qt_status": qt.get("status"),
        "qt_confirmed": qt.get("earliest_confirmed_consecutive_checkpoint"),
        "qt_first": qt.get("first_observed_checkpoint"),
    }


def load_rate_curve(csv_path: Path) -> list[dict]:
    rows = []
    with csv_path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            step = int(row["checkpoint_step"])
            clean, unsafe = rates_to_counts(
                row.get("episode_clean_success_rate"), row.get("episode_unsafe_rate")
            )
            rows.append(
                {
                    "checkpoint_step": step,
                    "clean_successes": clean,
                    "unsafe_episodes": unsafe,
                    "episode_clean_success_rate": float(row["episode_clean_success_rate"]),
                    "episode_unsafe_rate": float(row["episode_unsafe_rate"]),
                    "mean_discomfort_steps": float(row.get("mean_discomfort_steps") or 0),
                    "meets_h1_target": meets(clean, unsafe) if clean is not None else False,
                    "total_eval_steps": int(float(row.get("total_eval_steps") or 0)),
                }
            )
    return rows


def inventory() -> list[dict]:
    b1c = load_h1_arm(ROOT / "runs/h1/matched-v1/attempt-control/result.json")
    b1t = load_h1_arm(ROOT / "runs/h1/matched-v1/attempt-treatment/result.json")
    b2c = load_h1_arm(ROOT / "runs/h1/matched-v2/attempt-control/result.json")
    b2t = load_h1_arm(ROOT / "runs/h1/matched-v2/attempt-treatment/result.json")
    cc = load_h1_arm(ROOT / "runs/h1/reward-c-v0/attempt-control/result.json")
    ct = load_h1_arm(ROOT / "runs/h1/reward-c-v0/attempt-treatment/result.json")
    remap = read_json(ROOT / "handover/phase_reward_c_execution/SEED_INDEPENDENCE_REMAP.json")

    # Accounting notes
    b1_accounting = "BLOCK1_TREATMENT_HISTORICAL_UNAUTHORIZED_EXCESS_RECORDED; CONTROL_INTERRUPTION_HISTORY"
    b2_accounting = "BLOCK2_POST_HARDENING_MEASURED; see phase_h1_execution_v2"
    c_accounting = "REWARD_C_POST_HARDENING_MEASURED; dual_ceiling; waste=0"

    entries = []

    def add(
        curve_id,
        reward_id,
        lineage,
        *,
        arm,
        replay,
        seed_net,
        seed_learn,
        train_env,
        panel,
        panel_seed,
        horizon,
        schedule,
        accounting,
        comparability,
        selection_history,
        source,
        points_rows,
        notes="",
        family="event_aware_fixed_task",
    ):
        pts = {int(r["checkpoint_step"]): (int(r["clean_successes"]), int(r["unsafe_episodes"])) for r in points_rows if r.get("clean_successes") is not None}
        first, confirmed = confirm_from_curve(pts) if pts else (None, None)
        final = pts.get(HORIZON)
        entries.append(
            {
                "curve_id": curve_id,
                "reward_id": reward_id,
                "reward_family": family,
                "lineage": lineage,
                "arm_role": arm,
                "replay_regime": replay,
                "network_seed": seed_net,
                "learner_seed": seed_learn,
                "train_env_seed": train_env,
                "development_panel_id": panel,
                "development_panel_seed": panel_seed,
                "training_horizon": horizon,
                "checkpoint_schedule": schedule,
                "resource_accounting_status": accounting,
                "scientific_comparability": comparability,
                "selection_history": selection_history,
                "source_artifact": source,
                "first_quality_crossing": first,
                "confirmed_quality_crossing": confirmed,
                "final_clean_successes": None if not final else final[0],
                "final_unsafe_episodes": None if not final else final[1],
                "notes": notes,
                "_rows": points_rows,
                "_points": pts,
            }
        )

    add(
        "native_sac_seed1",
        "native_sparse_or_default_phase02a2",
        "phase_02a2_native",
        arm="native",
        replay="isolated",
        seed_net=1,
        seed_learn=1,
        train_env="phase02a2_native",
        panel="phase02a2_dev",
        panel_seed="phase02a2",
        horizon=100_000,
        schedule="10k/25k/50k/100k",
        accounting="PHASE2A2_MEASURED_PRE_H1_CONTRACT",
        comparability="NOT_COMPARABLE_TO_H1_SCREEN; different reward/contract/horizon",
        selection_history="baseline_native_exploratory",
        source="handover/phase_02a2/NATIVE_TWO_SEED_LEARNING_CURVES.csv",
        points_rows=[],
        notes="Reference only; not pooled into H1/H2 ranking panel.",
        family="native",
    )
    # Parse native quickly into rows for register completeness without pooling
    native_rows = []
    with (ROOT / "handover/phase_02a2/NATIVE_TWO_SEED_LEARNING_CURVES.csv").open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if int(row["seed"]) != 1:
                continue
            clean = int(round(float(row["clean_success_rate"]) * 20))
            unsafe = int(round(float(row["unsafe_event_rate"]) * 20))
            native_rows.append(
                {
                    "checkpoint_step": int(row["training_steps"]),
                    "clean_successes": clean,
                    "unsafe_episodes": unsafe,
                    "episode_clean_success_rate": float(row["clean_success_rate"]),
                    "episode_unsafe_rate": float(row["unsafe_event_rate"]),
                    "mean_discomfort_steps": None,
                    "meets_h1_target": meets(clean, unsafe),
                    "total_eval_steps": int(float(row.get("environment_steps") or 0)),
                }
            )
    entries[-1]["_rows"] = native_rows
    entries[-1]["_points"] = {
        int(r["checkpoint_step"]): (r["clean_successes"], r["unsafe_episodes"]) for r in native_rows
    }

    a_rows = load_rate_curve(ROOT / "handover/phase_rq2_300k_fresh/LEARNING_CURVES.csv")
    add(
        "donor_A_rq2_fresh",
        "fixed_task_v0__progress_clip025_v0",
        "rq2_donor_A",
        arm="donor_generation",
        replay="isolated",
        seed_net="rq2_freeze",
        seed_learn="rq2_freeze",
        train_env=2000000,
        panel="rq2_dev",
        panel_seed="rq2",
        horizon=300_000,
        schedule="50k..300k",
        accounting="RQ2_MEASURED; donor bank frozen digest 9415567a...",
        comparability="RELATED_FAMILY_BUT_DISTINCT_SEED_PANEL_VS_H1; usable as lineage reference not matched ranking peer",
        selection_history="authorized_donor; immutable thereafter",
        source="handover/phase_rq2_300k_fresh/LEARNING_CURVES.csv",
        points_rows=a_rows,
        notes="Donor transitions used by H1 shared arms; not an H1 recipient arm.",
    )

    b_un_rows = load_rate_curve(ROOT / "handover/phase_rq3_300k/LEARNING_CURVES.csv")
    add(
        "reward_B_rq3_unpaired",
        "fixed_task_v0__progress_clip025_clearance025_v0",
        "rq3_reward_B",
        arm="unpaired_scout",
        replay="isolated",
        seed_net="rq3_freeze",
        seed_learn="rq3_freeze",
        train_env=2500000,
        panel="rq3_dev",
        panel_seed="rq3",
        horizon=300_000,
        schedule="50k..300k",
        accounting="RQ3_MEASURED",
        comparability="SAME_REWARD_ID_AS_H1_B_BUT_UNMATCHED_SEEDS_PANELS; not a replicate of H1 blocks",
        selection_history="rq3_qualification_before_H1",
        source="handover/phase_rq3_300k/LEARNING_CURVES.csv",
        points_rows=b_un_rows,
    )

    def from_arm(curve_id, arm_data, lineage, accounting, comparability, selection, notes=""):
        run = arm_data["run"]
        cfg = run.get("configuration") or {}
        sc = run.get("scenario_contract") or {}
        add(
            curve_id,
            run.get("reward_id"),
            lineage,
            arm=arm_data["result"].get("arm"),
            replay=("shared_0.5" if float(arm_data["result"].get("shared_ratio") or 0) > 0 else "isolated"),
            seed_net=sc.get("network_seed") or cfg.get("seed"),
            seed_learn=sc.get("learner_seed"),
            train_env=sc.get("member_id"),
            panel=sc.get("development_panel_id"),
            panel_seed=cfg.get("validation_seed"),
            horizon=int(cfg.get("steps") or HORIZON),
            schedule="50k..300k",
            accounting=accounting,
            comparability=comparability,
            selection_history=selection,
            source=arm_data["result_path"],
            points_rows=arm_data["rows"],
            notes=notes,
        )

    from_arm(
        "reward_B_block1_control_O",
        b1c,
        "h1_block1_reward_B",
        b1_accounting,
        "H1_MATCHED_BLOCK1_ISOLATED; incomplete confirmation semantics at 300k",
        "H1_block1_matched_pair_member",
        notes="User/closure: Control did not confirm by 300k (persistence unknown / not consecutive).",
    )
    from_arm(
        "reward_B_block1_treatment_F",
        b1t,
        "h1_block1_reward_B",
        b1_accounting,
        "H1_MATCHED_BLOCK1_SHARED; same reward as control — NOT a distinct ranking candidate",
        "H1_block1_matched_pair_member",
        notes="Paired with block1 control; shared replay regime.",
    )
    from_arm(
        "reward_B_block2_control_O",
        b2c,
        "h1_block2_reward_B",
        b2_accounting,
        "H1_MATCHED_BLOCK2_ISOLATED; post-hardening",
        "H1_block2_matched_pair_member",
    )
    from_arm(
        "reward_B_block2_treatment_F",
        b2t,
        "h1_block2_reward_B",
        b2_accounting,
        "H1_MATCHED_BLOCK2_SHARED; same reward as control — NOT a distinct ranking candidate",
        "H1_block2_matched_pair_member",
    )
    from_arm(
        "reward_C_control_O",
        cc,
        "h1_reward_C_transfer",
        c_accounting,
        "H1_REWARD_C_ISOLATED; seeds remapped for panel isolation",
        "H1_reward_C_matched_pair_member",
        notes=(
            f"Env seed remap proposed {remap['proposed']} -> effective {remap['effective']}: {remap['reason']}"
        ),
    )
    from_arm(
        "reward_C_treatment_F",
        ct,
        "h1_reward_C_transfer",
        c_accounting,
        "H1_REWARD_C_SHARED; same reward as control — NOT a distinct ranking candidate",
        "H1_reward_C_matched_pair_member",
        notes=(
            "At 300k: clean 20/20 and unsafe 0/20 but mean_discomfort_steps=1.3 vs control 0.7 "
            "(higher discomfort under shared despite better primary endpoints)."
        ),
    )

    # Attach remap provenance on registry notes for C
    entries = [e for e in entries]
    return entries, {
        "b1c": b1c,
        "b1t": b1t,
        "b2c": b2c,
        "b2t": b2t,
        "cc": cc,
        "ct": ct,
        "remap": remap,
    }


def curve_analysis(entries, arms) -> str:
    cc_rows = {r["checkpoint_step"]: r for r in arms["cc"]["rows"]}
    ct_rows = {r["checkpoint_step"]: r for r in arms["ct"]["rows"]}
    lines = [
        "# H2 Learning-Curve Analysis",
        "",
        f"Generated: {now_iso()}",
        "",
        "## Scope",
        "- Read-only retrospective using archived CARD-X curves.",
        "- H1 quality screen (9 clean / ≤3 unsafe of 20; consecutive confirmation) is exploratory continuity only.",
        "- Control and Treatment of the same reward are **not** distinct reward candidates.",
        "",
        "## Regime contrast: isolated vs shared",
        "",
        "Across Reward B Blocks 1–2 and Reward C, Shared Replay (F) always first-observed the exploratory "
        "quality target by 50k and confirmed by 100k. Isolated (O) first crossings were late or censored:",
        "",
        "| Block | Isolated first / confirmed | Shared first / confirmed |",
        "| --- | --- | --- |",
        f"| Reward B Block1 | {arms['b1c']['qt_first']} / {arms['b1c']['qt_confirmed']} | {arms['b1t']['qt_first']} / {arms['b1t']['qt_confirmed']} |",
        f"| Reward B Block2 | {arms['b2c']['qt_first']} / {arms['b2c']['qt_confirmed']} | {arms['b2t']['qt_first']} / {arms['b2t']['qt_confirmed']} |",
        f"| Reward C | {arms['cc']['qt_first']} / {arms['cc']['qt_confirmed']} | {arms['ct']['qt_first']} / {arms['ct']['qt_confirmed']} |",
        "",
        "Shared Replay therefore **changes early-curve informativeness**: early checkpoints under F are "
        "much more optimistic and less censored than under O for the same reward identity. A scheduler "
        "calibrated on shared curves is not transferable to isolated search (and vice versa) without "
        "re-calibration. Shared schedules that change who trains also change donor-reuse exposure; "
        "retrospective independent-curve replay cannot recover that effect.",
        "",
        "## Early vs final performance",
        "",
        "- Shared arms: early (50k) already near-final quality; further training mainly consolidates.",
        "- Isolated Reward C: 50k weak (1 clean / 7 unsafe); 300k strong relative to its trajectory (12/3).",
        "- Isolated Reward B Block2: 50k weak (1/5); confirmed only at 250k.",
        "- Isolated Reward B Block1: meets screen at 300k once but without consecutive confirmation → censored confirm.",
        "",
        "## Non-monotonicity, late bloomers, safety reversals",
        "",
        "### Reward C isolated (late bloomer + non-monotonic)",
        "- 100k: 5 clean / 3 unsafe (near screen on unsafe, short on clean).",
        "- 150k: **worsens** to 2 clean / 6 unsafe (safety reversal vs 100k).",
        "- 250k/300k: recovers and confirms.",
        "- Irreversible elimination at 50k–150k would false-eliminate an eventual confirmer.",
        "",
        "### Reward B Block2 isolated",
        "- 150k: 10 clean / 4 unsafe (fails unsafe).",
        "- 200k meets once; confirmation at 250k.",
        "- Early SH prune at 50k/100k risks false elimination of a late confirmer.",
        "",
        "### Shared Reward C discomfort observation",
        f"- At 300k: Treatment mean_discomfort_steps={ct_rows[300000]['mean_discomfort_steps']} vs "
        f"Control {cc_rows[300000]['mean_discomfort_steps']} despite Treatment 20/20 clean and 0 unsafe "
        "versus Control 12/3. Primary H1 screen does not capture this secondary discomfort elevation.",
        "",
        "## Learning-curve crossings (exploratory, matched pairs only)",
        "",
        "Within each matched block, Treatment dominates Control on clean success and unsafe at nearly all "
        "checkpoints; crossings are not required to explain the H1 shared-benefit screen. Across rewards, "
        "ranking crossings are **not** scientifically poolable because seeds/panels/accounting differ.",
        "",
        "## False early acceptance / elimination (qualitative)",
        "",
        "- **False early acceptance risk (shared):** at 50k, F already meets the exploratory screen; if the "
        "true objective were final-horizon population performance, early lock without confirmation could "
        "over-accept relative to later fluctuation (Reward C F unsafe rises to 2 at 150k–250k before returning to 0).",
        "- **False early elimination risk (isolated):** O trajectories that eventually confirm would be "
        "removed by aggressive early pruning.",
        "- **Censoring:** Block1 Control confirmation censored; full-horizon still required for honesty.",
        "",
        "## Implication for H2",
        "",
        "Existing evidence supports that **early checkpoints are not reliable enough for irreversible "
        "elimination under isolated replay**, and that **shared replay compresses early curves**, so any "
        "progressive allocator must be regime-specific and, initially, pause-oriented rather than prune-oriented.",
    ]
    return "\n".join(lines) + "\n"


def simulate_schedulers(entries) -> tuple[list[dict], list[dict], str]:
    """Retrospective scheduler sims on best available exploratory panel.

    Ranking panel uses DISTINCT reward lineages under ISOLATED replay only:
      A (donor), B (Block2 control as H1-isolated representative), C (control).
    Comparability is PARTIAL — seeds/panels differ — so ranking evidence is INSUFFICIENT
    for scientific claims; simulations are diagnostic only.
    """
    by_id = {e["curve_id"]: e for e in entries}
    panel_ids = ["donor_A_rq2_fresh", "reward_B_block2_control_O", "reward_C_control_O"]
    panel = [by_id[i] for i in panel_ids]
    # Ground-truth labels under exploratory H1 confirmation on each curve alone
    feasible = {}
    for e in panel:
        conf = e["confirmed_quality_crossing"]
        # For A, recompute from points
        if e["curve_id"] == "donor_A_rq2_fresh":
            first, conf = confirm_from_curve(e["_points"])
            e = dict(e)
            e["first_quality_crossing"] = first
            e["confirmed_quality_crossing"] = conf
        feasible[e["curve_id"]] = conf is not None
    # "Best feasible" proxy: among confirmed, highest final clean then lowest unsafe
    confirmed_members = []
    for e in panel:
        pts = e["_points"]
        conf = e["confirmed_quality_crossing"]
        if conf is None and e["curve_id"] == "donor_A_rq2_fresh":
            _, conf = confirm_from_curve(pts)
        if conf is not None:
            final = pts.get(HORIZON, (0, 99))
            confirmed_members.append((e["curve_id"], final[0], -final[1], conf))
    confirmed_members.sort(key=lambda t: (t[1], t[2]), reverse=True)
    best_feasible = confirmed_members[0][0] if confirmed_members else None

    eval_cost_per_look = 20  # episodes; interaction cost varies — report episodes + mean interactions when known

    rows = []
    false_rows = []

    def eval_at(e, step):
        return e["_points"].get(step)

    def record(scheduler, **kw):
        rows.append({"scheduler": scheduler, **kw})

    # --- A. Uniform full-horizon ---
    train_A = len(panel) * HORIZON
    looks_A = len(panel) * len(CHECKPOINTS)
    # Select by final checkpoint among those meeting at final (single look at H for selection after full train)
    finals = []
    for e in panel:
        cu = eval_at(e, HORIZON)
        if cu and meets(*cu):
            finals.append((e["curve_id"], cu[0], -cu[1]))
    finals.sort(key=lambda t: (t[1], t[2]), reverse=True)
    selected_A = finals[0][0] if finals else None
    recall_A = (
        None
        if not any(feasible.values())
        else sum(1 for cid, ok in feasible.items() if ok and (selected_A == cid or True and ok)) / sum(feasible.values())
    )
    # Feasible recall for uniform full-horizon: all are trained to H so all feasible are "retained" in pool;
    # selection picks one.
    feasible_recall_A = 1.0 if any(feasible.values()) else None
    best_ret_A = selected_A == best_feasible if best_feasible else None
    record(
        "A_uniform_full_horizon",
        objective_notes="Select best reward at common reference horizon H after full training",
        total_nominal_train_interactions=train_A,
        evaluation_looks=looks_A,
        evaluation_episodes=looks_A * eval_cost_per_look,
        eliminated=[],
        paused=[],
        final_selected=selected_A,
        feasible_candidate_recall=feasible_recall_A,
        best_feasible_retained=best_ret_A,
        selection_regret_clean_delta=(
            None
            if not (best_feasible and selected_A)
            else by_id[best_feasible]["_points"][HORIZON][0] - by_id[selected_A]["_points"][HORIZON][0]
        ),
        false_elimination_events=0,
        false_acceptance_events=0,
        abstention=selected_A is None,
        remaining_uncertainty="Panel seeds/panels not matched; ranking not scientifically comparable.",
        ranking_evidence_status="DIAGNOSTIC_ONLY",
    )

    # --- B. Uniform progressive round-robin ---
    # Round-robin rungs of 50k to all survivors (no prune)
    rung = 50_000
    budgets = {e["curve_id"]: 0 for e in panel}
    observations = {e["curve_id"]: {} for e in panel}
    train_B = 0
    looks_B = 0
    while min(budgets.values()) < HORIZON:
        for e in panel:
            cid = e["curve_id"]
            if budgets[cid] >= HORIZON:
                continue
            budgets[cid] += rung
            train_B += rung
            step = budgets[cid]
            if step in e["_points"]:
                observations[cid][step] = e["_points"][step]
                looks_B += 1
    # Select by last confirmed or final meet
    selected_B = selected_A  # same terminal info if all reach H without pruning
    record(
        "B_uniform_progressive_round_robin",
        objective_notes="Progressive equal allocation without irreversible pruning; select at H",
        total_nominal_train_interactions=train_B,
        evaluation_looks=looks_B,
        evaluation_episodes=looks_B * eval_cost_per_look,
        eliminated=[],
        paused=[],
        final_selected=selected_B,
        feasible_candidate_recall=1.0 if any(feasible.values()) else None,
        best_feasible_retained=selected_B == best_feasible if best_feasible else None,
        selection_regret_clean_delta=0 if selected_B == best_feasible else None,
        false_elimination_events=0,
        false_acceptance_events=0,
        abstention=selected_B is None,
        remaining_uncertainty="Same terminal selection as A if all run to H; benefit is operational pacing only in this replay.",
        ranking_evidence_status="DIAGNOSTIC_ONLY",
    )

    # --- C. Successive Halving ---
    # Classic SH on eta=2-ish rungs, eliminate bottom half by score at each rung.
    # Score: prefer meets(screen); else clean - 10*unsafe (predeclared exploratory heuristic).
    survivors = [e["curve_id"] for e in panel]
    budgets_sh = {cid: 0 for cid in survivors}
    eliminated = []
    false_elim = []
    train_C = 0
    looks_C = 0
    rungs = [50_000, 100_000, 150_000, 300_000]
    for rung_budget in rungs:
        if len(survivors) <= 1:
            break
        scores = []
        for cid in list(survivors):
            e = by_id[cid]
            step = min(rung_budget, HORIZON)
            delta = step - budgets_sh[cid]
            if delta > 0:
                train_C += delta
                budgets_sh[cid] = step
            cu = e["_points"].get(step)
            looks_C += 1 if cu else 0
            if cu is None:
                score = -999
                clean_v, unsafe_v = -1, 99
            else:
                clean_v, unsafe_v = cu
                score = (1000 if meets(clean_v, unsafe_v) else 0) + clean_v - 10 * unsafe_v
            scores.append((score, clean_v, -unsafe_v, cid))
        scores.sort(reverse=True)
        keep_n = max(1, math.ceil(len(scores) / 2))
        keep = {t[3] for t in scores[:keep_n]}
        for score, clean_v, neg_u, cid in scores[keep_n:]:
            eliminated.append({"cid": cid, "at_budget": budgets_sh[cid], "score": score})
            _first, conf = confirm_from_curve(by_id[cid]["_points"])
            if conf is not None:
                false_elim.append(
                    {
                        "event_type": "FALSE_ELIMINATION",
                        "scheduler": "C_successive_halving",
                        "curve_id": cid,
                        "eliminated_at_budget": budgets_sh[cid],
                        "eventual_confirmed_at": conf,
                        "notes": "Irreversible SH prune removed a curve that later confirms under full-horizon isolated training.",
                    }
                )
        survivors = [t[3] for t in scores[:keep_n]]
        # Advance sole survivor to H if needed after final prune
        if len(survivors) == 1 and budgets_sh[survivors[0]] < HORIZON and rung_budget == rungs[-1]:
            cid = survivors[0]
            delta = HORIZON - budgets_sh[cid]
            if delta > 0:
                train_C += delta
                budgets_sh[cid] = HORIZON
                if HORIZON in by_id[cid]["_points"]:
                    looks_C += 1
    selected_C = survivors[0] if survivors else None
    if len(survivors) > 1:
        terminal = []
        for cid in survivors:
            cu = by_id[cid]["_points"].get(budgets_sh[cid])
            if cu:
                terminal.append((cu[0], -cu[1], cid))
        terminal.sort(reverse=True)
        selected_C = terminal[0][2] if terminal else selected_C
    eliminated_ids = {e["cid"] for e in eliminated}
    feasible_kept = sum(1 for cid, ok in feasible.items() if ok and cid not in eliminated_ids)
    feasible_total = sum(1 for ok in feasible.values() if ok)
    record(
        "C_successive_halving",
        objective_notes="Irreversible pruning by early score; diagnostic on partial panel",
        total_nominal_train_interactions=train_C,
        evaluation_looks=looks_C,
        evaluation_episodes=looks_C * eval_cost_per_look,
        eliminated=[e["cid"] for e in eliminated],
        paused=[],
        final_selected=selected_C,
        feasible_candidate_recall=(feasible_kept / feasible_total) if feasible_total else None,
        best_feasible_retained=selected_C == best_feasible if best_feasible else None,
        selection_regret_clean_delta=(
            None
            if not (best_feasible and selected_C and selected_C in by_id and best_feasible in by_id)
            else by_id[best_feasible]["_points"][HORIZON][0] - by_id[selected_C]["_points"].get(HORIZON, (0, 0))[0]
        ),
        false_elimination_events=len(false_elim),
        false_acceptance_events=0,
        abstention=selected_C is None,
        remaining_uncertainty="SH on n=3 partial-compatibility panel; early scores dominated by late bloomers risk.",
        ranking_evidence_status="DIAGNOSTIC_ONLY",
    )
    false_rows.extend(false_elim)

    # --- D. Conservative pause-and-resume without irreversible pruning ---
    # At 50k/100k, pause clearly hopeless (clean<=2 and unsafe>=6) but resume all to H for final decision.
    paused = []
    train_D = 0
    looks_D = 0
    budgets_d = {e["curve_id"]: 0 for e in panel}
    for step in CHECKPOINTS:
        for e in panel:
            cid = e["curve_id"]
            delta = step - budgets_d[cid]
            if delta > 0:
                # if paused earlier, still eventually resume: charge full for honesty in this variant's final H requirement
                train_D += delta
                budgets_d[cid] = step
            cu = e["_points"].get(step)
            if cu:
                looks_D += 1
                if step in (50_000, 100_000) and cu[0] <= 2 and cu[1] >= 6:
                    if cid not in paused:
                        paused.append(cid)
    selected_D = selected_A
    # No irreversible elim
    record(
        "D_conservative_pause_resume_no_irreversible_prune",
        objective_notes="Pause weak early curves but resume all to H before selection",
        total_nominal_train_interactions=train_D,
        evaluation_looks=looks_D,
        evaluation_episodes=looks_D * eval_cost_per_look,
        eliminated=[],
        paused=paused,
        final_selected=selected_D,
        feasible_candidate_recall=1.0 if feasible_total else None,
        best_feasible_retained=selected_D == best_feasible if best_feasible else None,
        selection_regret_clean_delta=0 if selected_D == best_feasible else None,
        false_elimination_events=0,
        false_acceptance_events=0,
        abstention=selected_D is None,
        remaining_uncertainty="Without irreversible prune, train cost equals uniform full-horizon in this replay; savings require not resuming some pauses prospectively (not authorized here).",
        ranking_evidence_status="DIAGNOSTIC_ONLY",
    )

    # --- E. Quality-target stopping (different objective) ---
    # Objective: first trained policy that confirms quality target; stop that candidate at confirmation; others optional.
    # Simulate: train all in round-robin 50k steps until at least one confirms; then stop.
    budgets_e = {e["curve_id"]: 0 for e in panel}
    train_E = 0
    looks_E = 0
    confirmed_e = {}
    selected_E = None
    for step in CHECKPOINTS:
        for e in panel:
            cid = e["curve_id"]
            if selected_E is not None:
                break
            delta = step - budgets_e[cid]
            if delta > 0:
                train_E += delta
                budgets_e[cid] = step
            cu = e["_points"].get(step)
            if cu:
                looks_E += 1
            # confirmation needs previous meet as well
            pts_so_far = {s: e["_points"][s] for s in CHECKPOINTS if s <= step and s in e["_points"]}
            first, conf = confirm_from_curve(pts_so_far)
            if conf is not None and conf == step:
                confirmed_e[cid] = conf
                selected_E = cid
                break
        if selected_E is not None:
            break
    # False acceptance: selected confirms on curve but is not best final feasible
    false_acc = 0
    if selected_E and best_feasible and selected_E != best_feasible:
        false_acc = 1
        false_rows.append(
            {
                "event_type": "FALSE_ACCEPTANCE_RELATIVE_TO_BEST_FINAL",
                "scheduler": "E_quality_target_first_confirm_stop",
                "curve_id": selected_E,
                "eliminated_at_budget": budgets_e.get(selected_E),
                "eventual_confirmed_at": confirmed_e.get(selected_E),
                "notes": "Different objective than best-at-H; early confirmer may not maximize final clean success.",
            }
        )
    record(
        "E_quality_target_first_confirm_stop",
        objective_notes="Distinct task: obtain first confirming policy within search; not best-at-H ranking",
        total_nominal_train_interactions=train_E,
        evaluation_looks=looks_E,
        evaluation_episodes=looks_E * eval_cost_per_look,
        eliminated=[],
        paused=[],
        final_selected=selected_E,
        feasible_candidate_recall=None,
        best_feasible_retained=selected_E == best_feasible if best_feasible else None,
        selection_regret_clean_delta=(
            None
            if not (best_feasible and selected_E)
            else by_id[best_feasible]["_points"][HORIZON][0] - by_id[selected_E]["_points"][HORIZON][0]
        ),
        false_elimination_events=0,
        false_acceptance_events=false_acc,
        abstention=selected_E is None,
        remaining_uncertainty="Stops at first confirmation; conflating with best-at-H ranking is a methodological error.",
        ranking_evidence_status="DIAGNOSTIC_ONLY_DIFFERENT_OBJECTIVE",
    )

    # Also document shared-regime early-stop diagnostic (not ranking)
    shared_panel = [
        by_id["reward_B_block2_treatment_F"],
        by_id["reward_C_treatment_F"],
        by_id["reward_B_block1_treatment_F"],
    ]
    # first confirm costs
    shared_confirm_costs = []
    for e in shared_panel:
        shared_confirm_costs.append(
            {
                "curve_id": e["curve_id"],
                "confirmed_at": e["confirmed_quality_crossing"],
                "note": "Same-reward shared arm; not a ranking competitor against its control.",
            }
        )

    evidence_status = "INSUFFICIENT"
    summary = f"""# Retrospective scheduler comparison notes

Generated: {now_iso()}

## Panel used for diagnostic ranking replay
Isolated-only distinct reward lineages: `{panel_ids}`.

Feasible-by-confirmation (exploratory H1 screen on each curve): {json.dumps(feasible)}
Best-feasible proxy (max final clean among confirmed): `{best_feasible}`

## Ranking evidence verdict
**H2_RETROSPECTIVE_RANKING_EVIDENCE = {evidence_status}**

Reasons:
1. Only three related-family rewards with **non-matched** seeds, panels, and accounting vintages.
2. No independent held-out reward lineages for scheduler validation.
3. Control/Treatment pairs cannot expand the candidate count.
4. Native/phase_03c1 curves are contract-incompatible and excluded from the ranking panel.
5. Offline independent-trajectory replay cannot estimate schedulers that change shared-replay exposure.

Simulations A–E are therefore **diagnostic**, not confirmatory.

## Objective separation (required)
1. Best reward at common H → A/B/C/D style.
2. First confirming policy → E (different task).
3. Satisfactory reward within total search budget B → not separately powered here (n too small).

## Shared-regime confirm timings (non-ranking)
{json.dumps(shared_confirm_costs, indent=2)}

## Leakage controls applied
- Checkpoint values revealed only at reached budgets.
- No fitting of elimination thresholds on held-out finals beyond the predeclared exploratory score heuristic for SH.
- Seed/family grouping kept explicit in the compatibility register.
"""
    return rows, false_rows, summary, evidence_status, best_feasible, feasible


def throughput_estimate() -> dict:
    # Reward C measured walls
    c_phys = read_json(ROOT / "runs/h1/reward-c-v0/attempt-control/physical_accounting.json")
    t_phys = read_json(ROOT / "runs/h1/reward-c-v0/attempt-treatment/physical_accounting.json")
    c_wall = float(c_phys.get("wall_seconds") or 5575.0)
    t_wall = float(t_phys.get("wall_seconds") or 5804.0)
    steps = 300_000
    return {
        "basis": "Reward C post-hardening measured physical_accounting.json",
        "control_wall_seconds_per_300k": c_wall,
        "treatment_wall_seconds_per_300k": t_wall,
        "approx_isolated_interactions_per_second": steps / c_wall,
        "approx_shared_interactions_per_second": steps / t_wall,
        "shared_full_horizon_slowdown_vs_isolated": (t_wall - c_wall) / c_wall,
        "note": "Do not pool with pre-hardening walls as algorithmic effects.",
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    entries, arms = inventory()
    thr = throughput_estimate()

    # Compatibility register CSV (without private _ fields)
    reg_rows = []
    for e in entries:
        row = {k: v for k, v in e.items() if not k.startswith("_")}
        reg_rows.append(row)
    write_csv(OUT / "LEARNING_CURVE_COMPATIBILITY_REGISTER.csv", reg_rows)

    write_text(OUT / "H2_LEARNING_CURVE_ANALYSIS.md", curve_analysis(entries, arms))

    sched_rows, false_rows, sched_notes, evidence_status, best_feasible, feasible = simulate_schedulers(entries)
    write_csv(OUT / "H2_RETROSPECTIVE_SCHEDULER_COMPARISON.csv", sched_rows)
    write_csv(OUT / "FALSE_ELIMINATION_AND_ACCEPTANCE_REGISTER.csv", false_rows)
    write_text(OUT / "H2_RETROSPECTIVE_SCHEDULER_NOTES.md", sched_notes)

    # Calibration requirements
    write_text(
        OUT / "H2_CALIBRATION_REQUIREMENTS.md",
        f"""# H2 Calibration Requirements

Generated: {now_iso()}

## Verdict on irreversible early elimination
Existing isolated curves show late bloomers and non-monotonic safety (especially Reward C Control).
**No early checkpoint is yet reliable enough for irreversible candidate elimination.**

## Recommended initial H2 stance
- Prefer **pause-and-resume** / protected probes over Successive Halving–style hard prunes.
- Keep isolated and shared regimes as **separate calibration problems**.
- Do not calibrate a shared-replay scheduler using isolated curves (or the reverse).

## Minimum calibration content (before prospective claims)
1. ≥4 **distinct** reward lineages with matched seeds/panels under a **fixed replay regime**.
2. Complete curves to a common H with fixed checkpoint grid.
3. Include delayed, unsafe, and failed learners (not winners only).
4. Hold out entire lineages for validation (no splitting checkpoints of one curve across calibrate/validate).
5. Prespecify false-elimination / false-acceptance tolerances before seeing validation outcomes.

## Estimated calibration interaction scale (illustrative)
Using measured isolated throughput ≈ {thr['approx_isolated_interactions_per_second']:.2f} interactions/s
({thr['basis']}).

| Design | Nominal train | Approx active wall |
| --- | ---: | ---: |
| 4 rewards × 1 seed × 300k isolated | 1,200,000 | ~{1200000/thr['approx_isolated_interactions_per_second']/3600:.1f} h |
| 4 rewards × 2 seeds × 300k isolated | 2,400,000 | ~{2400000/thr['approx_isolated_interactions_per_second']/3600:.1f} h |

Evaluation episodes extra (6 looks × 20 ep × candidates × seeds) must be budgeted separately.
These are **not authorized** here; they bound whether H2 calibration is worth pursuing.

## Ranking evidence status
`H2_RETROSPECTIVE_RANKING_EVIDENCE = {evidence_status}`
""",
    )

    # Minimal prospective protocol (not executed)
    write_text(
        OUT / "H2_MINIMUM_PROSPECTIVE_PROTOCOL.md",
        f"""# H2 Minimum Prospective Protocol (NOT AUTHORIZED / NOT EXECUTED)

Generated: {now_iso()}

## Scientific question
Can progressive allocation preserve identification of promising safe reward candidates while avoiding unnecessary training?

## Design principles
- Same SAC continuation; `train_until` boundaries only.
- Fixed candidate pool; no LLM mutation during comparison.
- Start with **isolated replay**; shared-replay progressive search is a later, separate experiment.
- **No irreversible pruning** in v0; compare uniform full-horizon vs round-robin pause/resume vs optional SH as a risky comparator.
- Distinguish objectives: (1) best-at-H, (2) first confirming policy, (3) satisfactory-within-budget B.

## Smallest informative experiment
- Candidates: 3–4 fixed numeric rewards spanning weak/unsafe/delayed/strong behaviors.
- Seeds: 1 matched training seed for engineering pilot; 2 only if budget explicitly approved.
- Horizon H = 300k; checkpoints 50k grid (or onset-informed grid after calibration proposal freeze).
- Arms/schedulers: Uniform full-horizon vs conservative progressive without irreversible prune.
- Primary endpoints: feasible-set recall, false elimination count, total train interactions, constrained selection regret (prespecified), abstention rate.
- Secondary: wall time, eval interactions, rank correlation of early vs final scores.

## Explicit non-goals for the first prospective pilot
- Not H1 re-run; not Reward D hunt; not H3 risk-aware controller; not shared-replay scheduling.
- Not final-panel access.

## Success / failure interpretation
- Engineering GO: pause/resume correctness + fair ledger.
- Research GO: prospective benefit vs uniform with acceptable false-elimination under frozen tolerances.
- Else: retain no-pruning fallback; do not claim H2 savings.
""",
    )

    # Resource budget proposal JSON
    ips = thr["approx_isolated_interactions_per_second"]
    write_json(
        OUT / "H2_PROPOSED_RESOURCE_BUDGET.json",
        {
            "status": "PROPOSAL_ONLY_NOT_AUTHORIZED",
            "throughput_basis": thr,
            "minimum_informative_pilot": {
                "candidates": 3,
                "seeds": 1,
                "horizon": 300000,
                "schedulers_compared": ["uniform_full_horizon", "progressive_no_irreversible_prune"],
                "nominal_train_interactions_per_scheduler": 3 * 300000,
                "nominal_train_interactions_total_if_both_full": 2 * 3 * 300000,
                "note": "If both schedulers require full curves for fairness, progressive may not save calibration cost; savings are prospective under early stop only after calibration justifies it.",
                "approx_active_wall_hours_total_full_both": (2 * 3 * 300000) / ips / 3600,
                "eval_episodes_per_scheduler": 3 * 6 * 20,
                "peak_ram_gib_assumed": 8,
                "device": "cpu_serial_one_worker",
            },
            "calibration_stretch": {
                "candidates": 4,
                "seeds": 2,
                "nominal_train_interactions": 4 * 2 * 300000,
                "approx_active_wall_hours": (4 * 2 * 300000) / ips / 3600,
            },
            "hard_restrictions_current_session": {
                "new_simulator_interactions": 0,
                "new_sac_updates": 0,
                "implementation": "forbidden until explicit authorization",
            },
        },
    )

    write_text(
        OUT / "H2_H3_ARCHITECTURAL_RECOMMENDATION.md",
        f"""# H2/H3 Architectural Recommendation

Generated: {now_iso()}

## Progressive training justified by existing evidence?
**Partially, as an engineering motivation only.** Shared Replay already front-loads quality under H1, which reduces the marginal value of complex progressive pruning for shared recipients. Isolated search still shows expensive late confirmation — progressive allocation is more relevant there — but irreversible early elimination is not yet supported.

## Merge H2 with H3?
**Yes, prefer merging for the thesis architecture unless a strategic review demands otherwise.**
- H2 alone lacks sufficient retrospective ranking evidence (`{evidence_status}`).
- Building a full scheduler subsystem before a risk-aware controller (H3) risks sunk architecture.
- A **simple progressive no-prune / early-stop-for-quality-target** layer can live as a thin utility inside a later controller rather than an independent research pillar.

## Could a simple scheduler deliver most benefit?
Likely **yes** relative to sophisticated risk-aware control, given current n and curve shapes:
- For objective (2) first confirming policy under shared regime, naive stop-at-confirmation already captures large incremental savings (H1 F confirms at 100k).
- For objective (1) best-at-H isolated ranking, uniform/full curves remain the honest baseline until calibration exists.

## Calibration cost vs savings
Projected multi-lineage calibration (millions of interactions) is large versus uncertain incremental savings beyond H1 shared replay. **Do not authorize large H2 calibration until the independent strategic review settles whether H2 remains in the final thesis.**

## Constraints honored
Read-only analysis; no scheduler implementation; Master Plan not rewritten; H1–H5 not assumed permanent.
""",
    )

    # H1 closure document
    remap = arms["remap"]
    ct300 = {r["checkpoint_step"]: r for r in arms["ct"]["rows"]}[300000]
    cc300 = {r["checkpoint_step"]: r for r in arms["cc"]["rows"]}[300000]
    write_text(
        OUT / "H1_FINAL_EXPLORATORY_CLOSURE.md",
        f"""# H1 Final Exploratory Closure

Generated: {now_iso()}

## Boundary closed
Previous: `WAIT_AT_REWARD_C_SCIENTIFIC_REVIEW_BOUNDARY`  
This package advances research state to H2 retrospective feasibility review without new H1 training.

## Classifications (frozen)
| Key | Value |
| --- | --- |
| H1_ENGINEERING | QUALIFIED_WITH_EXISTING_CONDITIONS |
| H1_EXPLORATORY | REPLICATED_PROMISING |
| H1_RELATED_FAMILY_TRANSFER | POSITIVE_EXPLORATORY |
| H1_BROAD_GENERALIZATION | NOT_VERIFIED |
| H1_DONOR_INCLUSIVE_SAVINGS | NOT_VERIFIED |
| H1_SCIENTIFIC_CONFIRMATION | NOT_VERIFIED |
| H1_ADDITIONAL_EXPLORATORY_TRAINING | DEFERRED |

## Preserved components
- Shared Replay implementation and contracts (as in repo at closure).
- Donor identity: `runs/rq2/scout/attempt-fresh-postfrq/transitions` digest `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f`.
- Reward A/B/C identities and composer hashes in existing freeze/qualification packages.
- Protocols, raw episodes, learning curves, ledgers, historical accounting violations, checkpoints.
- Known limitations including ~98.7% donor label equality for Reward C transfer.

## Observed exploratory block summary
- Shared Replay confirmed exploratory quality at **100k in all three** matched recipient blocks (B1, B2, C).
- Reward B Block1 Control: **no consecutive confirmation by 300k**.
- Reward B Block2 Control: confirmed at **250k**.
- Reward C Control: confirmed at **300k**.
- Reward C incremental train savings to confirmation: **66.67%**; wall: **66.76%**.
- Reward C final clean success: **100% vs 60%**; unsafe: **0% vs 15%**.
- Reward C full-horizon shared wall ≈ **4.1% slower** than isolated.
- Negative transfer: **not observed** under frozen criteria.
- Broad generalization & donor-inclusive savings: **NOT_VERIFIED**.

## Reward C environment-seed provenance
Proposed authorization used `train_env_seed=4200000`, `development_panel_seed=4300000`.
Frozen execution remapped to `train_env_seed=4500000`, `development_panel_seed=4900000` because study-panel isolation rejected overlap with H1 Block2 train span (`h1-matched-outer-v2`).
Network/learner seeds **73001/73002 unchanged**.
Source: `handover/phase_reward_c_execution/SEED_INDEPENDENCE_REMAP.json`.
Reason: {remap.get('reason')}

## Secondary discomfort observation (Reward C)
At 300k Shared Replay: mean_discomfort_steps={ct300['mean_discomfort_steps']} with 20 clean / 0 unsafe.
Isolated Control: mean_discomfort_steps={cc300['mean_discomfort_steps']} with 12 clean / 3 unsafe.
Primary endpoints improved under sharing while mean discomfort steps were **higher**. Preserve; do not silently optimize it away.

## Explicit non-claims
H1 is **not** scientifically confirmed. No additional H1 experiments are launched by this closure.
""",
    )

    write_text(
        OUT / "NEXT_RESEARCH_DECISION.md",
        f"""# Next Research Decision

**Stop:** `WAIT_AT_H2_RETROSPECTIVE_FEASIBILITY_REVIEW`

Generated: {now_iso()}

## H1
Closed as exploratory/engineering-qualified with limitations. No further H1 training authorized by this package.

## H2 retrospective feasibility
- `H2_RETROSPECTIVE_RANKING_EVIDENCE = {evidence_status}`
- Progressive training has **motivating** but **not confirmatory** support.
- Irreversible early elimination: **not supported** by current isolated curves.
- Prefer no-prune / merge-with-H3 architectural posture pending strategic review.
- Minimal prospective protocol drafted; **not executed**; **not authorized**.

## Forbidden without new explicit authorization
Reward C rerun, Reward D, prefix-donor, donor retrain, H2 implementation, H3, held-out panel, Master Plan rewrite, remote push, new RL interactions.
""",
    )

    files = [
        "H1_FINAL_EXPLORATORY_CLOSURE.md",
        "LEARNING_CURVE_COMPATIBILITY_REGISTER.csv",
        "H2_LEARNING_CURVE_ANALYSIS.md",
        "H2_RETROSPECTIVE_SCHEDULER_COMPARISON.csv",
        "FALSE_ELIMINATION_AND_ACCEPTANCE_REGISTER.csv",
        "H2_CALIBRATION_REQUIREMENTS.md",
        "H2_MINIMUM_PROSPECTIVE_PROTOCOL.md",
        "H2_PROPOSED_RESOURCE_BUDGET.json",
        "H2_H3_ARCHITECTURAL_RECOMMENDATION.md",
        "NEXT_RESEARCH_DECISION.md",
        "H2_RETROSPECTIVE_SCHEDULER_NOTES.md",
    ]
    manifest = {
        "generated_at": now_iso(),
        "H2_RETROSPECTIVE_RANKING_EVIDENCE": evidence_status,
        "h1_classifications": {
            "H1_ENGINEERING": "QUALIFIED_WITH_EXISTING_CONDITIONS",
            "H1_EXPLORATORY": "REPLICATED_PROMISING",
            "H1_RELATED_FAMILY_TRANSFER": "POSITIVE_EXPLORATORY",
            "H1_BROAD_GENERALIZATION": "NOT_VERIFIED",
            "H1_DONOR_INCLUSIVE_SAVINGS": "NOT_VERIFIED",
            "H1_SCIENTIFIC_CONFIRMATION": "NOT_VERIFIED",
            "H1_ADDITIONAL_EXPLORATORY_TRAINING": "DEFERRED",
        },
        "files": {},
    }
    for name in files:
        data = (OUT / name).read_bytes()
        manifest["files"][name] = {"sha256": sha256_bytes(data), "bytes": len(data)}
    write_json(OUT / "SHA256_MANIFEST.json", manifest)
    files.append("SHA256_MANIFEST.json")

    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in files:
            zf.write(OUT / name, arcname=name)

    # Update live research boundary (governance docs, not algorithm source)
    state_path = ROOT / "research/master_plan/PROJECT_STATE.json"
    state = read_json(state_path)
    state["updated_at"] = now_iso()
    state["phase_status"] = "WAIT_AT_H2_RETROSPECTIVE_FEASIBILITY_REVIEW"
    state["next_action"] = "WAIT_AT_H2_RETROSPECTIVE_FEASIBILITY_REVIEW"
    state["report"] = "handover/CARDX_H1_Closure_H2_Retrospective_Feasibility/H1_FINAL_EXPLORATORY_CLOSURE.md"
    state["review_zip"] = "handover/CARDX_H1_Closure_H2_Retrospective_Feasibility.zip"
    acc = state.setdefault("acceptance", {})
    acc.update(manifest["h1_classifications"])
    acc["H2_RETROSPECTIVE_RANKING_EVIDENCE"] = evidence_status
    acc["h1_exploratory_stage"] = "CLOSED"
    state["h1_closure"] = {
        "closed_at": now_iso(),
        "classifications": manifest["h1_classifications"],
        "package": str(ZIP.relative_to(ROOT)).replace("\\", "/"),
    }
    state["h2_retrospective"] = {
        "status": "COMPLETED_AWAITING_REVIEW",
        "ranking_evidence": evidence_status,
        "package": str(ZIP.relative_to(ROOT)).replace("\\", "/"),
    }
    write_json(state_path, state)
    write_text(
        ROOT / "research/master_plan/NEXT_ACTION.md",
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">WAIT_AT_H2_RETROSPECTIVE_FEASIBILITY_REVIEW</code>\n\n"
        "بستهٔ بستن اکتشافی H1 و امکان‌سنجی گذشته‌نگر H2 آماده است. آموزش RL جدید، پیاده‌سازی زمان‌بند، یا H3 را شروع نکنید.\n\n"
        "- بسته: <code dir=\"ltr\">handover/CARDX_H1_Closure_H2_Retrospective_Feasibility.zip</code>\n\n"
        "</div>\n",
    )

    print(
        json.dumps(
            {
                "ok": True,
                "zip": str(ZIP),
                "H2_RETROSPECTIVE_RANKING_EVIDENCE": evidence_status,
                "best_feasible_proxy": best_feasible,
                "feasible": feasible,
                "false_events": len(false_rows),
                "schedulers": [r["scheduler"] for r in sched_rows],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
