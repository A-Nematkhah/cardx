"""Authorized H1 matched-block arm runner (Control ordinary SAC or Treatment Shared SAC)."""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from pathlib import Path
import sys
from time import perf_counter, process_time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.checkpoint import (  # noqa: E402
    PilotEnvironment, advance, fingerprint, restore_checkpoint, verified_checkpoint,
)
from cardx.event_reward import (  # noqa: E402
    CANDIDATE_B_REWARD_ID,
    CANDIDATE_C_REWARD_ID,
    REWARD_ABI,
    EpisodeCleanSuccessTracker,
    event_aware_reward_identity,
    make_event_aware_reward,
)
from cardx.experience.bank import ExperienceBank  # noqa: E402
from cardx.experience.checkpoint_ext import restore_shared_checkpoint, verify_shared_checkpoint  # noqa: E402
from cardx.experience.relabel import (  # noqa: E402
    RelabelCache,
    event_aware_candidate_b_spec,
    event_aware_candidate_c_spec,
)
from cardx.experience.sb3_adapter import attach_shared_replay  # noqa: E402
from cardx.learner import make_sac, resolved_sac  # noqa: E402
from cardx.recording import (  # noqa: E402
    TrainingObserver, checkpoint_link, publish_checkpoint, recover_checkpoint_publication,
)
from cardx.accounting_integrity import CheckpointCostProfiler  # noqa: E402
from cardx.instrumentation import process_tree_rss_bytes  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal  # noqa: E402
from cardx.run import deterministic_cpu, validate_checkpoint  # noqa: E402
from cardx.scout import (  # noqa: E402
    BOUNDARIES, H1_DONOR_ARCHIVE, H1_DONOR_DIGEST, LIMITS, RECOVERY_EVERY, ScoutGuard, admit_h1, check_budget,
    index_checkpoint, prune_recovery, reconcile_evaluations, restore_scene_receipts, save_scene_receipt,
)
from cardx.transitions import open_recorder, read_json, write_json, writer_lock  # noqa: E402

DONOR_ARCH = ROOT / H1_DONOR_ARCHIVE
RQ2_RUN = ROOT / "runs/rq2/scout/attempt-fresh-postfrq/run.json"
EXPECTED_DONOR_DIGEST = H1_DONOR_DIGEST
ENV = "crowdnav-h10-obs116-act2"


def _interaction_limits(admission):
    return dict(admission.interaction_limits or LIMITS)


def _budget_kwargs(admission):
    return {
        "scientific_horizon": int(admission.scientific_committed_horizon),
        "dual_ceiling": bool(admission.dual_ceiling),
    }


def summarize_eval(rows: list[dict]) -> dict:
    n = len(rows)

    def rate(key, default=False):
        return sum(bool(r.get(key, default)) for r in rows) / n if n else 0.0

    def successful_mean(key):
        values = [r[key] for r in rows if r.get(key) is not None]
        return float(np.mean(values)) if values else None

    clean = sum(bool(r.get("episode_clean_success", r.get("clean_success", False))) for r in rows)
    unsafe = sum(bool(r.get("unsafe_episode", False)) for r in rows)
    return {
        "episodes": n,
        "clean_successes": clean,
        "unsafe_episodes": unsafe,
        "success_rate": rate("success"),
        "episode_clean_success_rate": clean / n if n else 0.0,
        "episode_unsafe_rate": unsafe / n if n else 0.0,
        "collision_rate": rate("collision"),
        "timeout_rate": rate("timeout"),
        "mean_goal_progress": float(np.mean([r.get("normalized_goal_progress", 0.0) for r in rows])),
        "mean_minimum_clearance_m": float(np.mean([r.get("minimum_clearance_m", 0.0) for r in rows])),
        "mean_discomfort_steps": float(np.mean([r.get("discomfort_steps", 0) for r in rows])),
        "mean_geometric_overlap_steps": float(np.mean([r.get("geometric_overlap_steps", 0) for r in rows])),
        "path_efficiency_mean_success_only": successful_mean("path_efficiency"),
        "navigation_seconds_mean_success_only": successful_mean("navigation_seconds"),
        "total_eval_steps": int(sum(r.get("steps", 0) for r in rows)),
        "meets_h1_target": clean >= 9 and unsafe <= 3,
    }


