"""Work Package A — standalone exact-continuation qualification (authorized).

A1: continuous 0→128
A2: 0→112 → publish → process exit → restore → 128
Compare full scientific state fingerprints. No SharedReplayBuffer.
"""
from __future__ import annotations

import argparse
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
    replay_fingerprint,
    restore_checkpoint,
    rng_state,
    simulator_fingerprint,
)
from cardx.config import Config  # noqa: E402
from cardx.event_reward import REWARD_ABI, REFERENCE_REWARD_ID, EpisodeCleanSuccessTracker  # noqa: E402
from cardx.instrumentation import ResourceProfile, process_tree_rss_bytes  # noqa: E402
from cardx.learner import make_sac, resolved_sac  # noqa: E402
from cardx.recording import TrainingObserver, checkpoint_link, publish_checkpoint, recover_checkpoint_publication  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, account_step, current_attempt, memory_bytes  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu  # noqa: E402
from cardx.transitions import EMPTY, iter_shards, open_recorder, read_json, write_json, writer_lock  # noqa: E402

OUT = ROOT / "handover" / "phase_rq1" / "work_package_a"
EVIDENCE = OUT / "evidence"
CONFIG = ROOT / "configs" / "wpa-standalone.json"
LIMITS = {"train_probe": 256, "development": 0, "reconstruction": 128}
WALL_LIMIT_S = 15 * 60
UNAVAILABLE = "UNAVAILABLE"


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


def scientific_snapshot(model, env) -> dict:
    """Capture comparable scientific state (not merely step counters)."""
    opt = {
        "actor_optimizer": model.actor.optimizer.state_dict(),
        "critic_optimizer": model.critic.optimizer.state_dict(),
        "ent_coef_optimizer": (
            None if model.ent_coef_optimizer is None else model.ent_coef_optimizer.state_dict()
        ),
    }
    return {
        "num_timesteps": int(model.num_timesteps),
        "n_updates": int(model._n_updates),
        "parameters": fingerprint(model.get_parameters()),
        "log_ent_coef": fingerprint(model.log_ent_coef),
        "optimizers": fingerprint(opt),
        "replay": replay_fingerprint(model.replay_buffer),
        "replay_pos": int(model.replay_buffer.pos),
        "replay_full": bool(model.replay_buffer.full),
        "rng": fingerprint(rng_state()),
        "last_obs": fingerprint(model._last_obs),
        "simulator": simulator_fingerprint(env),
        "space_rng": fingerprint(model.action_space.np_random.bit_generator.state),
        "prefix_len": len(env.prefix),
        "start_case": env.start_case,
    }


def archive_digest(root: Path) -> dict:
    rewards, terms, truncs, steps = [], [], [], []
    for _, batch in iter_shards(root / "transitions"):
        rewards.append(np.asarray(batch["sac_reward"], dtype=np.float32))
        terms.append(np.asarray(batch["terminated"]))
        truncs.append(np.asarray(batch["truncated"]))
        steps.append(np.asarray(batch["training_step"], dtype=np.int64))
    if not rewards:
        return {"n": 0, "sha256": None}
    r = np.concatenate(rewards)
    payload = (
        r.tobytes()
        + np.concatenate(terms).astype(np.uint8).tobytes()
        + np.concatenate(truncs).astype(np.uint8).tobytes()
        + np.concatenate(steps).tobytes()
    )
    return {
        "n": int(r.size),
        "sac_reward_sha256": sha256(r.tobytes()).hexdigest(),
        "transitions_sha256": sha256(payload).hexdigest(),
        "sac_reward_sum": float(r.sum()),
        "sac_reward_mean": float(r.mean()),
    }


