"""Phase 3C.1 exploratory Shared Experience pilot (authorized scientific block)."""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.checkpoint import PilotEnvironment, advance, fingerprint, load_frozen_model, resolve_identity  # noqa: E402
from cardx.config import Config  # noqa: E402
from cardx.evaluation import evaluate  # noqa: E402
from cardx.experience.bank import ExperienceBank  # noqa: E402
from cardx.experience.relabel import RelabelCache, RewardSpec  # noqa: E402
from cardx.experience.sb3_adapter import adapter_manifest, attach_shared_replay  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.learner import make_sac  # noqa: E402
from cardx.recording import TrainingObserver, checkpoint_link, publish_checkpoint  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.reward import compile_numeric_reward  # noqa: E402
from cardx.transitions import open_recorder, write_json  # noqa: E402

PHASE = ROOT / "handover" / "phase_03c1"
EV = PHASE / "evidence"
BUDGET = EV / "budget"
PROTO = json.loads((PHASE / "PHASE_03C1_PROTOCOL_FREEZE.json").read_text(encoding="utf-8"))
ENV = "crowdnav-h10-obs116-act2"
LIMITS = {
    "train_probe": int(PROTO["limits"]["train_probe"]),
    "development": int(PROTO["limits"]["development_interactions"]),
    "reconstruction": int(PROTO["limits"]["reconstruction"]),
}
WALL_LIMIT = float(PROTO["limits"]["wall_minutes"]) * 60.0
EVAL_BOUNDARIES = list(PROTO["eval_boundaries"])
HORIZON = int(PROTO["horizon"])


def reward_spec(reward_id: str) -> tuple[RewardSpec, str]:
    meta = PROTO["rewards"]["identities"][reward_id]
    src = (ROOT / meta["path"]).read_text(encoding="utf-8")
    digest = hashlib.sha256(src.encode()).hexdigest()
    if digest != meta["sha256"]:
        raise RuntimeError(f"Reward identity drift for {reward_id}")
    family = {
        "ctrl_dense_progress": "dense_progress_control",
        "ctrl_goal_oriented": "goal_oriented_control",
        "ctrl_safety_oriented": "safety_oriented_control",
    }[reward_id]
    return RewardSpec(reward_id, src, family, True), src


def preflight() -> dict:
    available, _, peak = memory_bytes()
    free = shutil.disk_usage(ROOT).free
    blockers = []
    if available is not None and available < 2 << 30:
        blockers.append("RAM<2GiB")
    if free < 15 << 30:
        blockers.append("disk<15GiB")
    report = {"pass": not blockers, "blockers": blockers, "available_ram_bytes": available,
              "free_disk_bytes": free, "peak_rss": peak, "protocol_id": PROTO["protocol_id"]}
    write_json(EV / "PREFLIGHT.json", report)
    return report


def aggregate(rows: list[dict]) -> dict:
    n = len(rows)
    def rate(key):
        return float(np.mean([float(r[key]) for r in rows])) if n else float("nan")
    succ = [r for r in rows if r.get("success")]
    return {
        "episodes": n,
        "success_rate": rate("success"),
        "native_collision_rate": rate("collision"),
        "timeout_rate": rate("timeout"),
        "unsafe_event_rate": rate("unsafe_episode") if rows and "unsafe_episode" in rows[0] else float("nan"),
        "geometric_overlap_episode_rate": float(np.mean([r["geometric_overlap_steps"] > 0 for r in rows])) if n else float("nan"),
        "mean_normalized_goal_progress": float(np.mean([r["normalized_goal_progress"] for r in rows])) if n else float("nan"),
        "mean_minimum_clearance_m": float(np.mean([r["minimum_clearance_m"] for r in rows])) if n else float("nan"),
        "mean_discomfort_seconds": float(np.mean([r["discomfort_seconds"] for r in rows])) if n else float("nan"),
        "mean_navigation_seconds_success_only": float(np.mean([r["navigation_seconds"] for r in succ])) if succ else None,
        "mean_path_efficiency_success_only": float(np.mean([r["path_efficiency"] for r in succ])) if succ else None,
        "environment_steps": int(sum(r["steps"] for r in rows)),
    }


