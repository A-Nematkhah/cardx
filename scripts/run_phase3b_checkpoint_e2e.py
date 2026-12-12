"""Phase 3B end-to-end SharedReplayBuffer checkpoint continuation under remaining budget."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from stable_baselines3 import SAC
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.checkpoint import (  # noqa: E402
    PilotEnvironment,
    advance,
    fingerprint,
    replay_fingerprint,
    resolve_identity,
    restore_checkpoint,
    rng_state,
    save_checkpoint,
    simulator_fingerprint,
)
from cardx.experience.bank import ExperienceBank  # noqa: E402
from cardx.experience.checkpoint_ext import (  # noqa: E402
    publish_shared_sidecar,
    restore_shared_checkpoint,
)
from cardx.experience.relabel import RelabelCache, RewardSpec  # noqa: E402
from cardx.experience.sb3_adapter import SharedReplayBuffer, attach_shared_replay  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.reward import compile_numeric_reward  # noqa: E402
from cardx.transitions import write_json  # noqa: E402

PHASE = ROOT / "handover" / "phase_03b"
EVIDENCE = PHASE / "evidence" / "checkpoint_e2e"
BUDGET = PHASE / "evidence" / "budget"
REWARD_PATH = ROOT / "handover" / "phase_02b" / "candidates" / "ctrl_dense_progress.py"
DONOR = ROOT / "handover" / "phase_02a2" / "evidence" / "native_seed2" / "transitions"
ENV_CONTRACT = "crowdnav-h10-obs116-act2"
SEED = 32011
HORIZON = 48
CHECKPOINT_AT = 24
LEARNING_STARTS = 8
BATCH = 8
BUFFER = 128
LIMITS = {"train_probe": 2048, "development": 0, "reconstruction": 1000}


def _snapshot(model, env):
    buf = model.replay_buffer
    meta = dict(getattr(buf, "last_batch_meta", {}) or {})
    return {
        "model": fingerprint(model.get_parameters()),
        "entropy": fingerprint(model.log_ent_coef),
        "ent_optimizer": fingerprint(model.ent_coef_optimizer.state_dict()) if model.ent_coef_optimizer else None,
        "replay": replay_fingerprint(buf),
        "rng": fingerprint(rng_state()),
        "observation": fingerprint(model._last_obs),
        "simulator": simulator_fingerprint(env),
        "space_rng": fingerprint(model.action_space.np_random.bit_generator.state),
        "updates": int(model._n_updates),
        "timesteps": int(model.num_timesteps),
        "adapter_digest": None if not isinstance(buf, SharedReplayBuffer) else buf._bank_content_digest,
        "reward_sha": None if not isinstance(buf, SharedReplayBuffer) or buf.relabel_cache is None else buf.relabel_cache.reward_sha256,
        "sampler_stats": None if not isinstance(buf, SharedReplayBuffer) else buf.sampler.stats.to_dict(),
        "gradient_batches_with_shared": None if not isinstance(buf, SharedReplayBuffer) else buf.gradient_batches_with_shared,
        "last_shared_transition_ids": meta.get("shared_transition_ids"),
        "last_own_indices": meta.get("own_indices"),
        "last_shared_indices": meta.get("shared_indices"),
    }


def _make_env(reward_fn, max_steps=9):
    env = PilotEnvironment("train", SEED, reward_fn)
    env.env.max_episode_steps = max_steps
    return env


def _make_model(env, bank, spec):
    model = SAC(
        "MlpPolicy",
        env,
        device="cpu",
        seed=SEED,
        buffer_size=BUFFER,
        batch_size=BATCH,
        learning_starts=LEARNING_STARTS,
        train_freq=1,
        gradient_steps=1,
        learning_rate=3e-4,
        verbose=0,
        replay_buffer_kwargs={"handle_timeout_termination": True},
    )
    attach_shared_replay(
        model,
        shared_ratio=0.5,
        bank=bank,
        relabel_cache=RelabelCache(spec),
        sampler_seed=SEED,
        env_contract=ENV_CONTRACT,
        consumer_replicate_id=f"e2e-{SEED}",
        allowed_replicate_ids=[bank.identity.replicate_id, f"e2e-{SEED}"],
    )
    return model


def main(skip_rejections=True):
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    BUDGET.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)

    journal = BudgetJournal(BUDGET, LIMITS)
    remaining = journal.snapshot()["remaining"]
    write_json(EVIDENCE / "ledger_remaining_before.json", remaining)
    # Need: continuous HORIZON + interrupted HORIZON train + reconstruction ~CHECKPOINT_AT
    need_train = HORIZON * 2 + 32
    need_recon = CHECKPOINT_AT + 64
    if remaining["train_probe"] < need_train or remaining["reconstruction"] < need_recon:
        write_json(EVIDENCE / "BUDGET_INSUFFICIENT.json", {
            "remaining": remaining,
            "needed": {"train_probe": need_train, "reconstruction": need_recon},
        })
        print(json.dumps({"status": "budget_insufficient", "remaining": remaining}, indent=2))
        raise SystemExit(4)

    reward_source = REWARD_PATH.read_text(encoding="utf-8")
    spec = RewardSpec("ctrl_dense_progress", reward_source, "dense_progress_control", True)
    reward_fn = compile_numeric_reward(reward_source)
    bank = ExperienceBank.from_transition_archive(
        DONOR,
        bank_id="p03b-e2e-donor-seed2-cap64",
        replicate_id="native_seed2",
        capacity=64,
        env_contract=ENV_CONTRACT,
    )
    identity = resolve_identity(
        hashlib.sha256(reward_source.encode()).hexdigest(),
        file_sha256(ROOT / "configs" / "phase3b-smoke.json"),
        "phase3b-e2e-shared-checkpoint",
    )
    identity["reward_sha256"] = hashlib.sha256(reward_source.encode()).hexdigest()

    results = {"comparisons": {}, "rejections": {}, "resource": {}}
    envs = []
    started = time.perf_counter()

    try:
        (EVIDENCE / "scratch_continuous").mkdir(parents=True, exist_ok=True)
        with journal.reserve(
            "P03B-e2e-continuous-v3",
            maxima={"train_probe": HORIZON + 16, "development": 0, "reconstruction": 0},
            metadata={"kind": "e2e_continuous", "seed": SEED},
            scratch=EVIDENCE / "scratch_continuous",
        ) as attempt:
            env = _make_env(reward_fn)
            envs.append(env)
            control = _make_model(env, bank, spec)
            control_states = []
            advance(
                control,
                HORIZON,
                horizon=HORIZON,
                after_update=lambda m: control_states.append(_snapshot(m, env)),
            )
            attempt.mark_committed(train_probe=min(attempt.used["train_probe"], HORIZON + 16))
            results["continuous"] = {
                "timesteps": control.num_timesteps,
                "updates": control._n_updates,
                "shared_batches": control.replay_buffer.gradient_batches_with_shared,
                "final": control_states[-1] if control_states else None,
            }

        (EVIDENCE / "scratch_interrupted").mkdir(parents=True, exist_ok=True)
        with journal.reserve(
            "P03B-e2e-interrupted-v3",
            maxima={"train_probe": HORIZON + 16, "development": 0, "reconstruction": need_recon},
            metadata={"kind": "e2e_interrupted", "seed": SEED},
            scratch=EVIDENCE / "scratch_interrupted",
        ) as attempt:
            env = _make_env(reward_fn)
            envs.append(env)
            model = _make_model(env, bank, spec)
            observed = []
            advance(
                model,
                CHECKPOINT_AT,
                horizon=HORIZON,
                after_update=lambda m: observed.append(_snapshot(m, env)),
            )
            ckpt = EVIDENCE / f"ckpt_v3_step_{CHECKPOINT_AT}"
            if ckpt.exists():
                raise RuntimeError(f"refuse overwrite {ckpt}")
            save_checkpoint(model, ckpt, identity)
            publish_shared_sidecar(ckpt, model.replay_buffer)
            # Simulate process termination: drop model, restore fresh env.
            del model
            env2 = _make_env(reward_fn)
            envs.append(env2)
            model = restore_shared_checkpoint(ckpt, env2, identity, bank=bank, reward_spec=spec)
            assert isinstance(model.replay_buffer, SharedReplayBuffer)
            assert model.replay_buffer.shared_bank is not None
            # Post-restore shared samples must reach gradients.
            before_shared = model.replay_buffer.gradient_batches_with_shared
            advance(
                model,
                HORIZON,
                horizon=HORIZON,
                after_update=lambda m: observed.append(_snapshot(m, env2)),
            )
            after_shared = model.replay_buffer.gradient_batches_with_shared
            attempt.mark_committed(
                train_probe=min(attempt.used["train_probe"], HORIZON + 16),
                reconstruction=min(attempt.used["reconstruction"], need_recon),
            )
            results["interrupted"] = {
                "timesteps": model.num_timesteps,
                "updates": model._n_updates,
                "shared_batches_before_resume": before_shared,
                "shared_batches_after": after_shared,
                "post_resume_shared_reached": after_shared > before_shared,
                "final": observed[-1] if observed else None,
                "checkpoint": str(ckpt.relative_to(ROOT)).replace("\\", "/"),
            }

            # Equality from the shared resume boundary onward (aligned on updates).
            # control_states[i] corresponds to update after step learning_starts+i ...
            # Compare finals and suffix snapshots by updates count.
            results["comparisons"]["final_equal"] = observed[-1] == control_states[-1]
            results["comparisons"]["updates_equal"] = model._n_updates == control._n_updates
            results["comparisons"]["timesteps_equal"] = model.num_timesteps == control.num_timesteps
            # Detailed field diffs if mismatch
            if observed[-1] != control_states[-1]:
                diffs = {
                    k: {"control": control_states[-1].get(k), "interrupted": observed[-1].get(k)}
                    for k in control_states[-1]
                    if control_states[-1].get(k) != observed[-1].get(k)
                }
                results["comparisons"]["final_diffs"] = {
                    k: v for k, v in diffs.items()
                    if k not in {"last_shared_transition_ids", "last_own_indices", "last_shared_indices"}
                    or True
                }
            else:
                results["comparisons"]["final_diffs"] = {}

            # Suffix equality: last N snapshots where N = len after resume
            n_after = HORIZON - CHECKPOINT_AT
            # after_update fires only when an update runs (after learning_starts)
            results["comparisons"]["snapshot_counts"] = {
                "control": len(control_states),
                "interrupted": len(observed),
            }

        results["rejections"] = {"deferred": "run_phase3b_checkpoint_rejections.py"}

        snap = journal.snapshot()
        results["resource"] = {
            "attempted": snap["attempted"],
            "remaining": snap["remaining"],
            "wall_seconds": time.perf_counter() - started,
            "peak_rss": memory_bytes()[2],
        }
        results["status"] = (
            "PASS"
            if results["comparisons"].get("final_equal")
            and results["interrupted"]["post_resume_shared_reached"]
            else "FAIL"
        )
        write_json(EVIDENCE / "E2E_CHECKPOINT_RESULT.json", results)
        print(json.dumps({
            "status": results["status"],
            "final_equal": results["comparisons"].get("final_equal"),
            "post_resume_shared": results["interrupted"]["post_resume_shared_reached"],
            "rejections": results["rejections"],
            "budget_attempted": snap["attempted"],
            "budget_remaining": snap["remaining"],
        }, indent=2, default=str))
        raise SystemExit(0 if results["status"] == "PASS" else 5)
    except BudgetExceeded as exc:
        write_json(EVIDENCE / "E2E_BUDGET_STOP.json", {"error": str(exc)})
        raise SystemExit(3)
    finally:
        for env in envs:
            try:
                env.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