def load_donor_bank(reward_id: str = CANDIDATE_B_REWARD_ID):
    run = json.loads(RQ2_RUN.read_text(encoding="utf-8"))
    t0 = perf_counter()
    bank = ExperienceBank.from_transition_archive(
        DONOR_ARCH,
        bank_id="rq2-reward-a-donor-v0",
        replicate_id="rq2-fresh-outer",
        capacity=300_000,
        env_contract=ENV,
        partition="training",
        experiment_id="rq2-fresh-postfrq",
        scenario_reservation=dict(run.get("scenario_contract") or {}),
        ingestion_policy="complete",
        expected_source_identity=dict(run["identity"]),
    )
    build_s = perf_counter() - t0
    if bank.identity.content_digest != EXPECTED_DONOR_DIGEST:
        raise ValueError(f"Donor digest mismatch: {bank.identity.content_digest}")
    if reward_id == CANDIDATE_C_REWARD_ID:
        spec = event_aware_candidate_c_spec()
    elif reward_id == CANDIDATE_B_REWARD_ID:
        spec = event_aware_candidate_b_spec()
    else:
        raise ValueError(f"Unsupported H1 recipient reward for donor relabel: {reward_id}")
    return bank, spec, build_s


def target_analysis(curves: list[dict], min_clean: int, max_unsafe: int) -> dict:
    hits = []
    for row in curves:
        clean = int(row.get("clean_successes", round(row.get("episode_clean_success_rate", 0) * 20)))
        unsafe = int(row.get("unsafe_episodes", round(row.get("episode_unsafe_rate", 0) * 20)))
        if clean >= min_clean and unsafe <= max_unsafe:
            hits.append(int(row["checkpoint_step"]))
    first = hits[0] if hits else None
    next_ok = None
    confirmed = None
    if first is not None:
        idx = [int(r["checkpoint_step"]) for r in curves].index(first)
        if idx + 1 < len(curves):
            nxt = curves[idx + 1]
            clean = int(nxt.get("clean_successes", round(nxt.get("episode_clean_success_rate", 0) * 20)))
            unsafe = int(nxt.get("unsafe_episodes", round(nxt.get("episode_unsafe_rate", 0) * 20)))
            next_ok = clean >= min_clean and unsafe <= max_unsafe
            if next_ok:
                confirmed = int(nxt["checkpoint_step"])
    at_300k = False
    if curves:
        last = curves[-1]
        if int(last["checkpoint_step"]) == 300_000:
            clean = int(last.get("clean_successes", round(last.get("episode_clean_success_rate", 0) * 20)))
            unsafe = int(last.get("unsafe_episodes", round(last.get("episode_unsafe_rate", 0) * 20)))
            at_300k = clean >= min_clean and unsafe <= max_unsafe
    return {
        "min_clean": min_clean,
        "max_unsafe": max_unsafe,
        "first_observed_checkpoint": first,
        "next_checkpoint_also_meets": next_ok,
        "earliest_confirmed_consecutive_checkpoint": confirmed,
        "criteria_satisfied_at_300k": at_300k,
        "status": (
            "TARGET_NOT_REACHED_BY_300K" if first is None
            else ("FIRST_AT_300K_PERSISTENCE_UNKNOWN" if first == 300_000 and confirmed is None
                  else "REACHED")
        ),
    }


