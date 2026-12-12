"""Final standalone runtime qualification (user-authorized engineering entry).

Does NOT use RQ-2 ScoutAdmission. Calls production learner/recorder/publish/restore/evaluate.
A1: continuous 0→128. A2: 0→112 publish → process exit → restore → 128. One policy-only eval episode.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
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

from cardx.checkpoint import (  # noqa: E402
    PilotEnvironment,
    advance,
    fingerprint,
    load_frozen_model,
    replay_fingerprint,
    restore_checkpoint,
    rng_state,
    simulator_fingerprint,
    verified_checkpoint,
)
from cardx.config import Config  # noqa: E402
from cardx.event_reward import REWARD_ABI, REFERENCE_REWARD_ID, EpisodeCleanSuccessTracker  # noqa: E402
from cardx.instrumentation import ResourceProfile, process_tree_rss_bytes  # noqa: E402
from cardx.learner import make_sac, resolved_sac  # noqa: E402
from cardx.recording import TrainingObserver, checkpoint_link, publish_checkpoint, recover_checkpoint_publication  # noqa: E402
from cardx.resources import (  # noqa: E402
    AuthorizationLedger, BudgetExceeded, BudgetJournal, account_step, current_attempt, memory_bytes,
)
from cardx.run import _reward_and_identity, deterministic_cpu, validate_checkpoint  # noqa: E402
from cardx.scenarios import CASE_SIZES, study_panels  # noqa: E402
from cardx.transitions import EMPTY, iter_shards, open_recorder, read_json, write_json, writer_lock  # noqa: E402

OUT = ROOT / "handover" / "cursor_final_runtime_qualification"
EVIDENCE = OUT / "evidence"
DURABLE_BUDGET = OUT / "durable_budget"
AUTH_LEDGER = OUT / "authorization_ledger" / "seals.jsonl"
AUTH_KEY = "final-standalone-runtime-qualification"
CONFIG_PATH = ROOT / "configs" / "final-standalone-qualification.json"
REGISTRY_PATH = ROOT / "configs" / "final-standalone-qualification-registry.json"
LIMITS = {"train_probe": 256, "development": 200, "reconstruction": 200}
WALL_LIMIT_S = 15 * 60
SPLIT = 112
HORIZON = 128
SCENARIO = {
    "outer_replicate_id": "frq-train",
    "member_id": "frq-train",
    "development_panel_id": "frq-dev",
    "network_seed": 150001,
    "learner_seed": 150002,
}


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


def require_authorization(*, seal_fresh=False):
    """Fail-closed cumulative admission for the engineering qualification.

    The durable budget journal and authorization seal live outside wipeable
    evidence trees. A spent authorization cannot open another campaign.
    """
    state = read_json(ROOT / "research/master_plan/PROJECT_STATE.json")
    block = state.get("final_standalone_runtime_qualification") or {}
    if block.get("status") not in {"AUTHORIZED_IN_PROGRESS", "AUTHORIZED"}:
        raise PermissionError("Final standalone runtime qualification is not authorized")
    if block.get("authorized_by") != "user Authorize Final Standalone Runtime Qualification":
        raise PermissionError("Authorization identity mismatch")
    ledger = AuthorizationLedger(AUTH_LEDGER)
    auth_digest = hashlib.sha256(
        json.dumps({
            "authorized_by": block["authorized_by"],
            "ceilings": LIMITS,
            "key": AUTH_KEY,
        }, sort_keys=True).encode()
    ).hexdigest()
    if seal_fresh:
        ledger.seal_open(
            authorization_sha256=auth_digest,
            attempt_key=AUTH_KEY,
            interactions=LIMITS,
            metadata={"entry": "run_final_standalone_qualification.py"},
        )
    elif ledger.find(authorization_sha256=auth_digest) or ledger.find(attempt_key=AUTH_KEY):
        # Already sealed: only allow continuation if durable remaining budget can finish.
        if not DURABLE_BUDGET.is_dir():
            raise PermissionError("Authorization already sealed and durable budget is missing")
        remaining = BudgetJournal(DURABLE_BUDGET, LIMITS, create=False).snapshot()["remaining"]
        if remaining["train_probe"] < HORIZON:
            raise BudgetExceeded("Authorization exhausted; fresh engineering retry denied")
    return auth_digest


def scientific_snapshot(model, env) -> dict:
    opt = {
        "actor_optimizer": model.actor.optimizer.state_dict(),
        "critic_optimizer": model.critic.optimizer.state_dict(),
        "ent_coef_optimizer": (
            None if model.ent_coef_optimizer is None else model.ent_coef_optimizer.state_dict()
        ),
    }
    critic_params = {k: v for k, v in model.get_parameters().items() if "critic" in k.lower()}
    actor_params = {k: v for k, v in model.get_parameters().items() if "actor" in k.lower() or "policy" in k.lower()}
    return {
        "num_timesteps": int(model.num_timesteps),
        "n_updates": int(model._n_updates),
        "parameters": fingerprint(model.get_parameters()),
        "actor_parameters": fingerprint(actor_params),
        "critic_parameters": fingerprint(critic_params),
        "log_ent_coef": fingerprint(model.log_ent_coef),
        "optimizers": fingerprint(opt),
        "replay": replay_fingerprint(model.replay_buffer),
        "replay_pos": int(model.replay_buffer.pos),
        "replay_full": bool(model.replay_buffer.full),
        "rng": fingerprint(rng_state()),
        "last_obs": fingerprint(model._last_obs),
        "simulator": simulator_fingerprint(env),
        "scenario_rng": fingerprint(env._scenario_rng) if env._scenario_rng is not None else None,
        "space_rng": fingerprint(model.action_space.np_random.bit_generator.state),
        "prefix_len": len(env.prefix),
        "start_case": env.start_case,
        "scenario_seed": env.scenario_seed,
        "effective_env_seed": int(env.env.sim.thisSeed),
    }


FACTUAL_FIELDS = (
    "training_step", "sac_reward", "terminated", "truncated", "success", "sim_collision",
    "geometric_overlap", "timeout", "minimum_clearance", "action", "pre_obs", "next_obs",
)


def archive_digest(root: Path) -> dict:
    chunks = {name: [] for name in FACTUAL_FIELDS}
    n = 0
    for _, batch in iter_shards(root / "transitions"):
        size = len(batch["training_step"])
        n += size
        for name in FACTUAL_FIELDS:
            if name not in batch:
                raise KeyError(f"Missing factual field {name}")
            chunks[name].append(np.asarray(batch[name]))
    if n == 0:
        return {"n": 0, "sha256": None}
    digests = {}
    payload = b""
    for name in FACTUAL_FIELDS:
        arr = np.concatenate(chunks[name])
        digests[f"{name}_sha256"] = sha256(arr.tobytes()).hexdigest()
        payload += arr.tobytes()
    rewards = np.concatenate(chunks["sac_reward"]).astype(np.float32)
    return {
        "n": n,
        "field_sha256": digests,
        "transitions_sha256": sha256(payload).hexdigest(),
        "sac_reward_sum": float(rewards.sum()),
        "sac_reward_mean": float(rewards.mean()),
    }


def _panels_and_identity(config):
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    panels = study_panels(registry, SCENARIO, config)
    reward, identity, kind, meta = _reward_and_identity(
        config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID, scenario_contract=SCENARIO,
    )
    return panels, reward, identity, kind, meta, registry


def _run_segment(run_dir: Path, *, until: int, resume: bool, snapshot_path: Path | None, receipt_path: Path):
    clock = perf_counter(), process_time()
    config = Config.load(CONFIG_PATH)
    profile = ResourceProfile()
    profile.sample_memory()
    # Identity must be produced under the same effective CPU runtime as validate/resume.
    with deterministic_cpu(config.threads):
        panels, reward, identity, kind, meta, _ = _panels_and_identity(config)
        training = panels.partitions["train"][0]
        if not resume:
            run_dir.mkdir(parents=True, exist_ok=False)
        with writer_lock(run_dir):
            if not resume:
                write_json(run_dir / "run.json", {
                    "configuration": asdict(config),
                    "identity": identity,
                    "reward": kind,
                    "reward_id": REFERENCE_REWARD_ID,
                    "reward_abi": REWARD_ABI,
                    "reward_meta": meta,
                    "scenario_contract": SCENARIO,
                    "qualification": "final_standalone_runtime",
                })
                write_json(run_dir / "reward_event_aware.json", meta)
                write_json(run_dir / "sac_resolved.json", resolved_sac(config))
            else:
                expected = read_json(run_dir / "run.json")["identity"]
                if identity != expected:
                    raise ValueError("Incompatible run identity on resume")
            env = PilotEnvironment(
                "train", config.seed, reward,
                scenario_seed=training.seed,
            )
            env.env.sim.case_counter["train"] = training.start_case
            env._clean_tracker = EpisodeCleanSuccessTracker()
            recovery = recover_checkpoint_publication(run_dir, identity)
            if (run_dir / "checkpoint_link.json").is_file():
                parent, cursor = checkpoint_link(run_dir)
                with profile.timed("env_interaction_s"):
                    model = restore_checkpoint(parent, env, identity)
                recon_note = "restored_from_checkpoint"
            else:
                cursor = EMPTY if (run_dir / "transitions" / "manifest.json").is_file() else None
                model = make_sac(env, config)
                model.set_random_seed(SCENARIO["learner_seed"])
                recon_note = "fresh"
            start, updates0 = model.num_timesteps, model._n_updates
            if recovery is not None and until == start:
                raise RuntimeError("Nothing to advance after recovery-only")
            if until <= start and resume:
                raise ValueError("Resume target must exceed checkpoint")
            with open_recorder(
                run_dir / "transitions", identity, shard_size=config.shard_size, resume_cursor=cursor,
            ) as recorder:
                observer = TrainingObserver(recorder)

                def observe(environment, observation):
                    panels.observe("train", environment, observation)

                if start:
                    observer.reset(env, env.previous_obs)

                def on_reset(environment, observation):
                    observe(environment, observation)
                    observer.reset(environment, observation)

                env.reset_observer = on_reset
                env.step_observer = observer.step
                with profile.timed("env_interaction_s"):
                    while model.num_timesteps < until:
                        boundary = min(
                            until,
                            (model.num_timesteps // config.checkpoint_every + 1) * config.checkpoint_every,
                        )
                        advance(model, boundary, horizon=config.steps)
                        with profile.timed("checkpoint_publish_s"):
                            publish_checkpoint(model, run_dir, identity, recorder)
            snap = scientific_snapshot(model, env) if snapshot_path is not None else None
            if snapshot_path is not None:
                write_json(snapshot_path, snap)
            n_updates = int(model._n_updates - updates0)
            end = int(model.num_timesteps)
            env.close()
    attempt = current_attempt()
    used = dict(attempt.used) if attempt is not None else None
    committed_train = end - start
    if attempt is not None:
        already = attempt.committed["train_probe"]
        delta = committed_train - already
        if delta > 0:
            to_commit = min(delta, attempt.used["train_probe"] - already)
            if to_commit > 0:
                attempt.mark_committed(train_probe=to_commit)
        recon_used = attempt.used["reconstruction"]
        recon_commit = recon_used - attempt.committed["reconstruction"]
        if recon_commit > 0:
            attempt.mark_committed(reconstruction=recon_commit)
    profile.sample_memory()
    profile.gradient_updates = n_updates
    profile.active_wall_s = perf_counter() - clock[0]
    _, working, peak = memory_bytes()
    receipt = {
        "phase": "frq_segment",
        "resume": resume,
        "recon_note": recon_note,
        "start_step": start,
        "end_step": end,
        "environment_steps_logical": committed_train,
        "optimizer_updates_logical": n_updates,
        "wall_seconds": perf_counter() - clock[0],
        "process_cpu_seconds": process_time() - clock[1],
        "attempt_used": used,
        "peak_working_set_bytes": peak,
        "working_set_bytes": working,
        "peak_tree_rss_bytes": process_tree_rss_bytes(),
        "resource_profile": profile.to_row(),
        "identity_reward_sha256": identity["reward_sha256"],
        "scenario": SCENARIO,
        "pid": os.getpid(),
    }
    write_json(receipt_path, _jsonable(receipt))
    print(json.dumps({"ok": True, "end": end, "updates": n_updates, "used": used}, allow_nan=False))
    return receipt, snap


def child_main(args):
    # Cumulative ceilings live in the durable journal; evidence trees are not authority.
    journal = BudgetJournal(DURABLE_BUDGET, LIMITS, create=True)
    maxima = {
        "train_probe": int(args.train_maxima),
        "development": int(args.dev_maxima),
        "reconstruction": int(args.recon_maxima),
    }
    run_dir = Path(args.run_dir)
    snap = Path(args.snapshot) if args.snapshot else None
    receipt = Path(args.receipt)
    with journal.reserve(args.attempt_id, maxima=maxima, metadata={"frq": args.role}, scratch=EVIDENCE):
        if args.role == "policy_eval":
            _run_policy_eval(run_dir, receipt)
        else:
            _run_segment(
                run_dir, until=int(args.until), resume=bool(args.resume),
                snapshot_path=snap, receipt_path=receipt,
            )


def _run_policy_eval(run_dir: Path, receipt_path: Path):
    clock = perf_counter(), process_time()
    config = Config.load(CONFIG_PATH)
    with deterministic_cpu(config.threads):
        panels, _, identity, _, _, _ = _panels_and_identity(config)
        link_path = run_dir / "checkpoint_link.json"
        link_before = link_path.read_bytes()
        live_rng_before = fingerprint(rng_state())
        parent, cursor = checkpoint_link(run_dir)
        manifest = verified_checkpoint(parent, identity, model_only=True)
        binding = {
            "policy_sha256": manifest["files"]["model.zip"],
            "checkpoint_step": manifest["training_steps"],
            "scenario_manifest_sha256": identity["scenario_manifest_sha256"],
        }
        eval_receipt = EVIDENCE / "policy_eval_receipt.json"
        if eval_receipt.exists():
            eval_receipt.unlink()
        result = validate_checkpoint(
            run_dir, parent, episodes=1, start_case=0, panels=panels,
            receipt_path=eval_receipt, evaluation_binding=binding,
        )
        link_after = link_path.read_bytes()
        live_rng_after = fingerprint(rng_state())
        episode = result["episodes"][0]
    attempt = current_attempt()
    used = dict(attempt.used) if attempt is not None else None
    if attempt is not None:
        dev_delta = attempt.used["development"] - attempt.committed["development"]
        if dev_delta > 0:
            attempt.mark_committed(development=dev_delta)
    _, working, peak = memory_bytes()
    receipt = {
        "phase": "policy_eval",
        "evaluation_mode": result.get("evaluation_mode"),
        "checkpoint_dir": str(parent),
        "checkpoint_step": result["checkpoint_step"],
        "checkpoint_identity": binding,
        "checkpoint_link_unchanged": link_before == link_after,
        "live_rng_unchanged": live_rng_before == live_rng_after,
        "live_rng_before": live_rng_before,
        "live_rng_after": live_rng_after,
        "terminal_observation_present": "normalized_goal_progress" in episode,
        "episode": episode,
        "episode_clean_success": bool(episode.get("episode_clean_success")),
        "unsafe_episode": bool(episode.get("unsafe_episode")),
        "environment_steps": result["environment_steps"],
        "wall_seconds": perf_counter() - clock[0],
        "process_cpu_seconds": process_time() - clock[1],
        "attempt_used": used,
        "peak_working_set_bytes": peak,
        "working_set_bytes": working,
        "peak_tree_rss_bytes": process_tree_rss_bytes(),
        "pid": os.getpid(),
    }
    write_json(receipt_path, _jsonable(receipt))
    print(json.dumps({"ok": True, "steps": result["environment_steps"], "used": used}, allow_nan=False))


def compare_snapshots(a1: dict, a2: dict) -> dict:
    keys = [
        "num_timesteps", "n_updates", "parameters", "actor_parameters", "critic_parameters",
        "log_ent_coef", "optimizers", "replay", "replay_pos", "replay_full", "rng", "last_obs",
        "simulator", "scenario_rng", "space_rng", "scenario_seed",
    ]
    diffs = {k: {"a1": a1.get(k), "a2": a2.get(k), "equal": a1.get(k) == a2.get(k)} for k in keys}
    return {"all_equal": all(v["equal"] for v in diffs.values()), "fields": diffs}


def verify_seed_effects() -> dict:
    """Confirm independent network / learner / environment seeds change the intended state."""
    config = Config.load(CONFIG_PATH)
    with deterministic_cpu(config.threads):
        reward, _, _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID, scenario_contract=SCENARIO,
        )
        env_a = PilotEnvironment("train", SCENARIO["network_seed"], reward, scenario_seed=150100)
        obs_a, _ = env_a.reset()
        fp_obs_a = fingerprint(obs_a)
        env_a.close()
        env_b = PilotEnvironment("train", SCENARIO["network_seed"], reward, scenario_seed=150101)
        obs_b, _ = env_b.reset()
        fp_obs_b = fingerprint(obs_b)
        env_b.close()

        env = PilotEnvironment("train", SCENARIO["network_seed"], reward, scenario_seed=150100)
        m1 = make_sac(env, config)
        m1.set_random_seed(SCENARIO["learner_seed"])
        rng_l1 = fingerprint(rng_state())
        params_net = fingerprint(m1.get_parameters())
        env.close()

        env = PilotEnvironment("train", SCENARIO["network_seed"], reward, scenario_seed=150100)
        m2 = make_sac(env, config)
        m2.set_random_seed(SCENARIO["learner_seed"] + 1)
        rng_l2 = fingerprint(rng_state())
        env.close()

        alt = Config(**{**asdict(config), "seed": SCENARIO["network_seed"] + 1})
        env = PilotEnvironment("train", alt.seed, reward, scenario_seed=150100)
        m3 = make_sac(env, alt)
        m3.set_random_seed(SCENARIO["learner_seed"])
        params_alt_net = fingerprint(m3.get_parameters())
        env.close()

    return {
        "environment_seed_changes_initial_observation": fp_obs_a != fp_obs_b,
        "learner_seed_changes_rng_state": rng_l1 != rng_l2,
        "network_seed_changes_parameters": params_net != params_alt_net,
        "obs_a": fp_obs_a,
        "obs_b": fp_obs_b,
        "rng_l1": rng_l1,
        "rng_l2": rng_l2,
        "params_network": params_net,
        "params_alt_network": params_alt_net,
        "pass": all((
            fp_obs_a != fp_obs_b,
            rng_l1 != rng_l2,
            params_net != params_alt_net,
        )),
    }


def run_parent():
    OUT.mkdir(parents=True, exist_ok=True)
    # Never wipe durable_budget / authorization_ledger. A sealed or spent auth cannot restart.
    if AUTH_LEDGER.exists() or DURABLE_BUDGET.exists():
        raise PermissionError(
            "Prior FRQ authorization seal or durable budget exists; wipe/retry under same auth denied"
        )
    require_authorization(seal_fresh=True)
    if EVIDENCE.exists():
        shutil.rmtree(EVIDENCE)
    EVIDENCE.mkdir(parents=True)
    wall0 = perf_counter()
    results = {
        "authorized_limits": LIMITS,
        "wall_limit_s": WALL_LIMIT_S,
        "reward_abi": REWARD_ABI,
        "reward_id": REFERENCE_REWARD_ID,
        "config": str(CONFIG_PATH),
        "scenario": SCENARIO,
        "split_step": SPLIT,
        "horizon": HORIZON,
        "durable_budget": str(DURABLE_BUDGET),
        "authorization_ledger": str(AUTH_LEDGER),
    }
    journal = BudgetJournal(DURABLE_BUDGET, LIMITS)
    a1_dir = EVIDENCE / "a1_continuous"
    a2_dir = EVIDENCE / "a2_interrupted"
    status = "complete"
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}

    def run_child(cmd):
        if perf_counter() - wall0 >= WALL_LIMIT_S:
            raise BudgetExceeded("Active wall ceiling reached")
        return subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)

    try:
        results["seed_effects"] = verify_seed_effects()
        if not results["seed_effects"]["pass"]:
            raise RuntimeError("Independent seed effects failed")

        a1_receipt = EVIDENCE / "receipt_a1.json"
        a1_snap = EVIDENCE / "snapshot_a1.json"
        p = run_child([
            sys.executable, "-B", str(Path(__file__)),
            "--child", "--role", "a1", "--attempt-id", "frq_a1",
            "--run-dir", str(a1_dir), "--until", str(HORIZON),
            "--train-maxima", "128", "--recon-maxima", "8", "--dev-maxima", "0",
            "--snapshot", str(a1_snap), "--receipt", str(a1_receipt),
        ])
        results["a1_subprocess"] = {
            "returncode": p.returncode, "stdout": p.stdout[-2000:], "stderr": p.stderr[-4000:],
        }
        if p.returncode != 0:
            raise RuntimeError(f"A1 failed: {p.stderr[-2000:] or p.stdout[-2000:]}")

        a2_r1 = EVIDENCE / "receipt_a2_phase1.json"
        p = run_child([
            sys.executable, "-B", str(Path(__file__)),
            "--child", "--role", "a2_phase1", "--attempt-id", "frq_a2_p1",
            "--run-dir", str(a2_dir), "--until", str(SPLIT),
            "--train-maxima", "112", "--recon-maxima", "8", "--dev-maxima", "0",
            "--receipt", str(a2_r1),
        ])
        results["a2_phase1_subprocess"] = {
            "returncode": p.returncode, "stdout": p.stdout[-2000:], "stderr": p.stderr[-4000:],
        }
        if p.returncode != 0:
            raise RuntimeError(f"A2 phase1 failed: {p.stderr[-2000:] or p.stdout[-2000:]}")

        a2_r2 = EVIDENCE / "receipt_a2_phase2.json"
        a2_snap = EVIDENCE / "snapshot_a2.json"
        p = run_child([
            sys.executable, "-B", str(Path(__file__)),
            "--child", "--role", "a2_phase2", "--attempt-id", "frq_a2_p2", "--resume",
            "--run-dir", str(a2_dir), "--until", str(HORIZON),
            "--train-maxima", "16", "--recon-maxima", "184", "--dev-maxima", "0",
            "--snapshot", str(a2_snap), "--receipt", str(a2_r2),
        ])
        results["a2_phase2_subprocess"] = {
            "returncode": p.returncode, "stdout": p.stdout[-2000:], "stderr": p.stderr[-4000:],
        }
        if p.returncode != 0:
            raise RuntimeError(f"A2 phase2 failed: {p.stderr[-2000:] or p.stdout[-2000:]}")

        snap1 = read_json(a1_snap)
        snap2 = read_json(a2_snap)
        comparison = compare_snapshots(snap1, snap2)
        results["state_comparison"] = comparison
        results["snapshot_a1"] = snap1
        results["snapshot_a2"] = snap2

        arch1 = archive_digest(a1_dir)
        arch2 = archive_digest(a2_dir)
        results["transition_comparison"] = {
            "a1": arch1,
            "a2": arch2,
            "equal": arch1.get("transitions_sha256") == arch2.get("transitions_sha256")
            and arch1.get("n") == arch2.get("n") == HORIZON,
            "field_equal": arch1.get("field_sha256") == arch2.get("field_sha256"),
        }

        run1 = read_json(a1_dir / "run.json")
        run2 = read_json(a2_dir / "run.json")
        results["reward_identity"] = {
            "a1": {"reward": run1["reward"], "reward_id": run1["reward_id"], "sha": run1["identity"]["reward_sha256"]},
            "a2": {"reward": run2["reward"], "reward_id": run2["reward_id"], "sha": run2["identity"]["reward_sha256"]},
            "equal": run1["identity"]["reward_sha256"] == run2["identity"]["reward_sha256"],
        }
        results["scenario_identity"] = {
            "a1": run1.get("scenario_contract"),
            "a2": run2.get("scenario_contract"),
            "equal": run1.get("scenario_contract") == run2.get("scenario_contract") == SCENARIO,
            "manifest_equal": (
                run1["identity"]["scenario_manifest_sha256"] == run2["identity"]["scenario_manifest_sha256"]
            ),
        }

        # Policy-only evaluation on A1 final checkpoint in a fresh process.
        eval_receipt = EVIDENCE / "receipt_policy_eval.json"
        p = run_child([
            sys.executable, "-B", str(Path(__file__)),
            "--child", "--role", "policy_eval", "--attempt-id", "frq_eval",
            "--run-dir", str(a1_dir), "--until", "0",
            "--train-maxima", "0", "--recon-maxima", "0", "--dev-maxima", "200",
            "--receipt", str(eval_receipt),
        ])
        results["policy_eval_subprocess"] = {
            "returncode": p.returncode, "stdout": p.stdout[-2000:], "stderr": p.stderr[-4000:],
        }
        if p.returncode != 0:
            raise RuntimeError(f"Policy eval failed: {p.stderr[-2000:] or p.stdout[-2000:]}")

        receipts = {
            "a1": read_json(a1_receipt),
            "a2_phase1": read_json(a2_r1),
            "a2_phase2": read_json(a2_r2),
            "policy_eval": read_json(eval_receipt),
        }
        results["subprocess_receipts"] = receipts

        physical_train = sum(int((r.get("attempt_used") or {}).get("train_probe") or 0) for r in receipts.values())
        physical_recon = sum(int((r.get("attempt_used") or {}).get("reconstruction") or 0) for r in receipts.values())
        physical_dev = sum(int((r.get("attempt_used") or {}).get("development") or 0) for r in receipts.values())
        results["resource_accounting"] = {
            "physical_train_probe": physical_train,
            "physical_reconstruction": physical_recon,
            "physical_development": physical_dev,
            "within_ceilings": (
                physical_train <= 256 and physical_recon <= 200 and physical_dev <= 200
            ),
            "a2_phase2_reconstruction": (receipts["a2_phase2"].get("attempt_used") or {}).get("reconstruction"),
            "eval_development": (receipts["policy_eval"].get("attempt_used") or {}).get("development"),
        }

        snap = journal.snapshot()
        results["budget_snapshot"] = {
            "attempted": snap["attempted"],
            "committed": snap["committed"],
            "remaining": snap["remaining"],
        }

        eval_ok = (
            receipts["policy_eval"].get("checkpoint_link_unchanged") is True
            and receipts["policy_eval"].get("live_rng_unchanged") is True
            and receipts["policy_eval"].get("evaluation_mode") == "policy_only_explicit_checkpoint"
            and "episode_clean_success" in (receipts["policy_eval"].get("episode") or {})
            and "unsafe_episode" in (receipts["policy_eval"].get("episode") or {})
        )
        results["policy_eval_pass"] = bool(eval_ok)
        results["exact_continuation_pass"] = bool(
            comparison["all_equal"]
            and results["transition_comparison"]["equal"]
            and results["transition_comparison"]["field_equal"]
            and results["reward_identity"]["equal"]
            and results["scenario_identity"]["equal"]
            and results["scenario_identity"]["manifest_equal"]
        )
        if not results["exact_continuation_pass"]:
            status = "EXACT_CONTINUATION_FAILED"
            results["fatal"] = "Scientific state mismatch between A1 and A2"
        elif not results["policy_eval_pass"]:
            status = "POLICY_EVAL_FAILED"
            results["fatal"] = "Policy-only evaluation checks failed"
        elif not results["resource_accounting"]["within_ceilings"]:
            status = "RESOURCE_CEILING_FAILED"
            results["fatal"] = "Physical resource ceilings exceeded"
    except BudgetExceeded as exc:
        status = "BudgetExceeded"
        results["fatal"] = str(exc)
    except Exception as exc:
        status = type(exc).__name__
        results["fatal"] = str(exc)
        results["traceback"] = traceback.format_exc()
    results["status"] = status
    results["active_wall_s"] = perf_counter() - wall0
    write_json(EVIDENCE / "FRQ_RAW.json", _jsonable(results))
    print(json.dumps({
        "status": status,
        "exact_continuation_pass": results.get("exact_continuation_pass"),
        "policy_eval_pass": results.get("policy_eval_pass"),
        "seed_effects": (results.get("seed_effects") or {}).get("pass"),
        "wall_s": results["active_wall_s"],
        "budget": (results.get("budget_snapshot") or {}).get("attempted"),
    }, indent=2))
    return 0 if status == "complete" and results.get("exact_continuation_pass") and results.get("policy_eval_pass") else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--role", default="")
    parser.add_argument("--attempt-id", default="")
    parser.add_argument("--run-dir", default="")
    parser.add_argument("--until", type=int, default=0)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--train-maxima", type=int, default=128)
    parser.add_argument("--recon-maxima", type=int, default=8)
    parser.add_argument("--dev-maxima", type=int, default=0)
    parser.add_argument("--snapshot", default="")
    parser.add_argument("--receipt", default="")
    args = parser.parse_args()
    if args.child:
        child_main(args)
        return 0
    return run_parent()


if __name__ == "__main__":
    raise SystemExit(main())