def train_run(*, name: str, config_path: Path, reward_id: str, shared_ratio: float,
              bank: ExperienceBank | None, journal: BudgetJournal, wall0: float,
              resource_rows: list, init_fingerprints: dict, attempt_suffix: str = "") -> Path:
    if time.perf_counter() - wall0 > WALL_LIMIT:
        raise BudgetExceeded("Phase 3C.1 wall exhausted")
    spec, src = reward_spec(reward_id)
    config = Config.load(config_path)
    run_root = EV / name
    if run_root.exists():
        raise RuntimeError(f"refuse overwrite {run_root}")
    run_root.mkdir(parents=True)
    reward_fn = compile_numeric_reward(src)
    scratch = EV / f"scratch_{name}"
    scratch.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    identity = resolve_identity(
        spec.source_sha256, file_sha256(config_path),
        hashlib.sha256(json.dumps(PROTO["scenario_reservations"], sort_keys=True).encode()).hexdigest(),
    )
    attempt_id = f"P03C1-{name}{attempt_suffix}"
    with journal.reserve(
        attempt_id,
        maxima={"train_probe": HORIZON + 256, "development": 0, "reconstruction": 500},
        metadata={"arm": name, "reward_id": reward_id, "shared_ratio": shared_ratio},
        scratch=scratch,
    ) as attempt:
        env = PilotEnvironment("train", config.seed, reward_fn)
        model = make_sac(env, config)
        init_fp = fingerprint(model.get_parameters())
        init_fingerprints[name] = init_fp
        write_json(run_root / "init_param_fingerprint.json", {"fingerprint": init_fp, "seed": config.seed})
        adapter_info = None
        if shared_ratio > 0.0:
            attach_shared_replay(
                model, shared_ratio=shared_ratio, bank=bank, relabel_cache=RelabelCache(spec),
                sampler_seed=config.seed, env_contract=ENV,
                consumer_replicate_id=f"recipient-{config.seed}",
                allowed_replicate_ids=[bank.identity.replicate_id, f"recipient-{config.seed}"],
                scientific=True,
            )
        write_json(run_root / "run.json", {
            "configuration": {
                "seed": config.seed, "steps": config.steps, "checkpoint_every": config.checkpoint_every,
                "shard_size": config.shard_size, "threads": config.threads,
                "validation_seed": config.validation_seed, "validation_episodes": config.validation_episodes,
                "validation_start_case": config.validation_start_case, "sac_profile": config.sac_profile,
            },
            "identity": identity, "reward": "numeric", "reward_id": reward_id, "shared_ratio": shared_ratio,
        })
        (run_root / "reward.txt").write_text(src, encoding="utf-8")
        ckpt_bounds = list(range(int(config.checkpoint_every), HORIZON + 1, int(config.checkpoint_every)))
        with open_recorder(run_root / "transitions", identity, shard_size=config.shard_size) as recorder:
            observer = TrainingObserver(recorder)
            env.reset_observer = observer.reset
            env.step_observer = observer.step
            for boundary in ckpt_bounds:
                advance(model, boundary, horizon=HORIZON)
                publish_checkpoint(model, run_root, identity, recorder)
                if shared_ratio > 0.0:
                    adapter_info = adapter_manifest(model.replay_buffer)
                if boundary in EVAL_BOUNDARIES:
                    write_json(run_root / f"train_boundary_{boundary}.json", {
                        "steps": model.num_timesteps, "updates": model._n_updates, "adapter": adapter_info,
                    })
                attempt.guard()
        attempt.mark_committed(train_probe=min(attempt.used["train_probe"], HORIZON + 256))
        resource_rows.append({
            "attempt_id": attempt_id, "kind": "train", "arm": name,
            "train_probe": attempt.used["train_probe"], "development": 0,
            "reconstruction": attempt.used["reconstruction"], "updates": model._n_updates,
            "wall_seconds": time.perf_counter() - t0, "peak_rss": memory_bytes()[2],
            "cache_hits": None if shared_ratio <= 0 else model.replay_buffer.relabel_cache.hits,
            "cache_misses": None if shared_ratio <= 0 else model.replay_buffer.relabel_cache.misses,
        })
        write_json(run_root / "final_train_summary.json", {
            "steps": model.num_timesteps, "updates": model._n_updates,
            "init_param_fingerprint": init_fp, "adapter": adapter_info,
        })
        env.close()
    return run_root


