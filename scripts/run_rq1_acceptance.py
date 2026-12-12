"""RQ-1 engineering acceptance runner within authorized budgets.

Ceilings: train/probe 1024, reconstruction 640, development 0, wall 55 min, CPU, LLM 0.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import traceback
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from cardx.event_reward import (  # noqa: E402
    REFERENCE_REWARD_ID,
    REWARD_ABI,
    bootstrap_continuation_mask,
    effective_replay_done,
    make_event_aware_reward,
    sac_td_target,
)
from cardx.experience.bank import ExperienceBank  # noqa: E402
from cardx.experience.checkpoint_ext import shared_checkpoint_is_complete  # noqa: E402
from cardx.experience.relabel import RelabelCache, event_aware_reference_spec  # noqa: E402
from cardx.experience.sb3_adapter import SharedReplayBuffer, attach_shared_replay  # noqa: E402
from cardx.instrumentation import ResourceProfile, UNAVAILABLE  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, account_step  # noqa: E402
from cardx.run import train  # noqa: E402
from cardx.transitions import open_recorder, read_json, write_json  # noqa: E402

OUT = ROOT / "handover" / "phase_rq1"
EVIDENCE = OUT / "evidence"
LIMITS = {"train_probe": 1024, "development": 0, "reconstruction": 640}
WALL_LIMIT_S = 55 * 60


def _row(schema, **kwargs):
    row = {k: np.zeros(shape, dtype=dtype) for k, (dtype, shape) in schema.items()}
    row.update(kwargs)
    return row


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


def _write_json(path: Path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, _jsonable(doc))


def _sha_file(path: Path) -> str:
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_pytest_offline(profile: ResourceProfile, results: dict):
    t0 = perf_counter()
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_rq1_event_reward.py", "-q", "--tb=short"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    results["offline_pytest"] = {
        "returncode": proc.returncode,
        "stdout": proc.stdout[-4000:],
        "stderr": proc.stderr[-2000:],
        "wall_s": perf_counter() - t0,
        "go": proc.returncode == 0,
    }
    profile.failed_attempts += int(proc.returncode != 0)


def run_legacy_regression(journal: BudgetJournal, profile: ResourceProfile, results: dict):
    """Native short train + numeric compile parity against archived candidate."""
    run_dir = EVIDENCE / "native_regression"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    maxima = {"train_probe": 64, "development": 0, "reconstruction": 64}
    with journal.reserve("rq1_native_reg", maxima=maxima, metadata={"rq1": "native"}, scratch=EVIDENCE):
        with profile.timed("env_interaction_s"):
            receipt = train(
                run_dir,
                config_file=ROOT / "configs" / "rq1-engineering.json",
                until=64,
            )
    # Numeric candidate still compiles and is finite (does not alter Vanilla baseline).
    src = (ROOT / "handover" / "phase_02b" / "candidates" / "ctrl_dense_progress.py").read_text(encoding="utf-8")
    from cardx.reward import _scalar_reward, compile_numeric_reward
    reward = compile_numeric_reward(src)
    obs = np.zeros(116, np.float32)
    obs[4] = 1.0
    val = np.float32(_scalar_reward(reward(obs, np.zeros(2, np.float32), obs)))
    results["legacy_regression"] = {
        "native_steps": receipt["environment_steps"],
        "native_receipt_end": receipt["end_step"],
        "numeric_finite": bool(np.isfinite(val)),
        "go": receipt["environment_steps"] == 64 and np.isfinite(val),
    }


def run_event_aware_parity(journal: BudgetJournal, profile: ResourceProfile, results: dict):
    run_dir = EVIDENCE / "event_aware_online"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    maxima = {"train_probe": 256, "development": 0, "reconstruction": 128}
    with journal.reserve("rq1_event_online", maxima=maxima, metadata={"rq1": "event"}, scratch=EVIDENCE):
        with profile.timed("env_interaction_s"):
            receipt = train(
                run_dir,
                config_file=ROOT / "configs" / "rq1-engineering.json",
                until=256,
                reward_mode=REWARD_ABI,
                reward_id=REFERENCE_REWARD_ID,
            )
    bank = ExperienceBank.from_transition_archive(
        run_dir / "transitions",
        bank_id="rq1_online",
        replicate_id="seed7",
        capacity=256,
        env_contract="crowdnav-h10-obs116-act2",
        ingestion_policy="complete",
    )
    cache = RelabelCache(event_aware_reference_spec())
    with profile.timed("relabel_s"):
        labels = cache.label_batch(bank, np.arange(len(bank)))
    mismatches = int(np.sum(labels != bank.original_sac_reward))
    profile.cache_hits = cache.hits
    profile.cache_misses = cache.misses
    # Save representative factual transitions
    sample_path = EVIDENCE / "factual_transitions_sample.json"
    samples = []
    for i in range(min(8, len(bank))):
        samples.append({
            "transition_id": bank.transition_id(i),
            "events": bank.canonical_events(i),
            "online_sac_reward": float(bank.original_sac_reward[i]),
            "offline_relabel": float(labels[i]),
            "terminated": bool(bank.terminated[i]),
            "truncated": bool(bank.truncated[i]),
            "timeout": bool(bank.timeout[i]),
        })
    _write_json(sample_path, {"n": len(samples), "rows": samples})
    results["online_offline_parity"] = {
        "n": len(bank),
        "mismatches": mismatches,
        "cache_hits": cache.hits,
        "cache_misses": cache.misses,
        "reward_sha256": cache.reward_sha256,
        "go": mismatches == 0 and bank.has_event_columns(),
    }
    run_meta = read_json(run_dir / "run.json")
    results["reward_identity"] = {
        "reward": run_meta.get("reward"),
        "reward_id": run_meta.get("reward_id"),
        "identity": run_meta.get("identity"),
        "go": run_meta.get("reward") == REWARD_ABI and run_meta.get("reward_id") == REFERENCE_REWARD_ID,
    }


def run_shared_and_checkpoint(journal: BudgetJournal, profile: ResourceProfile, results: dict):
    """Production-path shared checkpoint publish + incomplete reject + cross-process continue."""
    donor_dir = EVIDENCE / "event_aware_online"
    consumer_dir = EVIDENCE / "shared_consumer"
    if consumer_dir.exists():
        shutil.rmtree(consumer_dir)
    bank = ExperienceBank.from_transition_archive(
        donor_dir / "transitions",
        bank_id="rq1_donor",
        replicate_id="seed7",
        capacity=128,
        env_contract="crowdnav-h10-obs116-act2",
        ingestion_policy="prefix",
    )
    # Synthetic geo-only unsafe timeout SAC target check (offline)
    cont = bootstrap_continuation_mask(terminated=False, truncated=True)
    target = sac_td_target(reward=-20.0, gamma=0.99, next_value=5.0, continuation_mask=cont)
    results["sac_target_verification"] = {
        "terminated": 0,
        "truncated": 1,
        "reward": -20,
        "effective_replay_done": effective_replay_done(terminated=False, truncated=True),
        "continuation_mask": cont,
        "gamma": 0.99,
        "soft_continuation_value": 5.0,
        "expected_target": -15.05,
        "computed_target": target,
        "go": abs(target + 15.05) < 1e-9,
    }

    maxima = {"train_probe": 256, "development": 0, "reconstruction": 200}
    with journal.reserve("rq1_shared", maxima=maxima, metadata={"rq1": "shared"}, scratch=EVIDENCE) as attempt:
        from cardx.checkpoint import PilotEnvironment, advance
        from cardx.config import Config
        from cardx.learner import make_sac
        from cardx.recording import TrainingObserver, publish_checkpoint
        from cardx.transitions import open_recorder, writer_lock
        from cardx.run import deterministic_cpu, _reward_and_identity
        from dataclasses import asdict

        config = Config.load(ROOT / "configs" / "rq1-engineering.json")
        reward, identity, kind, meta = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID,
        )
        consumer_dir.mkdir(parents=True, exist_ok=False)
        with deterministic_cpu(config.threads):
            with writer_lock(consumer_dir):
                write_json(consumer_dir / "run.json", {
                    "configuration": asdict(config), "identity": identity,
                    "reward": kind, "reward_id": REFERENCE_REWARD_ID, "reward_abi": REWARD_ABI,
                    "reward_meta": meta, "shared_ratio": 0.5,
                })
                write_json(consumer_dir / "reward_event_aware.json", meta)
                env = PilotEnvironment("train", config.seed + 1, reward)
                model = make_sac(env, config)
                cache = RelabelCache(event_aware_reference_spec())
                attach_shared_replay(
                    model, shared_ratio=0.5, bank=bank, relabel_cache=cache,
                    sampler_seed=11, consumer_replicate_id="consumer7",
                    allowed_replicate_ids=["seed7"], scientific=True,
                )
                with open_recorder(consumer_dir / "transitions", identity, shard_size=config.shard_size) as recorder:
                    observer = TrainingObserver(recorder)
                    env.reset_observer = observer.reset
                    env.step_observer = observer.step
                    with profile.timed("env_interaction_s"):
                        advance(model, 128, horizon=config.steps)
                    assert model.replay_buffer.gradient_batches_with_shared > 0
                    shared_grads = int(model.replay_buffer.gradient_batches_with_shared)
                    with profile.timed("checkpoint_publish_s"):
                        path = publish_checkpoint(model, consumer_dir, identity, recorder)
                    assert shared_checkpoint_is_complete(path)
                    marker = path / "shared_checkpoint_complete.json"
                    marker.unlink()
                    incomplete_rejected = not shared_checkpoint_is_complete(path)
                    side = path / "shared_experience.pkl"
                    assert side.is_file()
                    complete = {
                        "version": 1,
                        "sidecar": "shared_experience.pkl",
                        "sidecar_sha256_file": "shared_experience.pkl.sha256",
                        "bank_content_digest": model.replay_buffer._bank_content_digest,
                        "shared_ratio": 0.5,
                        "reward_sha256": cache.reward_sha256,
                    }
                    marker.write_text(json.dumps(complete, indent=2) + "\n", encoding="utf-8")
                    assert shared_checkpoint_is_complete(path)
                env.close()
                attempt.mark_committed(train_probe=128)
                profile.gradient_updates = shared_grads

        results["shared_replay"] = {
            "gradient_batches_with_shared": shared_grads,
            "incomplete_rejected": incomplete_rejected,
            "publication_complete": shared_checkpoint_is_complete(path),
            "go": shared_grads > 0 and incomplete_rejected and shared_checkpoint_is_complete(path),
        }
        results["checkpoint_transaction"] = {
            "path": str(path),
            "complete": shared_checkpoint_is_complete(path),
            "link_exists": (consumer_dir / "checkpoint_link.json").is_file(),
            "go": shared_checkpoint_is_complete(path) and (consumer_dir / "checkpoint_link.json").is_file(),
        }

    child = EVIDENCE / "cross_process_child.py"
    child.write_text(
        "\n".join([
            "import json",
            "import sys",
            "from pathlib import Path",
            f"ROOT = Path(r'{ROOT}')",
            "sys.path[:0] = [str(ROOT / 'src')]",
            "from cardx.checkpoint import PilotEnvironment, advance",
            "from cardx.config import Config",
            "from cardx.event_reward import REFERENCE_REWARD_ID, make_event_aware_reward",
            "from cardx.experience.bank import ExperienceBank",
            "from cardx.experience.checkpoint_ext import restore_shared_checkpoint",
            "from cardx.experience.relabel import event_aware_reference_spec",
            "from cardx.recording import checkpoint_link",
            "from cardx.transitions import read_json",
            f"consumer = Path(r'{consumer_dir}')",
            f"donor_dir = Path(r'{donor_dir}')",
            "run = read_json(consumer / 'run.json')",
            "config = Config(**run['configuration'])",
            "identity = run['identity']",
            "path, cursor = checkpoint_link(consumer)",
            "reward = make_event_aware_reward(REFERENCE_REWARD_ID)",
            "env = PilotEnvironment('train', config.seed + 1, reward)",
            "bank = ExperienceBank.from_transition_archive(",
            "    donor_dir / 'transitions', bank_id='rq1_donor', replicate_id='seed7',",
            "    capacity=128, env_contract='crowdnav-h10-obs116-act2', ingestion_policy='prefix',",
            ")",
            "model = restore_shared_checkpoint(",
            "    path, env, identity, bank=bank, reward_spec=event_aware_reference_spec(),",
            ")",
            "start = model.num_timesteps",
            "assert start == 128, start",
            "advance(model, 160, horizon=config.steps)",
            "print(json.dumps({'start': start, 'end': model.num_timesteps,",
            "                  'shared_grads': model.replay_buffer.gradient_batches_with_shared}))",
            "env.close()",
            "",
        ]),
        encoding="utf-8",
    )
    maxima2 = {"train_probe": 64, "development": 0, "reconstruction": 248}
    t0 = perf_counter()
    with journal.reserve("rq1_xproc", maxima=maxima2, metadata={"rq1": "xproc"}, scratch=EVIDENCE) as attempt:
        # Reconstruction cost of restore is accounted when env reconstructs; here we charge train for advance.
        proc = subprocess.run([sys.executable, str(child)], cwd=str(ROOT), capture_output=True, text=True)
        if proc.returncode != 0:
            results["cross_process_continuation"] = {
                "go": False,
                "returncode": proc.returncode,
                "stderr": proc.stderr[-3000:],
                "stdout": proc.stdout[-2000:],
            }
            profile.failed_attempts += 1
            attempt.mark_committed(train_probe=0)
        else:
            line = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")][-1]
            payload = json.loads(line)
            delta = int(payload["end"] - payload["start"])
            for _ in range(delta):
                account_step("train_probe")
            attempt.mark_committed(train_probe=delta)
            results["cross_process_continuation"] = {
                **payload,
                "wall_s": perf_counter() - t0,
                "go": payload["start"] == 128 and payload["end"] == 160,
            }


def run_resource_instrumentation(profile: ResourceProfile, results: dict, wall0: float):
    profile.active_wall_s = perf_counter() - wall0
    profile.sample_memory()
    # Bounded calibration toggle
    t0 = perf_counter()
    for _ in range(1000):
        _ = effective_replay_done(terminated=False, truncated=True)
    profile.calibration_overhead_s = perf_counter() - t0
    row = profile.to_row()
    results["resource_instrumentation"] = {
        "row": row,
        "wall_under_limit": profile.active_wall_s <= WALL_LIMIT_S,
        "go": (
            row["peak_rss_bytes"] != UNAVAILABLE
            and row["active_wall_s"] != UNAVAILABLE
            and profile.active_wall_s <= WALL_LIMIT_S
        ),
    }
    # CSV
    import csv
    csv_path = OUT / "RESOURCE_PROFILE.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        writer.writeheader()
        writer.writerow(row)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    wall0 = perf_counter()
    profile = ResourceProfile()
    results = {"authorized_limits": LIMITS, "wall_limit_s": WALL_LIMIT_S}
    journal = BudgetJournal(EVIDENCE / "budget", LIMITS)
    status = "complete"
    try:
        run_pytest_offline(profile, results)
        if not results["offline_pytest"]["go"]:
            raise RuntimeError("Offline pytest failed")
        run_legacy_regression(journal, profile, results)
        run_event_aware_parity(journal, profile, results)
        run_shared_and_checkpoint(journal, profile, results)
        run_resource_instrumentation(profile, results, wall0)
    except BudgetExceeded as exc:
        status = "BudgetExceeded"
        results["fatal"] = str(exc)
        profile.failed_attempts += 1
    except Exception as exc:
        status = type(exc).__name__
        results["fatal"] = str(exc)
        results["traceback"] = traceback.format_exc()
        profile.failed_attempts += 1
    snap = journal.snapshot()
    results["budget_snapshot"] = snap
    results["status"] = status
    results["active_wall_s"] = perf_counter() - wall0
    _write_json(EVIDENCE / "ACCEPTANCE_RAW.json", results)
    print(json.dumps({"status": status, "wall_s": results["active_wall_s"], "budget": snap["attempted"]}, indent=2))
    return 0 if status == "complete" and results.get("offline_pytest", {}).get("go") else 1


if __name__ == "__main__":
    raise SystemExit(main())