def execute(admission, *, started=None):
    if started is None:
        started = perf_counter(), process_time()
    root = admission.root
    config, identity, panels = admission.config, admission.identity, admission.panels
    guard = ScoutGuard(root, admission.limits)
    guard(initial=True)
    if not admission.resume:
        root.mkdir(parents=True, exist_ok=False)
    with writer_lock(root):
        limits = _interaction_limits(admission)
        journal = BudgetJournal(root / "budget", limits, create=not admission.resume)
        if admission.resume:
            stored = read_json(root / "run.json")
            if (stored["identity"] != identity or stored["authorization_sha256"] != admission.authorization_sha256
                    or stored["configuration"] != asdict(config) or stored["scenario_contract"] != admission.scenario
                    or float(stored.get("shared_ratio", 0.0)) != float(admission.shared_ratio)):
                raise ValueError("Incompatible run identity on resume")
        else:
            write_json(root / "run.json", {
                "configuration": asdict(config), "identity": identity,
                "reward": REWARD_ABI, "reward_id": admission.reward_id,
                "scenario_contract": admission.scenario, "attempt_id": admission.attempt_id,
                "authorization_sha256": admission.authorization_sha256,
                "recovery_every": RECOVERY_EVERY, "scientific_boundaries": list(BOUNDARIES),
                "shared_ratio": admission.shared_ratio, "arm": admission.arm,
                "family": "h1",
                "experimental_block_id": admission.experimental_block_id or "h1-matched-block-v1",
                "scientific_committed_horizon": admission.scientific_committed_horizon,
                "recovery_waste_allowance": admission.recovery_waste_allowance,
                "physical_interaction_limits": limits,
                "dual_ceiling": admission.dual_ceiling,
                "quality_target": {
                    "min_clean_successes_per_20": admission.quality_target[0],
                    "max_unsafe_episodes_per_20": admission.quality_target[1],
                },
            })
            write_json(root / "sac_resolved.json", resolved_sac(config))
            write_json(root / "reward_event_aware.json", event_aware_reward_identity(admission.reward_id))

        budget = journal.snapshot()
        check_budget(budget, admission.limits, **_budget_kwargs(admission))
        startup_wall, startup_cpu = perf_counter() - started[0], process_time() - started[1]
        guard = ScoutGuard(root, admission.limits, spent_wall=budget["wall_seconds"] + startup_wall)
        segment = f"{admission.attempt_id}-{len(budget['settlements']) + 1:04}"
        profiler = CheckpointCostProfiler(
            root, scientific_horizon=admission.scientific_committed_horizon,
        )
        profiler.bind_segment(prior_wall=budget["wall_seconds"], prior_cpu=sum(
            float(s.get("cpu_seconds") or 0) for s in budget["settlements"].values()
        ))
        with journal.reserve(segment, maxima=budget["remaining"],
                             metadata={"purpose": "recipient", "attempt": admission.attempt_id, "resume": admission.resume,
                                       "arm": admission.arm, "dual_ceiling": admission.dual_ceiling},
                             scratch=root, runtime_guard=guard, startup_wall=startup_wall,
                             startup_cpu=startup_cpu, durable_progress=True) as attempt:
            train_and_reconcile(admission, budget, guard, attempt, journal=journal, profiler=profiler)
            guard(publication=True)
            completed = reconcile_evaluations(
                root, identity, config.steps, _missing_receipt, development=panels.partitions["development"][0]
            )
            curves = []
            for r in completed:
                summary = summarize_eval(r["episodes"])
                curves.append({"checkpoint_step": r["checkpoint_step"], **summary})
            episodes = [{"checkpoint_step": r["checkpoint_step"], **row}
                        for r in completed for row in r["episodes"]]
            target = target_analysis(curves, *admission.quality_target)
            result = {
                "kind": "h1_matched_arm",
                "arm": admission.arm,
                "shared_ratio": admission.shared_ratio,
                "quality_target": target,
                "curves": curves,
                "episodes": episodes,
                "experimental_block_id": admission.experimental_block_id,
                "dual_ceiling": admission.dual_ceiling,
            }
        snap = journal.snapshot()
        bounded = any(s["status"] == "interrupted_upper_bound" for s in snap["settlements"].values())
        write_json(root / "physical_accounting.json", {
            "attempted": snap["attempted"],
            "charged_by_purpose": snap["charged_by_purpose"],
            "failed_subset": snap["failed_subset"],
            "uncommitted_upper": snap["uncommitted_upper"],
            "accounting_basis": "upper_bound" if bounded else "measured",
            "committed": snap["committed"],
            "scientific_horizon": admission.scientific_committed_horizon,
            "physical_ceiling": limits["train_probe"],
            "waste_allowance": admission.recovery_waste_allowance,
            "wasted_train": max(0, snap["attempted"]["train_probe"] - snap["committed"]["train_probe"]),
            "wall_seconds": snap["wall_seconds"],
        })
        # Completion is the supervisor's publication barrier.
        write_json(root / "result.json", {**result, "resources": snap,
                                         "runtime_measurements": guard.receipt()})


def physical_cost_fields(budget, attempt):
    """Model counters exclude rolled-back updates. Retain the physical charge."""
    prior = list(budget["settlements"].values())
    upper = any(s["status"] == "interrupted_upper_bound" for s in prior)
    charges = [s.get("updates_upper", s.get("updates_started", s.get("updates_completed"))) for s in prior]
    uncertain_update = any(s.get("updates_started") != s.get("updates_completed") for s in prior)
    fields = {
        "gradient_basis": "unknown" if None in charges else (
            "upper_bound" if upper or uncertain_update else "measured"),
        "physical_gradient_updates": (None if None in charges else
                                      sum(charges) + attempt.update_iterations_completed),
        "accounting_basis": "upper_bound" if upper else "measured",
    }
    if upper:
        fields.update(active_cpu_seconds=None, failed_segment_cost_note="wall includes downtime, CPU unknown")
    return fields


def _missing_receipt(*args):
    raise ValueError("A completed H1 arm is missing a durable evaluation receipt")