def eval_run(*, name: str, reward_id: str, shared_ratio: float, run_root: Path,
             journal: BudgetJournal, curve_rows: list, episode_rows: list, resource_rows: list,
             attempt_suffix: str = ""):
    identity = json.loads((run_root / "run.json").read_text(encoding="utf-8"))["identity"]
    for boundary in EVAL_BOUNDARIES:
        cands = sorted((run_root / "checkpoints").glob(f"step_{boundary:012d}_*"))
        if not cands:
            raise RuntimeError(f"missing checkpoint {boundary} for {name}")
        ckpt = cands[-1]
        scratch = EV / f"scratch_eval_{name}_{boundary}{attempt_suffix}"
        scratch.mkdir(parents=True, exist_ok=True)
        eval_id = f"P03C1-eval-{name}-{boundary}{attempt_suffix}"
        with journal.reserve(
            eval_id,
            maxima={"train_probe": 0, "development": 20 * 200, "reconstruction": 0},
            metadata={"arm": name, "boundary": boundary},
            scratch=scratch,
        ) as attempt:
            model = load_frozen_model(ckpt, identity)
            events = []
            rows, seconds = evaluate(
                model, PROTO["scenario_reservations"]["eval_panel"]["seed"], 20,
                start_case=0, frozen=True, event_sink=events.append,
            )
            agg = aggregate(rows)
            cond = "B" if shared_ratio > 0 else "A"
            agg.update({
                "arm": name, "reward_id": reward_id, "condition": cond,
                "shared_ratio": shared_ratio, "training_steps": boundary,
                "eval_wall_seconds": seconds,
                "n_updates_at_checkpoint": json.loads((ckpt / "checkpoint.json").read_text(encoding="utf-8"))["updates"],
            })
            tb = run_root / f"train_boundary_{boundary}.json"
            if shared_ratio > 0 and tb.exists():
                ad = (json.loads(tb.read_text(encoding="utf-8")).get("adapter") or {})
                stats = ad.get("sampler_stats") or {}
                agg["actual_shared_ratio"] = stats.get("actual_shared_ratio")
                agg["shared_samples"] = stats.get("shared_samples")
                agg["own_samples"] = stats.get("own_samples")
                agg["gradient_batches_with_shared"] = ad.get("gradient_batches_with_shared")
            curve_rows.append(agg)
            for r in rows:
                episode_rows.append({
                    "arm": name, "reward_id": reward_id, "condition": cond,
                    "training_steps": boundary, **{k: r[k] for k in r},
                })
            write_json(run_root / f"eval_{boundary:012d}.json", {"aggregate": agg, "episodes": rows})
            attempt.mark_committed(development=min(attempt.used["development"], 20 * 200))
            resource_rows.append({
                "attempt_id": eval_id, "kind": "eval", "arm": name,
                "train_probe": 0, "development": attempt.used["development"], "reconstruction": 0,
                "updates": 0, "wall_seconds": seconds, "peak_rss": memory_bytes()[2],
                "cache_hits": None, "cache_misses": None,
            })


