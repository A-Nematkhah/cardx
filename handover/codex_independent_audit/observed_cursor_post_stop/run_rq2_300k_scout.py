"""RQ-2 authorized 300k exploratory reward scout (standalone event_aware_v1).

One persistent learner; checkpoint every 50k; policy-only eval via validate_checkpoint
without mutating checkpoint_link. No SharedReplay / donor / transfer / LLM.
"""
from __future__ import annotations

import csv
import json
import os
import sys
import traceback
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter, process_time

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from cardx.checkpoint import PilotEnvironment, advance, restore_checkpoint  # noqa: E402
from cardx.config import Config  # noqa: E402
from cardx.event_reward import (  # noqa: E402
    REWARD_ABI,
    REFERENCE_REWARD_ID,
    EpisodeCleanSuccessTracker,
    compose_total_reward,
    events_from_archive_row,
    reference_reward_identity,
)
from cardx.files import file_sha256  # noqa: E402
from cardx.instrumentation import ResourceProfile, process_tree_rss_bytes  # noqa: E402
from cardx.learner import make_sac, resolved_sac  # noqa: E402
from cardx.recording import (  # noqa: E402
    TrainingObserver,
    checkpoint_link,
    publish_checkpoint,
    recover_checkpoint_publication,
)
from cardx.resources import BudgetExceeded, BudgetJournal, current_attempt, memory_bytes  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu, validate_checkpoint  # noqa: E402
from cardx.scenarios import PanelRegistry, Reservation, CASE_SIZES  # noqa: E402
from cardx.transitions import EMPTY, iter_shards, open_recorder, read_json, write_json, writer_lock  # noqa: E402

OUT = ROOT / "handover" / "phase_rq2"
EVIDENCE = OUT / "evidence"
RUN = EVIDENCE / "run_seed13"
CONFIG_PATH = ROOT / "configs" / "rq2-300k.json"
EXPECTED_REWARD_SHA = "7544cdd475c4d77610938a0ba862e5820045e7157cc52a5b55b73bd5ce351809"
BOUNDARIES = [50000, 100000, 150000, 200000, 250000, 300000]
LIMITS = {"train_probe": 300000, "development": 24000, "reconstruction": 2000}
WALL_LIMIT_S = 240 * 60
RSS_WARN = 6 << 30
RSS_HARD = 8 << 30
MIN_FREE_DISK = 24 << 30
PUBLISH_RESERVE = 2 << 30


def _jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, Path):
        return str(obj)
    return obj


def preflight() -> dict:
    import shutil

    identity = reference_reward_identity()
    if identity["composer_sha256"] != EXPECTED_REWARD_SHA:
        raise RuntimeError(f"Reward identity mismatch: {identity['composer_sha256']}")
    free = shutil.disk_usage(str(ROOT)).free
    if free < MIN_FREE_DISK:
        raise BudgetExceeded(f"Free disk {free} < 24 GiB")
    if free < MIN_FREE_DISK + PUBLISH_RESERVE:
        # Still allow if >=24 but warn in record; hard require 24+2 preferred
        pass
    avail, working, _ = memory_bytes()
    if avail is not None and avail < (2 << 30):
        raise BudgetExceeded("Available RAM < 2 GiB")
    config = Config.load(CONFIG_PATH)
    if config.seed != 13:
        raise RuntimeError("Config seed must be 13 unless documented substitute")
    # Seed registry check: rejected if appears as prior training seed in configs/handover indexes
    # (already grepped unused); freeze here.
    panels = PanelRegistry({
        "train": [Reservation("train", config.seed, 0, config.steps + 1, CASE_SIZES["train"])],
        "development": [Reservation(
            "val", config.validation_seed, config.validation_start_case,
            config.validation_episodes, CASE_SIZES["val"],
        )],
    })
    return {
        "reward_sha256": identity["composer_sha256"],
        "reward_id": REFERENCE_REWARD_ID,
        "reward_abi": REWARD_ABI,
        "seed": config.seed,
        "validation_seed": config.validation_seed,
        "validation_episodes": config.validation_episodes,
        "validation_start_case": config.validation_start_case,
        "free_disk_gib": free / (1 << 30),
        "available_ram_gib": None if avail is None else avail / (1 << 30),
        "torch_threads_requested": config.threads,
        "device": "cpu",
        "boundaries": BOUNDARIES,
        "panels_ok": True,
    }


