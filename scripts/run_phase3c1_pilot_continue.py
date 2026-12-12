"""Continue Phase 3C.1 after donor completion / partial recipient failure (same frozen protocol)."""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import run_phase3c1_pilot as pilot  # noqa: E402
from cardx.experience.bank import ExperienceBank  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.transitions import write_json  # noqa: E402

EV = pilot.EV
PHASE = pilot.PHASE
PROTO = pilot.PROTO
ENV = pilot.ENV
# Authorized top-up replaces charged failed goal_A; counters are not reset.
LIMITS = {
    "train_probe": 135656,
    "development": int(PROTO["limits"]["development_interactions"]),
    "reconstruction": int(PROTO["limits"]["reconstruction"]),
}


def main():
    available, _, _ = memory_bytes()
    if available is not None and available < 2 << 30:
        write_json(EV / "CONTINUE_BLOCKED_RAM.json", {"available": available})
        print(json.dumps({"status": "blocked_ram", "available": available}))
        raise SystemExit(4)

    # Remove incomplete goal_A (no usable checkpoint)
    goal_a = EV / "goal_A"
    if goal_a.exists() and not (goal_a / "checkpoints").exists():
        shutil.rmtree(goal_a)
        scratch = EV / "scratch_goal_A"
        if scratch.exists():
            shutil.rmtree(scratch)

    bank = ExperienceBank.from_transition_archive(
        EV / "donor" / "transitions",
        bank_id="p03c1-donor-bank-25k",
        replicate_id="donor-41001",
        capacity=25000,
        env_contract=ENV,
        experiment_id="P03C1-donor",
        scenario_reservation=PROTO["scenario_reservations"]["donor_train"],
        ingestion_policy="complete",
        exclude_incomplete_episodes=False,
        expected_source_identity=json.loads((EV / "donor" / "run.json").read_text(encoding="utf-8"))["identity"],
    )
    write_json(PHASE / "DONOR_MANIFEST.json", {"identity": bank.identity.to_dict(), "count": len(bank), "resumed": True})
    write_json(PHASE / "BANK_VALIDATION.json", {
        "status": "PASS", "count": len(bank), "writeable": bool(bank.pre_obs.flags.writeable),
        "content_digest": bank.identity.content_digest, "resumed": True,
    })

    journal = BudgetJournal(pilot.BUDGET, LIMITS)
    wall0 = time.perf_counter()
    curve_rows: list = []
    episode_rows: list = []
    resource_rows: list = []
    init_fps: dict = {}
    relabel_profile: list = []

    plan = [
        ("goal_A", ROOT / "configs" / "phase3c1-goal.json", "ctrl_goal_oriented", 0.0),
        ("goal_B", ROOT / "configs" / "phase3c1-goal.json", "ctrl_goal_oriented", 0.5),
        ("safety_A", ROOT / "configs" / "phase3c1-safety.json", "ctrl_safety_oriented", 0.0),
        ("safety_B", ROOT / "configs" / "phase3c1-safety.json", "ctrl_safety_oriented", 0.5),
    ]
    try:
        for name, cfg, rid, ratio in plan:
            root = EV / name
            if root.exists() and (root / "final_train_summary.json").exists():
                print("SKIP train", name, flush=True)
            else:
                if root.exists():
                    shutil.rmtree(root)
                print("TRAIN", name, flush=True)
                root = pilot.train_run(
                    name=name, config_path=cfg, reward_id=rid, shared_ratio=ratio,
                    bank=bank if ratio > 0 else None, journal=journal, wall0=wall0,
                    resource_rows=resource_rows, init_fingerprints=init_fps,
                    attempt_suffix="-cont1",
                )
            print("EVAL", name, flush=True)
            pilot.eval_run(
                name=name, reward_id=rid, shared_ratio=ratio, run_root=root,
                journal=journal, curve_rows=curve_rows, episode_rows=episode_rows,
                resource_rows=resource_rows, attempt_suffix="-cont1",
            )
            if ratio > 0:
                for boundary in pilot.EVAL_BOUNDARIES:
                    tb = root / f"train_boundary_{boundary}.json"
                    if not tb.exists():
                        continue
                    ad = (json.loads(tb.read_text(encoding="utf-8")).get("adapter") or {})
                    st = ad.get("sampler_stats") or {}
                    relabel_profile.append({
                        "arm": name, "boundary": boundary,
                        "actual_shared_ratio": st.get("actual_shared_ratio"),
                        "shared_samples": st.get("shared_samples"),
                        "own_samples": st.get("own_samples"),
                        "gradient_batches_with_shared": ad.get("gradient_batches_with_shared"),
                    })

        init_check = {
            "goal_A_vs_B": init_fps.get("goal_A") == init_fps.get("goal_B") if "goal_A" in init_fps and "goal_B" in init_fps else None,
            "safety_A_vs_B": init_fps.get("safety_A") == init_fps.get("safety_B") if "safety_A" in init_fps and "safety_B" in init_fps else None,
            "fingerprints": init_fps,
        }
        write_json(EV / "INIT_PARAM_EQUALITY.json", init_check)
        pilot.write_csv(PHASE / "RECIPIENT_LEARNING_CURVES.csv", curve_rows)
        pilot.write_csv(PHASE / "EPISODE_RESULTS.csv", episode_rows)
        pilot.write_csv(PHASE / "SAMPLING_AND_RELABEL_PROFILE.csv", relabel_profile or [{"note": "none"}])
        matched = []
        for rid in ("ctrl_goal_oriented", "ctrl_safety_oriented"):
            for boundary in pilot.EVAL_BOUNDARIES:
                a = next(r for r in curve_rows if r["reward_id"] == rid and r["condition"] == "A" and r["training_steps"] == boundary)
                b = next(r for r in curve_rows if r["reward_id"] == rid and r["condition"] == "B" and r["training_steps"] == boundary)
                matched.append({
                    "reward_id": rid, "training_steps": boundary,
                    "A_success": a["success_rate"], "B_success": b["success_rate"],
                    "A_unsafe": a["unsafe_event_rate"], "B_unsafe": b["unsafe_event_rate"],
                    "A_progress": a["mean_normalized_goal_progress"], "B_progress": b["mean_normalized_goal_progress"],
                    "A_updates": a["n_updates_at_checkpoint"], "B_updates": b["n_updates_at_checkpoint"],
                    "updates_matched": a["n_updates_at_checkpoint"] == b["n_updates_at_checkpoint"],
                    "B_actual_shared_ratio": b.get("actual_shared_ratio"),
                })
        pilot.write_csv(PHASE / "MATCHED_FRESH_COMPARISON.csv", matched)
        snap = journal.snapshot()
        write_json(EV / "EXECUTION_SUMMARY.json", {
            "status": "completed_after_memory_guard_resume",
            "wall_seconds_continue": time.perf_counter() - wall0,
            "budget": snap,
            "init_param_equality": init_check,
            "scientific_h1": "NOT_VERIFIED",
            "prior_stop": "Host memory guard during first goal_A attempt",
        })
        pilot.write_csv(EV / "RESOURCE_ALL.csv", resource_rows)
        print(json.dumps({"status": "ok", "budget_attempted": snap["attempted"], "init": init_check}, indent=2, default=str))
    except BudgetExceeded as exc:
        write_json(EV / "STOP_CONTINUE.json", {"error": str(exc)})
        print(json.dumps({"status": "budget_stop", "error": str(exc)}))
        raise SystemExit(3)


if __name__ == "__main__":
    main()