def train_and_reconcile(admission, budget, guard, attempt, *, journal=None, profiler=None):
    root = admission.root
    config, identity, panels = admission.config, admission.identity, admission.panels
    reward = make_event_aware_reward(admission.reward_id)
    training = panels.partitions["train"][0]
    development = panels.partitions["development"][0]
    bank = spec = None
    donor_receipt = None
    if admission.shared_ratio > 0.0:
        bank, spec, build_s = load_donor_bank(admission.reward_id)
        t0 = perf_counter()
        measure = RelabelCache(spec)
        vals = measure.label_batch(bank, np.arange(0, len(bank), max(1, len(bank) // 500), dtype=np.int64))
        # Stratified cost proxy; full on-demand labeling happens during shared sample.
        spot_s = perf_counter() - t0
        finite = bool(np.all(np.isfinite(vals)))
        donor_receipt = {
            "count": len(bank),
            "content_digest": bank.identity.content_digest,
            "build_seconds": build_s,
            "spot_relabel_n": int(vals.size),
            "spot_relabel_seconds": spot_s,
            "b_finite_spot": finite,
            "recipient_finite_spot": finite,
            "recipient_reward_id": admission.reward_id,
            "training_cache_policy": "on_demand_during_shared_sample",
        }
        write_json(root / "donor_bank_receipt.json", donor_receipt)
        if profiler is not None:
            profiler.mark_donor(build_s, spot_s)
        del measure, vals

    def evaluate(policy, receipt_path, binding):
        guard(publication=True)

        def capture(event):
            if event["episode_step"] == 0:
                scene = {key: event[key] for key in ("scenario_case", "effective_seed",
                            "initial_state_sha256", "initial_observation_sha256")}
                save_scene_receipt(root, "development", scene)

        t0 = perf_counter()
        validate_checkpoint(root, policy, panels=panels, event_sink=capture, receipt_path=receipt_path,
                            evaluation_binding=binding)
        if profiler is not None:
            profiler.eval_wall_this_boundary = perf_counter() - t0

    def cost_snap(phase, step, model=None):
        if profiler is None or journal is None or step not in BOUNDARIES:
            return
        meta = {}
        updates = None
        if model is not None:
            updates = int(getattr(model, "_n_updates", 0) or 0)
            if admission.shared_ratio > 0.0:
                meta = dict(getattr(model.replay_buffer, "last_batch_meta", {}) or {})
        profiler.snapshot(
            phase=phase,
            committed_step=step,
            journal_snapshot=journal.snapshot(),
            attempt_used=attempt.used,
            attempt_committed=attempt.committed,
            updates_completed=updates,
            shared_meta=meta,
            peak_tree_bytes=process_tree_rss_bytes(),
            extra=physical_cost_fields(budget, attempt),
        )

    if admission.resume:
        restore_scene_receipts(root, panels)
        recover_checkpoint_publication(root, identity)
        directory, cursor = checkpoint_link(root)
        if admission.shared_ratio > 0.0:
            verify_shared_checkpoint(directory, identity=identity)
        else:
            verified_checkpoint(directory, identity)
        guard(publication=True)
        step = index_checkpoint(root, identity)
        check_budget(budget, admission.limits, step=step, **_budget_kwargs(admission))
        cost_snap("before_eval_resume", step)
        reconcile_evaluations(root, identity, step, evaluate, development=development)
        cost_snap("after_eval_resume", step)
        prune_recovery(root, identity)
        if step == config.steps:
            return
        if attempt.reserved["reconstruction"] == 0:
            raise BudgetExceeded("No authorized reconstruction interactions remain")
    else:
        directory, cursor, step = None, None, 0
        check_budget(budget, admission.limits, step=0, **_budget_kwargs(admission))

    def observe(environment, observation):
        save_scene_receipt(root, "train", panels.observe("train", environment, observation))

    env = PilotEnvironment("train", config.seed, reward, reset_observer=observe, scenario_seed=training.seed)
    env.env.sim.case_counter["train"] = training.start_case
    env._clean_tracker = EpisodeCleanSuccessTracker()
    shared_diag_rows = []
    try:
        if directory is not None:
            if admission.shared_ratio > 0.0:
                model = restore_shared_checkpoint(
                    directory, env, identity, bank=bank, reward_spec=spec,
                )
            else:
                model = restore_checkpoint(directory, env, identity)
        else:
            model = make_sac(env, config)
            model.set_random_seed(admission.scenario["learner_seed"])
            init_fp = fingerprint(model.get_parameters())
            write_json(root / "init_fingerprint.json", {
                "parameters": init_fp,
                "network_seed": config.seed,
                "learner_seed": admission.scenario["learner_seed"],
                "arm": admission.arm,
            })
            # Order-agnostic matched init: first arm writes reference; second verifies.
            block_init = admission.evidence / "MATCHED_INIT_FINGERPRINT.json"
            if not block_init.is_file():
                write_json(block_init, {
                    "reference_arm": admission.arm,
                    "parameters": init_fp,
                    "control_parameters": init_fp,
                    "network_seed": config.seed,
                    "learner_seed": admission.scenario["learner_seed"],
                })
            else:
                expected = read_json(block_init).get("parameters") or read_json(block_init).get("control_parameters")
                if init_fp != expected:
                    raise ValueError("Arm initial parameters disagree with matched block reference init")
                write_json(root / "init_equality.json", {
                    "equal": True, "parameters": init_fp, "reference_arm": read_json(block_init).get("reference_arm"),
                })
            if admission.shared_ratio > 0.0:
                cache = RelabelCache(spec)
                attach_shared_replay(
                    model,
                    shared_ratio=admission.shared_ratio,
                    bank=bank,
                    relabel_cache=cache,
                    sampler_seed=admission.scenario["learner_seed"],
                    env_contract=ENV,
                    consumer_replicate_id="h1-matched",
                    allowed_replicate_ids=[bank.identity.replicate_id, "h1-matched"],
                    scientific=True,
                )
        with open_recorder(root / "transitions", identity, shard_size=config.shard_size,
                           resume_cursor=cursor) as recorder:
            observer = TrainingObserver(recorder)
            if step:
                observer.reset(env, env.previous_obs)

            def reset(environment, observation):
                observe(environment, observation)
                observer.reset(environment, observation)

            env.reset_observer, env.step_observer = reset, observer.step

            def after_update(m):
                if admission.shared_ratio <= 0.0:
                    return
                meta = dict(getattr(m.replay_buffer, "last_batch_meta", {}) or {})
                if int(m.num_timesteps) % RECOVERY_EVERY == 0 or int(m.num_timesteps) in BOUNDARIES:
                    shared_diag_rows.append({
                        "step": int(m.num_timesteps),
                        "updates": int(m._n_updates),
                        "n_own": meta.get("n_own"),
                        "n_shared": meta.get("n_shared"),
                        "actual_shared_ratio": meta.get("actual_shared_ratio"),
                        "gradient_batches_with_shared": int(
                            getattr(m.replay_buffer, "gradient_batches_with_shared", 0)
                        ),
                        "online_pos": int(m.replay_buffer.pos),
                    })

            while step < config.steps:
                guard()
                boundary = min(config.steps, (step // RECOVERY_EVERY + 1) * RECOVERY_EVERY)
                advance(model, boundary, horizon=config.steps, after_update=after_update)
                guard(publication=True)
                started = perf_counter()
                try:
                    publish_checkpoint(model, root, identity, recorder)
                    attempt.mark_committed(train_probe=boundary - step)
                    recon_delta = attempt.used["reconstruction"] - attempt.committed["reconstruction"]
                    if recon_delta > 0:
                        attempt.mark_committed(reconstruction=recon_delta)
                    step = index_checkpoint(root, identity)
                finally:
                    elapsed = perf_counter() - started
                    attempt.checkpoint_seconds += elapsed
                    if profiler is not None:
                        profiler.checkpoint_seconds_this_boundary = elapsed
                if step in BOUNDARIES:
                    cost_snap("before_eval", step, model)
                reconcile_evaluations(root, identity, step, evaluate, development=development)
                if step in BOUNDARIES:
                    cost_snap("after_eval", step, model)
                    # Development commit is recorded via attempt.used during eval accounting.
                    if attempt.used["development"] > attempt.committed["development"]:
                        attempt.mark_committed(
                            development=attempt.used["development"] - attempt.committed["development"]
                        )
                prune_recovery(root, identity)
            if shared_diag_rows:
                write_json(root / "shared_sampling_diagnostics.json", shared_diag_rows)
    finally:
        env.close()


def main(argv=None):
    started = perf_counter(), process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    # A worker owns the lock even if its supervisor dies. Serialize admission too.
    workers = ROOT / "runs" / "h1" / ".workers"
    workers.mkdir(parents=True, exist_ok=True)
    with writer_lock(workers):
        admission = admit_h1(ROOT, args.authorization, Path(__file__), resume=args.resume)
        write_json(workers / "last_admission.json", {
            "interpreter_pid": os.getpid(), "parent_pid": os.getppid(),
            "authorization_sha256": admission.authorization_sha256,
            "attempt": admission.attempt_id, "arm": admission.arm,
        })
        with deterministic_cpu(admission.config.threads):
            execute(admission, started=started)


if __name__ == "__main__":
    main()
