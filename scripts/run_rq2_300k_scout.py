"""Authorized standalone RQ-2 exploratory scout."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path
import sys
from time import perf_counter, process_time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.checkpoint import PilotEnvironment, advance, restore_checkpoint, verified_checkpoint
from cardx.event_reward import (
    REWARD_ABI,
    EpisodeCleanSuccessTracker,
    compose_event_aware_reward,
    event_aware_reward_identity,
    events_from_archive_row,
    make_event_aware_reward,
)
from cardx.learner import make_sac, resolved_sac
from cardx.recording import (
    TrainingObserver, checkpoint_link, publish_checkpoint, recover_checkpoint_publication,
)
from cardx.resources import BudgetExceeded, BudgetJournal
from cardx.run import deterministic_cpu, validate_checkpoint
from cardx.scout import (
    BOUNDARIES, LIMITS, RECOVERY_EVERY, ScoutGuard, admit_scout, check_budget,
    index_checkpoint, prune_recovery, reconcile_evaluations, restore_scene_receipts, save_scene_receipt,
)
from cardx.transitions import iter_shards, open_recorder, read_json, write_json, writer_lock


def summarize_eval(rows: list[dict]) -> dict:
    n = len(rows)
    def rate(key, default=False):
        return sum(bool(r.get(key, default)) for r in rows) / n if n else 0.0
    def successful_mean(key):
        values = [r[key] for r in rows if r.get(key) is not None]
        return float(np.mean(values)) if values else None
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
        "path_efficiency_mean_success_only": successful_mean("path_efficiency"),
        "navigation_seconds_mean_success_only": successful_mean("navigation_seconds"),
        "total_eval_steps": int(sum(r.get("steps", 0) for r in rows)),
    }


def analyze_archive(transitions_root: Path, *, reward_id: str) -> dict:
    fixed, shaping, clearance_vals, totals = [], [], [], []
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
            total, comps = compose_event_aware_reward(
                batch["pre_obs"][i], batch["action"][i], batch["next_obs"][i], events,
                reward_id=reward_id,
            )
            fixed.append(comps["fixed_task"])
            shaping.append(comps["progress_shaping"])
            clearance_vals.append(float(comps.get("clearance_shaping", 0.0)))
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
    clearance_arr = np.asarray(clearance_vals, dtype=np.float64)
    totals = np.asarray(totals, dtype=np.float64)
    return {
        "n_transitions": n,
        "reward_id": reward_id,
        "fixed_task_sum": float(fixed.sum()) if n else 0.0,
        "fixed_task_mean": float(fixed.mean()) if n else 0.0,
        "progress_shaping_sum": float(shaping.sum()) if n else 0.0,
        "progress_shaping_mean": float(shaping.mean()) if n else 0.0,
        "clearance_shaping_sum": float(clearance_arr.sum()) if n else 0.0,
        "clearance_shaping_mean": float(clearance_arr.mean()) if n else 0.0,
        "total_reward_mean": float(totals.mean()) if n else 0.0,
        "total_reward_std": float(totals.std()) if n else 0.0,
        "frac_negative_total": float(np.mean(totals < 0)) if n else 0.0,
        "frac_away_from_goal": away_from_goal / n if n else 0.0,
        "max_consecutive_unsafe": int(max(unsafe_runs) if unsafe_runs else 0),
        "mean_consecutive_unsafe_when_present": float(np.mean(unsafe_runs)) if unsafe_runs else 0.0,
        "n_unsafe_streaks": len(unsafe_runs),
    }


def execute(admission, *, started=None):
    if started is None:
        started = perf_counter(), process_time()
    root = admission.root
    config, identity, panels = admission.config, admission.identity, admission.panels
    # Scratch accounting is experiment-output-scoped; free-space uses an existing ancestor.
    # Never measure the repository root as scratch for a fresh run.
    guard = ScoutGuard(root, admission.limits)
    guard(initial=True)
    if not admission.resume:
        root.mkdir(parents=True, exist_ok=False)
    with writer_lock(root):
        journal = BudgetJournal(root / "budget", LIMITS, create=not admission.resume)
        if admission.resume:
            stored = read_json(root / "run.json")
            if (stored["identity"] != identity or stored["authorization_sha256"] != admission.authorization_sha256
                    or stored["configuration"] != asdict(config) or stored["scenario_contract"] != admission.scenario):
                raise ValueError("Incompatible run identity on resume")
        else:
            write_json(root / "run.json", {
                "configuration": asdict(config), "identity": identity,
                "reward": REWARD_ABI, "reward_id": admission.reward_id,
                "scenario_contract": admission.scenario, "attempt_id": admission.attempt_id,
                "authorization_sha256": admission.authorization_sha256,
                "recovery_every": RECOVERY_EVERY, "scientific_boundaries": list(BOUNDARIES),
            })
            write_json(root / "sac_resolved.json", resolved_sac(config))
            write_json(root / "reward_event_aware.json", event_aware_reward_identity(admission.reward_id))

        budget = journal.snapshot()
        check_budget(budget, admission.limits)
        startup_wall, startup_cpu = perf_counter() - started[0], process_time() - started[1]
        guard = ScoutGuard(root, admission.limits, spent_wall=budget["wall_seconds"] + startup_wall)
        segment = f"{admission.attempt_id}-{len(budget['settlements']) + 1:04}"
        with journal.reserve(segment, maxima=budget["remaining"],
                             metadata={"attempt": admission.attempt_id, "resume": admission.resume},
                             scratch=root, runtime_guard=guard, startup_wall=startup_wall,
                             startup_cpu=startup_cpu) as attempt:
            train_and_reconcile(admission, budget, guard, attempt)
            # A summary can be regenerated from immutable receipts after interruption.
            guard(publication=True)
            completed = reconcile_evaluations(
                root, identity, config.steps, _missing_receipt, development=panels.partitions["development"][0]
            )
            episodes = completed[-1]["episodes"]
            clean = sum(bool(row["episode_clean_success"]) for row in episodes)
            unsafe = sum(bool(row["unsafe_episode"]) for row in episodes)
            result = {
                "kind": "exploratory_development_scout",
                "promising_screen": {"clean_successes": clean, "unsafe_episodes": unsafe,
                                     "pass": clean >= 5 and unsafe <= 4,
                                     "scope": "exploratory development"},
                "curves": [{"checkpoint_step": r["checkpoint_step"], **summarize_eval(r["episodes"])}
                           for r in completed],
                "episodes": [{"checkpoint_step": r["checkpoint_step"], **row}
                             for r in completed for row in r["episodes"]],
                "training_archive_diagnostics": analyze_archive(
                    root / "transitions", reward_id=admission.reward_id
                ),
            }
        write_json(root / "result.json", {**result, "resources": journal.snapshot(),
                                         "runtime_measurements": guard.receipt()})


def _missing_receipt(*args):
    raise ValueError("A completed scout is missing a durable evaluation receipt")


def train_and_reconcile(admission, budget, guard, attempt):
    root = admission.root
    config, identity, panels = admission.config, admission.identity, admission.panels
    reward = make_event_aware_reward(admission.reward_id)
    training = panels.partitions["train"][0]
    development = panels.partitions["development"][0]

    def evaluate(policy, receipt_path, binding):
        guard(publication=True)
        def capture(event):
            if event["episode_step"] == 0:
                scene = {key: event[key] for key in ("scenario_case", "effective_seed",
                            "initial_state_sha256", "initial_observation_sha256")}
                save_scene_receipt(root, "development", scene)
        validate_checkpoint(root, policy, panels=panels, event_sink=capture, receipt_path=receipt_path,
                            evaluation_binding=binding)

    if admission.resume:
        restore_scene_receipts(root, panels)
        recover_checkpoint_publication(root, identity)
        directory, cursor = checkpoint_link(root)
        verified_checkpoint(directory, identity)
        guard(publication=True)
        step = index_checkpoint(root, identity)
        check_budget(budget, admission.limits, step=step)
        # Evaluation receipts from a previous process are the source of truth for aggregation.
        reconcile_evaluations(root, identity, step, evaluate, development=development)
        prune_recovery(root, identity)
        if step == config.steps:
            return
        if attempt.reserved["reconstruction"] == 0:
            raise BudgetExceeded("No authorized reconstruction interactions remain")
    else:
        directory, cursor, step = None, None, 0
        check_budget(budget, admission.limits, step=0)

    def observe(environment, observation):
        save_scene_receipt(root, "train", panels.observe("train", environment, observation))

    env = PilotEnvironment("train", config.seed, reward, reset_observer=observe, scenario_seed=training.seed)
    env.env.sim.case_counter["train"] = training.start_case
    env._clean_tracker = EpisodeCleanSuccessTracker()
    try:
        if directory is not None:
            model = restore_checkpoint(directory, env, identity)
        else:
            model = make_sac(env, config)
            model.set_random_seed(admission.scenario["learner_seed"])
        with open_recorder(root / "transitions", identity, shard_size=config.shard_size,
                           resume_cursor=cursor) as recorder:
            observer = TrainingObserver(recorder)
            if step:
                observer.reset(env, env.previous_obs)

            def reset(environment, observation):
                observe(environment, observation)
                observer.reset(environment, observation)

            env.reset_observer, env.step_observer = reset, observer.step
            while step < config.steps:
                guard()
                boundary = min(config.steps, (step // RECOVERY_EVERY + 1) * RECOVERY_EVERY)
                advance(model, boundary, horizon=config.steps)
                guard(publication=True)
                started = perf_counter()
                try:
                    publish_checkpoint(model, root, identity, recorder)
                    attempt.mark_committed(train_probe=boundary - step)
                    step = index_checkpoint(root, identity)
                finally:
                    attempt.checkpoint_seconds += perf_counter() - started
                reconcile_evaluations(root, identity, step, evaluate, development=development)
                prune_recovery(root, identity)
    finally:
        env.close()


def main(argv=None):
    started = perf_counter(), process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization", type=Path)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    admission = admit_scout(ROOT, args.authorization, Path(__file__), resume=args.resume)
    with deterministic_cpu(admission.config.threads):
        execute(admission, started=started)


if __name__ == "__main__":
    main()