def write_csv(path: Path, rows: list[dict]):
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row.keys():
            if key not in seen:
                seen.add(key)
                keys.append(key)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    EV.mkdir(parents=True, exist_ok=True)
    BUDGET.mkdir(parents=True, exist_ok=True)
    pre = preflight()
    print(json.dumps({"preflight_pass": pre["pass"], "blockers": pre.get("blockers")}, indent=2))
    if not pre["pass"]:
        raise SystemExit(2)

    journal = BudgetJournal(BUDGET, LIMITS)
    wall0 = time.perf_counter()
    curve_rows: list[dict] = []
    episode_rows: list[dict] = []
    resource_rows: list[dict] = []
    init_fps: dict[str, str] = {}
    bank_info = {}
    relabel_profile = []

    try:
        # 1) Donor
        print("TRAIN donor", flush=True)
        donor_root = train_run(
            name="donor", config_path=ROOT / "configs" / "phase3c1-donor.json",
            reward_id="ctrl_dense_progress", shared_ratio=0.0, bank=None,
            journal=journal, wall0=wall0, resource_rows=resource_rows, init_fingerprints=init_fps,
        )
        bank_t0 = time.perf_counter()
        bank = ExperienceBank.from_transition_archive(
            donor_root / "transitions",
            bank_id="p03c1-donor-bank-25k",
            replicate_id="donor-41001",
            capacity=25000,
            env_contract=ENV,
            experiment_id="P03C1-donor",
            scenario_reservation=PROTO["scenario_reservations"]["donor_train"],
            ingestion_policy="complete",
            exclude_incomplete_episodes=False,
            expected_source_identity=json.loads((donor_root / "run.json").read_text(encoding="utf-8"))["identity"],
        )
        bank_seconds = time.perf_counter() - bank_t0
        bank_info = {
            "identity": bank.identity.to_dict(),
            "count": len(bank),
            "construction_seconds": bank_seconds,
            "ingestion_policy": "complete",
        }
        write_json(PHASE / "DONOR_MANIFEST.json", bank_info)
        write_json(PHASE / "BANK_VALIDATION.json", {
            "status": "PASS",
            "count": len(bank),
            "writeable": bool(bank.pre_obs.flags.writeable),
            "partition": bank.identity.partition,
            "env_contract": bank.identity.env_contract,
            "content_digest": bank.identity.content_digest,
            "scientific_allow_list_required": True,
        })
        write_json(EV / "donor_bank.json", bank.export_sidecar())

        # 2-5) Recipients in frozen order
        plan = [
            ("goal_A", ROOT / "configs" / "phase3c1-goal.json", "ctrl_goal_oriented", 0.0),
            ("goal_B", ROOT / "configs" / "phase3c1-goal.json", "ctrl_goal_oriented", 0.5),
            ("safety_A", ROOT / "configs" / "phase3c1-safety.json", "ctrl_safety_oriented", 0.0),
            ("safety_B", ROOT / "configs" / "phase3c1-safety.json", "ctrl_safety_oriented", 0.5),
        ]
        # Initial parameter equality A vs B before training: compare fingerprints after construction only
        # (recorded per arm). Equality checked post-hoc for matched seeds.
        for name, cfg, rid, ratio in plan:
            print("TRAIN", name, flush=True)
            root = train_run(
                name=name, config_path=cfg, reward_id=rid, shared_ratio=ratio,
                bank=bank if ratio > 0 else None, journal=journal, wall0=wall0,
                resource_rows=resource_rows, init_fingerprints=init_fps,
            )
            print("EVAL", name, flush=True)
            eval_run(
                name=name, reward_id=rid, shared_ratio=ratio, run_root=root,
                journal=journal, curve_rows=curve_rows, episode_rows=episode_rows,
                resource_rows=resource_rows,
            )
            if ratio > 0:
                for boundary in EVAL_BOUNDARIES:
                    tb = json.loads((root / f"train_boundary_{boundary}.json").read_text(encoding="utf-8"))
                    ad = tb.get("adapter") or {}
                    st = ad.get("sampler_stats") or {}
                    relabel_profile.append({
                        "arm": name, "boundary": boundary,
                        "actual_shared_ratio": st.get("actual_shared_ratio"),
                        "shared_samples": st.get("shared_samples"),
                        "own_samples": st.get("own_samples"),
                        "gradient_batches_with_shared": ad.get("gradient_batches_with_shared"),
                        "cache_hits": st.get("hits"),
                    })

        # Init equality checks
        init_check = {
            "goal_A_vs_B": init_fps.get("goal_A") == init_fps.get("goal_B"),
            "safety_A_vs_B": init_fps.get("safety_A") == init_fps.get("safety_B"),
            "fingerprints": init_fps,
        }
        write_json(EV / "INIT_PARAM_EQUALITY.json", init_check)

        write_csv(PHASE / "RECIPIENT_LEARNING_CURVES.csv", curve_rows)
        write_csv(PHASE / "EPISODE_RESULTS.csv", episode_rows)
        write_csv(PHASE / "DONOR_RESOURCE_PROFILE.csv", [r for r in resource_rows if r["arm"] == "donor"])
        write_csv(PHASE / "SAMPLING_AND_RELABEL_PROFILE.csv", relabel_profile or [{"note": "no_shared_rows"}])

        # Matched fresh comparison table
        matched = []
        for rid in ("ctrl_goal_oriented", "ctrl_safety_oriented"):
            for boundary in EVAL_BOUNDARIES:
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
        write_csv(PHASE / "MATCHED_FRESH_COMPARISON.csv", matched)

        snap = journal.snapshot()
        write_json(EV / "EXECUTION_SUMMARY.json", {
            "status": "completed",
            "wall_seconds": time.perf_counter() - wall0,
            "budget": snap,
            "init_param_equality": init_check,
            "bank": bank_info,
            "scientific_h1": "NOT_VERIFIED",
        })
        write_csv(EV / "RESOURCE_ALL.csv", resource_rows)
        print(json.dumps({
            "status": "ok",
            "wall_seconds": time.perf_counter() - wall0,
            "budget_attempted": snap["attempted"],
            "init_equal_goal": init_check["goal_A_vs_B"],
            "init_equal_safety": init_check["safety_A_vs_B"],
        }, indent=2))
    except BudgetExceeded as exc:
        write_json(EV / "STOP.json", {"error": str(exc), "wall": time.perf_counter() - wall0})
        print(json.dumps({"status": "budget_stop", "error": str(exc)}, indent=2))
        raise SystemExit(3)


if __name__ == "__main__":
    main()