def _run_segment(run_dir: Path, *, until: int, resume: bool, snapshot_path: Path | None, receipt_path: Path):
    clock = perf_counter(), process_time()
    config = Config.load(CONFIG)
    reward, identity, kind, meta = _reward_and_identity(
        config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID,
    )
    profile = ResourceProfile()
    profile.sample_memory()
    with deterministic_cpu(config.threads):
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
                    "work_package": "A",
                })
                write_json(run_dir / "reward_event_aware.json", meta)
                write_json(run_dir / "sac_resolved.json", resolved_sac(config))
            else:
                expected = read_json(run_dir / "run.json")["identity"]
                if identity != expected:
                    raise ValueError("Incompatible run identity on resume")
            env = PilotEnvironment("train", config.seed, reward)
            env._clean_tracker = EpisodeCleanSuccessTracker()
            recovery = recover_checkpoint_publication(run_dir, identity)
            if (run_dir / "checkpoint_link.json").is_file():
                parent, cursor = checkpoint_link(run_dir)
                with profile.timed("env_interaction_s"):
                    # Reconstruction is accounted via budget_role on env.step during restore.
                    model = restore_checkpoint(parent, env, identity)
                recon_note = "restored_from_checkpoint"
            else:
                cursor = EMPTY if (run_dir / "transitions" / "manifest.json").is_file() else None
                model = make_sac(env, config)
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
                if start:
                    observer.reset(env, env.previous_obs)
                env.reset_observer = observer.reset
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
                        attempt = current_attempt()
                        if attempt is not None:
                            # Logical learner counter commit for train_probe equals env steps this segment.
                            pass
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
        # Physical train_probe already counted by account_step during env.step.
        # Commit only what was used in this attempt for train_probe up to committed_train.
        already = attempt.committed["train_probe"]
        delta = committed_train - already
        if delta > 0:
            # used may already include all steps; commit the remainder of this segment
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
        "phase": "a_segment",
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
        "pid": os.getpid(),
    }
    write_json(receipt_path, _jsonable(receipt))
    print(json.dumps({"ok": True, "end": end, "updates": n_updates, "used": used}, allow_nan=False))
    return receipt, snap


def child_main(args):
    journal = BudgetJournal(EVIDENCE / "budget", LIMITS)
    maxima = {
        "train_probe": int(args.train_maxima),
        "development": 0,
        "reconstruction": int(args.recon_maxima),
    }
    run_dir = Path(args.run_dir)
    snap = Path(args.snapshot) if args.snapshot else None
    receipt = Path(args.receipt)
    with journal.reserve(args.attempt_id, maxima=maxima, metadata={"wpa": args.role}, scratch=EVIDENCE):
        _run_segment(run_dir, until=int(args.until), resume=bool(args.resume), snapshot_path=snap, receipt_path=receipt)


def compare_snapshots(a1: dict, a2: dict) -> dict:
    keys = [
        "num_timesteps", "n_updates", "parameters", "log_ent_coef", "optimizers",
        "replay", "replay_pos", "replay_full", "rng", "last_obs", "simulator", "space_rng",
    ]
    diffs = {k: {"a1": a1.get(k), "a2": a2.get(k), "equal": a1.get(k) == a2.get(k)} for k in keys}
    return {
        "all_equal": all(v["equal"] for v in diffs.values()),
        "fields": diffs,
    }