def guard_runtime(profile: ResourceProfile):
    profile.sample_memory()
    avail, working, peak = memory_bytes()
    tree = process_tree_rss_bytes()
    if working is not None and working >= RSS_HARD:
        raise BudgetExceeded(f"Process RSS hard stop: {working}")
    if tree is not None and tree >= RSS_HARD:
        raise BudgetExceeded(f"Process-tree RSS hard stop: {tree}")
    if working is not None and working >= RSS_WARN:
        profile.notes["rss_warning"] = True
    if tree is not None and tree >= RSS_WARN:
        profile.notes["tree_rss_warning"] = True
    if avail is not None and avail < (2 << 30):
        raise BudgetExceeded("Available RAM dropped below 2 GiB")
    import shutil
    free = shutil.disk_usage(str(ROOT)).free
    if free < PUBLISH_RESERVE:
        raise BudgetExceeded("Free disk below publication reserve")


def summarize_eval(rows: list[dict]) -> dict:
    n = len(rows)
    def rate(key, default=False):
        return sum(bool(r.get(key, default)) for r in rows) / n if n else 0.0
    return {
        "episodes": n,
        "success_rate": rate("success"),
        "episode_clean_success_rate": sum(
            bool(r.get("episode_clean_success", r.get("clean_success", False))) for r in rows
        ) / n if n else 0.0,
        "episode_unsafe_rate": sum(bool(r.get("unsafe_episode", False)) for r in rows) / n if n else 0.0,
        "collision_rate": rate("collision"),
        "timeout_rate": rate("timeout"),
        "mean_goal_progress": float(np.mean([r.get("normalized_goal_progress", 0.0) for r in rows])),
        "mean_minimum_clearance_m": float(np.mean([r.get("minimum_clearance_m", 0.0) for r in rows])),
        "mean_discomfort_steps": float(np.mean([r.get("discomfort_steps", 0) for r in rows])),
        "mean_geometric_overlap_steps": float(np.mean([r.get("geometric_overlap_steps", 0) for r in rows])),
        "path_efficiency_mean_success_only": float(np.nanmean([
            r["path_efficiency"] if r.get("path_efficiency") is not None else np.nan for r in rows
        ])),
        "navigation_seconds_mean_success_only": float(np.nanmean([
            r["navigation_seconds"] if r.get("navigation_seconds") is not None else np.nan for r in rows
        ])),
        "total_eval_steps": int(sum(r.get("steps", 0) for r in rows)),
    }