def run_parent():
    if OUT.exists():
        # Preserve prior RQ-1 evidence; only refresh WPA folder.
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    EVIDENCE.mkdir(parents=True)
    wall0 = perf_counter()
    results = {
        "authorized_limits": LIMITS,
        "wall_limit_s": WALL_LIMIT_S,
        "reward_abi": REWARD_ABI,
        "reward_id": REFERENCE_REWARD_ID,
        "config": str(CONFIG),
    }
    journal = BudgetJournal(EVIDENCE / "budget", LIMITS)
    a1_dir = EVIDENCE / "a1_continuous"
    a2_dir = EVIDENCE / "a2_interrupted"
    status = "complete"
    try:
        # --- A1 continuous in subprocess for clean receipts ---
        a1_receipt = EVIDENCE / "receipt_a1.json"
        a1_snap = EVIDENCE / "snapshot_a1.json"
        cmd = [
            sys.executable, str(Path(__file__)),
            "--child", "--role", "a1", "--attempt-id", "wpa_a1",
            "--run-dir", str(a1_dir), "--until", "128",
            "--train-maxima", "128", "--recon-maxima", "8",
            "--snapshot", str(a1_snap), "--receipt", str(a1_receipt),
        ]
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
        p = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
        results["a1_subprocess"] = {
            "returncode": p.returncode, "stdout": p.stdout[-2000:], "stderr": p.stderr[-2000:],
        }
        if p.returncode != 0:
            raise RuntimeError(f"A1 failed: {p.stderr[-1500:]}")

        # --- A2 phase 1: 0→112 then exit ---
        a2_r1 = EVIDENCE / "receipt_a2_phase1.json"
        cmd = [
            sys.executable, str(Path(__file__)),
            "--child", "--role", "a2_phase1", "--attempt-id", "wpa_a2_p1",
            "--run-dir", str(a2_dir), "--until", "112",
            "--train-maxima", "112", "--recon-maxima", "8",
            "--receipt", str(a2_r1),
        ]
        p = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
        results["a2_phase1_subprocess"] = {
            "returncode": p.returncode, "stdout": p.stdout[-2000:], "stderr": p.stderr[-2000:],
        }
        if p.returncode != 0:
            raise RuntimeError(f"A2 phase1 failed: {p.stderr[-1500:]}")

        # --- A2 phase 2: restore in NEW process → 128 ---
        a2_r2 = EVIDENCE / "receipt_a2_phase2.json"
        a2_snap = EVIDENCE / "snapshot_a2.json"
        cmd = [
            sys.executable, str(Path(__file__)),
            "--child", "--role", "a2_phase2", "--attempt-id", "wpa_a2_p2", "--resume",
            "--run-dir", str(a2_dir), "--until", "128",
            "--train-maxima", "16", "--recon-maxima", "112",
            "--snapshot", str(a2_snap), "--receipt", str(a2_r2),
        ]
        p = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
        results["a2_phase2_subprocess"] = {
            "returncode": p.returncode, "stdout": p.stdout[-2000:], "stderr": p.stderr[-2000:],
        }
        if p.returncode != 0:
            raise RuntimeError(f"A2 phase2 failed: {p.stderr[-1500:]}")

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
            and arch1.get("n") == arch2.get("n") == 128,
        }

        # Reward identity
        run1 = read_json(a1_dir / "run.json")
        run2 = read_json(a2_dir / "run.json")
        results["reward_identity"] = {
            "a1": {"reward": run1["reward"], "reward_id": run1["reward_id"], "sha": run1["identity"]["reward_sha256"]},
            "a2": {"reward": run2["reward"], "reward_id": run2["reward_id"], "sha": run2["identity"]["reward_sha256"]},
            "equal": run1["identity"]["reward_sha256"] == run2["identity"]["reward_sha256"],
        }

        receipts = {
            "a1": read_json(a1_receipt),
            "a2_phase1": read_json(a2_r1),
            "a2_phase2": read_json(a2_r2),
        }
        results["subprocess_receipts"] = receipts

        # Aggregate physical vs logical
        physical_train = sum(int((r.get("attempt_used") or {}).get("train_probe") or 0) for r in receipts.values())
        physical_recon = sum(int((r.get("attempt_used") or {}).get("reconstruction") or 0) for r in receipts.values())
        logical_train = sum(int(r.get("environment_steps_logical") or 0) for r in receipts.values())
        logical_updates = sum(int(r.get("optimizer_updates_logical") or 0) for r in receipts.values())
        results["resource_accounting"] = {
            "physical_train_probe": physical_train,
            "physical_reconstruction": physical_recon,
            "logical_environment_steps_sum": logical_train,
            "logical_gradient_updates_sum": logical_updates,
            "distinction": "physical=BudgetJournal attempt.used via account_step; logical=learner counters",
            "within_ceilings": physical_train <= 256 and physical_recon <= 128,
            "a2_phase2_reconstruction": (receipts["a2_phase2"].get("attempt_used") or {}).get("reconstruction"),
            "unknown_consumption": UNAVAILABLE if physical_recon is None else 0,
        }

        snap = journal.snapshot()
        results["budget_snapshot"] = {
            "attempted": snap["attempted"],
            "committed": snap["committed"],
            "remaining": snap["remaining"],
        }
        results["exact_continuation_pass"] = bool(
            comparison["all_equal"] and results["transition_comparison"]["equal"]
            and results["reward_identity"]["equal"]
        )
        if not results["exact_continuation_pass"]:
            status = "EXACT_CONTINUATION_FAILED"
            results["fatal"] = "Scientific state mismatch between A1 and A2"
    except BudgetExceeded as exc:
        status = "BudgetExceeded"
        results["fatal"] = str(exc)
    except Exception as exc:
        status = type(exc).__name__
        results["fatal"] = str(exc)
        results["traceback"] = traceback.format_exc()
    results["status"] = status
    results["active_wall_s"] = perf_counter() - wall0
    write_json(EVIDENCE / "WPA_RAW.json", _jsonable(results))
    print(json.dumps({
        "status": status,
        "exact_continuation_pass": results.get("exact_continuation_pass"),
        "wall_s": results["active_wall_s"],
        "budget": (results.get("budget_snapshot") or {}).get("attempted"),
    }, indent=2))
    return 0 if status == "complete" and results.get("exact_continuation_pass") else 1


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
    parser.add_argument("--snapshot", default="")
    parser.add_argument("--receipt", default="")
    args = parser.parse_args()
    if args.child:
        child_main(args)
        return 0
    return run_parent()


if __name__ == "__main__":
    raise SystemExit(main())