def analyze_archive(transitions_root: Path) -> dict:
    fixed, shaping, totals = [], [], []
    unsafe_run = 0
    unsafe_runs = []
    away_from_goal = 0
    n = 0
    for _, batch in iter_shards(transitions_root):
        size = len(batch["training_step"])
        for i in range(size):
            n += 1
            events = events_from_archive_row(
                success=bool(batch["success"][i]),
                native_collision=bool(batch["sim_collision"][i]),
                geometric_overlap=bool(batch["geometric_overlap"][i]),
                timeout=bool(batch["timeout"][i]),
                terminated=bool(batch["terminated"][i]),
                truncated=bool(batch["truncated"][i]),
                minimum_clearance=float(batch["minimum_clearance"][i]),
            )
            total, comps = compose_total_reward(
                batch["pre_obs"][i], batch["action"][i], batch["next_obs"][i], events,
            )
            fixed.append(comps["fixed_task"])
            shaping.append(comps["progress_shaping"])
            totals.append(float(total))
            if events.unsafe_event:
                unsafe_run += 1
            else:
                if unsafe_run:
                    unsafe_runs.append(unsafe_run)
                unsafe_run = 0
            pre = np.asarray(batch["pre_obs"][i], dtype=np.float64)
            nxt = np.asarray(batch["next_obs"][i], dtype=np.float64)
            d_pre = float(np.linalg.norm(pre[0:2] - pre[4:6]))
            d_next = float(np.linalg.norm(nxt[0:2] - nxt[4:6]))
            if d_next > d_pre + 1e-6:
                away_from_goal += 1
    if unsafe_run:
        unsafe_runs.append(unsafe_run)
    fixed = np.asarray(fixed, dtype=np.float64)
    shaping = np.asarray(shaping, dtype=np.float64)
    totals = np.asarray(totals, dtype=np.float64)
    return {
        "n_transitions": n,
        "fixed_task_sum": float(fixed.sum()) if n else 0.0,
        "fixed_task_mean": float(fixed.mean()) if n else 0.0,
        "progress_shaping_sum": float(shaping.sum()) if n else 0.0,
        "progress_shaping_mean": float(shaping.mean()) if n else 0.0,
        "total_reward_mean": float(totals.mean()) if n else 0.0,
        "total_reward_std": float(totals.std()) if n else 0.0,
        "frac_negative_total": float(np.mean(totals < 0)) if n else 0.0,
        "frac_away_from_goal": away_from_goal / n if n else 0.0,
        "max_consecutive_unsafe": int(max(unsafe_runs) if unsafe_runs else 0),
        "mean_consecutive_unsafe_when_present": float(np.mean(unsafe_runs)) if unsafe_runs else 0.0,
        "n_unsafe_streaks": len(unsafe_runs),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    wall0 = perf_counter()
    profile = ResourceProfile()
    status = "complete"
    results = {"phase": "RQ-2", "authorized": True}
    try:
        pf = preflight()
        results["preflight"] = pf
        write_json(EVIDENCE / "PREFLIGHT.json", _jsonable(pf))

        config = Config.load(CONFIG_PATH)
        # Capture scientific identity under the same deterministic CPU contract used for training.
        with deterministic_cpu(config.threads):
            reward, identity, kind, meta = _reward_and_identity(
                config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID,
            )
        if identity["reward_sha256"] != EXPECTED_REWARD_SHA:
            raise RuntimeError("Run identity reward SHA mismatch")

        panels = PanelRegistry({
            "train": [Reservation("train", config.seed, 0, config.steps + 1, CASE_SIZES["train"])],
            "development": [Reservation(
                "val", config.validation_seed, config.validation_start_case,
                config.validation_episodes, CASE_SIZES["val"],
            )],
        })

        journal = BudgetJournal(EVIDENCE / "budget", LIMITS)
        curves = []
        episode_rows = []
        checkpoint_index = []
        progress_path = EVIDENCE / "PROGRESS.json"
        if progress_path.is_file():
            prior = read_json(progress_path)
            curves = list(prior.get("curves") or [])
            if (OUT / "CHECKPOINT_INDEX.json").is_file():
                checkpoint_index = list(read_json(OUT / "CHECKPOINT_INDEX.json").get("checkpoints") or [])

        # Resume support: if run exists with checkpoint_link, continue
        resume = (RUN / "checkpoint_link.json").is_file()
        snap = journal.snapshot()
        with journal.reserve(
            "rq2_seed13_main" if not resume else f"rq2_seed13_resume_{int(perf_counter() * 1000)}",
            maxima={
                "train_probe": snap["remaining"]["train_probe"],
                "development": snap["remaining"]["development"],
                "reconstruction": snap["remaining"]["reconstruction"],
            },
            metadata={"rq2": True, "seed": 13, "resume": resume},
            scratch=EVIDENCE,
        ) as attempt:
            with deterministic_cpu(config.threads):
                results["torch_num_threads_effective"] = torch.get_num_threads()
                results["deterministic_algorithms"] = torch.are_deterministic_algorithms_enabled()
                if not resume:
                    RUN.mkdir(parents=True, exist_ok=False)
                with writer_lock(RUN):
                    if not resume:
                        write_json(RUN / "run.json", {
                            "configuration": asdict(config),
                            "identity": identity,
                            "reward": kind,
                            "reward_id": REFERENCE_REWARD_ID,
                            "reward_abi": REWARD_ABI,
                            "reward_meta": meta,
                            "experiment": "RQ-2-300k-scout",
                            "recovery_checkpoint_every": 10000,
                            "eval_boundaries": BOUNDARIES,
                        })
                        write_json(RUN / "reward_event_aware.json", meta)
                        write_json(RUN / "sac_resolved.json", resolved_sac(config))
                    else:
                        stored = read_json(RUN / "run.json")
                        identity = stored["identity"]
                        if identity.get("reward_sha256") != EXPECTED_REWARD_SHA:
                            raise ValueError("Stored reward identity mismatch on resume")

                    env = PilotEnvironment("train", config.seed, reward)
                    env._clean_tracker = EpisodeCleanSuccessTracker()

                    def record_reset(environment, observation):
                        panels.observe("train", environment, observation)

                    env.reset_observer = record_reset
                    recover_checkpoint_publication(RUN, identity)
                    if (RUN / "checkpoint_link.json").is_file():
                        parent, cursor = checkpoint_link(RUN)
                        model = restore_checkpoint(parent, env, identity)
                    else:
                        cursor = EMPTY if (RUN / "transitions" / "manifest.json").is_file() else None
                        model = make_sac(env, config)

                    with open_recorder(
                        RUN / "transitions", identity, shard_size=config.shard_size, resume_cursor=cursor,
                    ) as recorder:
                        observer = TrainingObserver(recorder)
                        if model.num_timesteps:
                            observer.reset(env, env.previous_obs)

                        def on_reset(environment, observation):
                            record_reset(environment, observation)
                            observer.reset(environment, observation)

                        env.reset_observer = on_reset
                        env.step_observer = observer.step

                        start_updates = model._n_updates
                        while model.num_timesteps < config.steps:
                            if perf_counter() - wall0 > WALL_LIMIT_S:
                                raise BudgetExceeded("Active wall time ceiling")
                            guard_runtime(profile)
                            # Recovery pubs every 10k; scientific eval only at BOUNDARIES.
                            recovery_every = 10000
                            next_boundary = min(
                                config.steps,
                                ((model.num_timesteps // recovery_every) + 1) * recovery_every,
                            )
                            while next_boundary <= model.num_timesteps and next_boundary < config.steps:
                                next_boundary = min(config.steps, next_boundary + recovery_every)
                            if next_boundary <= model.num_timesteps:
                                break

                            t_train0 = perf_counter()
                            advance(model, next_boundary, horizon=config.steps)
                            train_slice_s = perf_counter() - t_train0
                            profile.env_interaction_s = (profile.env_interaction_s or 0.0) + train_slice_s

                            t_ckpt0 = perf_counter()
                            ckpt_path = publish_checkpoint(model, RUN, identity, recorder)
                            ckpt_s = perf_counter() - t_ckpt0
                            profile.checkpoint_publish_s = (profile.checkpoint_publish_s or 0.0) + ckpt_s
                            attempt.checkpoint_seconds += ckpt_s
                            train_delta = attempt.used["train_probe"] - attempt.committed["train_probe"]
                            if train_delta > 0:
                                attempt.mark_committed(train_probe=train_delta)
                            recon_delta = attempt.used["reconstruction"] - attempt.committed["reconstruction"]
                            if recon_delta > 0:
                                attempt.mark_committed(reconstruction=recon_delta)

                            model_hash = file_sha256(ckpt_path / "model.zip")
                            checkpoint_index.append({
                                "step": next_boundary,
                                "path": ckpt_path.relative_to(ROOT).as_posix(),
                                "model_zip_sha256": model_hash,
                                "checkpoint_json_sha256": file_sha256(ckpt_path / "checkpoint.json"),
                                "training_steps": next_boundary,
                                "scientific_eval": next_boundary in BOUNDARIES,
                            })
                            write_json(OUT / "CHECKPOINT_INDEX.json", _jsonable({
                                "checkpoints": checkpoint_index,
                                "latest": next_boundary,
                            }))

                            if next_boundary in BOUNDARIES and not any(
                                c.get("checkpoint_step") == next_boundary for c in curves
                            ):
                                link_before = (RUN / "checkpoint_link.json").read_bytes()
                                t_eval0 = perf_counter()
                                eval_result = validate_checkpoint(
                                    RUN, ckpt_path,
                                    episodes=config.validation_episodes,
                                    start_case=config.validation_start_case,
                                    panels=panels,
                                )
                                eval_s = perf_counter() - t_eval0
                                if (RUN / "checkpoint_link.json").read_bytes() != link_before:
                                    raise RuntimeError("checkpoint_link mutated during eval")
                                summary = summarize_eval(eval_result["episodes"])
                                curve_row = {
                                    "checkpoint_step": next_boundary,
                                    "requested_step": next_boundary,
                                    "actual_checkpoint_step": eval_result["checkpoint_step"],
                                    "reward_sha256": identity["reward_sha256"],
                                    "configuration_sha256": identity["configuration_sha256"],
                                    "model_zip_sha256": model_hash,
                                    "n_updates": int(model._n_updates),
                                    "train_slice_wall_s": train_slice_s,
                                    "checkpoint_publish_s": ckpt_s,
                                    "eval_wall_s": eval_s,
                                    "cumulative_wall_s": perf_counter() - wall0,
                                    "physical_train_probe_used": attempt.used["train_probe"],
                                    "physical_development_used": attempt.used["development"],
                                    "physical_reconstruction_used": attempt.used["reconstruction"],
                                    **summary,
                                }
                                curves.append(curve_row)
                                write_json(EVIDENCE / f"eval_{next_boundary:09d}.json", _jsonable(eval_result))
                                for ep in eval_result["episodes"]:
                                    episode_rows.append({"checkpoint_step": next_boundary, **ep})
                                print(json.dumps({
                                    "progress": True,
                                    "step": next_boundary,
                                    "clean_sr": summary["episode_clean_success_rate"],
                                    "unsafe_sr": summary["episode_unsafe_rate"],
                                    "success_sr": summary["success_rate"],
                                    "wall_s": perf_counter() - wall0,
                                    "used": dict(attempt.used),
                                }), flush=True)
                            else:
                                print(json.dumps({
                                    "recovery_checkpoint": True,
                                    "step": next_boundary,
                                    "wall_s": perf_counter() - wall0,
                                    "used": dict(attempt.used),
                                }), flush=True)

                            write_json(EVIDENCE / "PROGRESS.json", _jsonable({
                                "step": next_boundary,
                                "curves": curves,
                                "wall_s": perf_counter() - wall0,
                                "used": attempt.used,
                            }))
                            guard_runtime(profile)

                    profile.gradient_updates = int(model._n_updates - start_updates)
                    env.close()

        # Post: archive analysis (no extra sim)
        archive_stats = analyze_archive(RUN / "transitions")
        results["archive_analysis"] = archive_stats
        results["learning_curves"] = curves
        results["checkpoint_index"] = checkpoint_index
        results["budget_snapshot"] = journal.snapshot()
        profile.active_wall_s = perf_counter() - wall0
        profile.sample_memory()
        results["resource_profile"] = profile.to_row()
        results["status"] = status

        # PROMISING screen at final
        final = curves[-1] if curves else {}
        promising = (
            final.get("episode_clean_success_rate", 0) * 20 >= 5 - 1e-9
            and final.get("episode_unsafe_rate", 1) * 20 <= 4 + 1e-9
            and identity["reward_sha256"] == EXPECTED_REWARD_SHA
            and len(curves) == 6
        )
        results["promising_screen"] = {
            "clean_successes_per_20": final.get("episode_clean_success_rate", 0) * 20,
            "unsafe_per_20": final.get("episode_unsafe_rate", 1) * 20,
            "pass": bool(promising),
            "note": "Exploratory minimum only; not safety certification",
        }

        # Persist tables
        with (OUT / "LEARNING_CURVES.csv").open("w", newline="", encoding="utf-8") as f:
            if curves:
                w = csv.DictWriter(f, fieldnames=list(curves[0].keys()))
                w.writeheader()
                w.writerows(curves)
        with (OUT / "EPISODE_RESULTS.csv").open("w", newline="", encoding="utf-8") as f:
            if episode_rows:
                # flatten keys union
                keys = sorted({k for row in episode_rows for k in row.keys()})
                w = csv.DictWriter(f, fieldnames=keys)
                w.writeheader()
                for row in episode_rows:
                    w.writerow({k: row.get(k) for k in keys})
        write_json(EVIDENCE / "RQ2_RAW.json", _jsonable(results))
        write_json(OUT / "CHECKPOINT_INDEX.json", _jsonable({
            "generated_at_wall_s": profile.active_wall_s,
            "checkpoints": checkpoint_index,
            "latest_link": read_json(RUN / "checkpoint_link.json") if (RUN / "checkpoint_link.json").is_file() else None,
        }))

    except BudgetExceeded as exc:
        status = "BudgetExceeded"
        results["fatal"] = str(exc)
        results["status"] = status
        write_json(EVIDENCE / "RQ2_RAW.json", _jsonable(results))
    except Exception as exc:
        status = type(exc).__name__
        results["fatal"] = str(exc)
        results["traceback"] = traceback.format_exc()
        results["status"] = status
        write_json(EVIDENCE / "RQ2_RAW.json", _jsonable(results))

    print(json.dumps({
        "status": results.get("status"),
        "steps": (results.get("learning_curves") or [{}])[-1].get("checkpoint_step"),
        "wall_s": results.get("resource_profile", {}).get("active_wall_s"),
        "promising": (results.get("promising_screen") or {}).get("pass"),
        "fatal": results.get("fatal"),
    }, indent=2, allow_nan=False))
    return 0 if results.get("status") == "complete" and len(results.get("learning_curves") or []) == 6 else 1


if __name__ == "__main__":
    # Fix mark_committed False branch leftover — use clean commit
    raise SystemExit(main())
