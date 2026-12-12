"""Worker process for Phase 3B cross-process shared checkpoint recovery."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.checkpoint import (  # noqa: E402
    PilotEnvironment, advance, fingerprint, replay_fingerprint, resolve_identity,
    rng_state, save_checkpoint, simulator_fingerprint,
)
from cardx.experience.bank import ExperienceBank  # noqa: E402
from cardx.experience.checkpoint_ext import (  # noqa: E402
    publish_shared_sidecar, restore_shared_checkpoint, shared_checkpoint_is_complete,
)
from cardx.experience.relabel import RelabelCache, RewardSpec  # noqa: E402
from cardx.experience.sb3_adapter import SharedReplayBuffer, attach_shared_replay  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.resources import BudgetJournal  # noqa: E402
from cardx.reward import compile_numeric_reward  # noqa: E402
from cardx.transitions import write_json  # noqa: E402
from stable_baselines3 import SAC  # noqa: E402
import torch  # noqa: E402

SEED = 32101
HORIZON = 40
MID = 20
BATCH = 8
BUFFER = 128
LEARNING_STARTS = 8
ENV = "crowdnav-h10-obs116-act2"
LIMITS = {"train_probe": 2048, "development": 0, "reconstruction": 1000}
REWARD = ROOT / "handover" / "phase_02b" / "candidates" / "ctrl_dense_progress.py"
DONOR = ROOT / "handover" / "phase_02a2" / "evidence" / "native_seed2" / "transitions"
BUDGET = ROOT / "handover" / "phase_03b" / "evidence" / "budget"


def _snap(model, env):
    buf = model.replay_buffer
    meta = dict(getattr(buf, "last_batch_meta", {}) or {})
    return {
        "model": fingerprint(model.get_parameters()),
        "entropy": fingerprint(model.log_ent_coef),
        "ent_opt": fingerprint(model.ent_coef_optimizer.state_dict()) if model.ent_coef_optimizer else None,
        "replay": replay_fingerprint(buf),
        "rng": fingerprint(rng_state()),
        "sim": simulator_fingerprint(env),
        "obs": fingerprint(model._last_obs),
        "updates": int(model._n_updates),
        "steps": int(model.num_timesteps),
        "bank": buf._bank_content_digest if isinstance(buf, SharedReplayBuffer) else None,
        "reward": buf.relabel_cache.reward_sha256 if isinstance(buf, SharedReplayBuffer) and buf.relabel_cache else None,
        "shared_ids": meta.get("shared_transition_ids"),
        "shared_batches": getattr(buf, "gradient_batches_with_shared", None),
    }


def _bank():
    return ExperienceBank.from_transition_archive(
        DONOR, bank_id="p03b-xproc-donor", replicate_id="native_seed2", capacity=64,
        env_contract=ENV, ingestion_policy="stride", experiment_id="P03B-cross-process",
        scenario_reservation={"phase": "train", "note": "engineering_cross_process"},
    )


def _spec():
    src = REWARD.read_text(encoding="utf-8")
    return RewardSpec("ctrl_dense_progress", src, "dense_progress_control", True), src


def _model(env, bank, spec):
    model = SAC(
        "MlpPolicy", env, device="cpu", seed=SEED, buffer_size=BUFFER, batch_size=BATCH,
        learning_starts=LEARNING_STARTS, train_freq=1, gradient_steps=1, learning_rate=3e-4, verbose=0,
        replay_buffer_kwargs={"handle_timeout_termination": True},
    )
    attach_shared_replay(
        model, shared_ratio=0.5, bank=bank, relabel_cache=RelabelCache(spec), sampler_seed=SEED,
        env_contract=ENV, consumer_replicate_id=f"xproc-{SEED}",
        allowed_replicate_ids=[bank.identity.replicate_id, f"xproc-{SEED}"],
    )
    return model


def publish(out: Path):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    journal = BudgetJournal(BUDGET, LIMITS)
    scratch = out / "scratch_publish"
    scratch.mkdir(parents=True, exist_ok=True)
    spec, src = _spec()
    reward_fn = compile_numeric_reward(src)
    bank = _bank()
    identity = resolve_identity(hashlib.sha256(src.encode()).hexdigest(), file_sha256(REWARD), "p03b-xproc")
    identity["reward_sha256"] = hashlib.sha256(src.encode()).hexdigest()
    with journal.reserve("P03B-xproc-publish", maxima={"train_probe": 32, "development": 0, "reconstruction": 0},
                         metadata={"role": "publish"}, scratch=scratch) as attempt:
        env = PilotEnvironment("train", SEED, reward_fn)
        env.env.max_episode_steps = 9
        model = _model(env, bank, spec)
        advance(model, MID, horizon=HORIZON)
        ckpt = out / "ckpt_mid"
        if ckpt.exists():
            import shutil
            shutil.rmtree(ckpt)
        save_checkpoint(model, ckpt, identity)
        publish_shared_sidecar(ckpt, model.replay_buffer)
        assert shared_checkpoint_is_complete(ckpt)
        write_json(out / "publish_meta.json", {
            "mid_steps": model.num_timesteps,
            "updates": model._n_updates,
            "shared_batches": model.replay_buffer.gradient_batches_with_shared,
            "checkpoint": str(ckpt),
            "complete": True,
            "identity_reward": identity["reward_sha256"],
            "bank_digest": bank.identity.content_digest,
        })
        write_json(out / "identity.json", identity)
        attempt.mark_committed(train_probe=min(attempt.used["train_probe"], 32))
        env.close()


def continue_run(out: Path):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    journal = BudgetJournal(BUDGET, LIMITS)
    scratch = out / "scratch_continue"
    scratch.mkdir(parents=True, exist_ok=True)
    spec, src = _spec()
    reward_fn = compile_numeric_reward(src)
    bank = _bank()
    identity = json.loads((out / "identity.json").read_text(encoding="utf-8"))
    ckpt = out / "ckpt_mid"
    with journal.reserve("P03B-xproc-continue", maxima={"train_probe": 32, "development": 0, "reconstruction": 32},
                         metadata={"role": "continue"}, scratch=scratch) as attempt:
        env = PilotEnvironment("train", SEED, reward_fn)
        env.env.max_episode_steps = 9
        model = restore_shared_checkpoint(ckpt, env, identity, bank=bank, reward_spec=spec)
        before = model.replay_buffer.gradient_batches_with_shared
        advance(model, HORIZON, horizon=HORIZON)
        after = model.replay_buffer.gradient_batches_with_shared
        write_json(out / "continue_meta.json", {
            "final": _snap(model, env),
            "post_resume_shared": after > before,
            "shared_batches_before": before,
            "shared_batches_after": after,
        })
        attempt.mark_committed(
            train_probe=min(attempt.used["train_probe"], 32),
            reconstruction=min(attempt.used["reconstruction"], 32),
        )
        env.close()


def continuous(out: Path):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    journal = BudgetJournal(BUDGET, LIMITS)
    scratch = out / "scratch_continuous"
    scratch.mkdir(parents=True, exist_ok=True)
    spec, src = _spec()
    reward_fn = compile_numeric_reward(src)
    bank = _bank()
    with journal.reserve("P03B-xproc-continuous", maxima={"train_probe": 48, "development": 0, "reconstruction": 0},
                         metadata={"role": "continuous"}, scratch=scratch) as attempt:
        env = PilotEnvironment("train", SEED, reward_fn)
        env.env.max_episode_steps = 9
        model = _model(env, bank, spec)
        advance(model, HORIZON, horizon=HORIZON)
        write_json(out / "continuous_meta.json", {"final": _snap(model, env)})
        attempt.mark_committed(train_probe=min(attempt.used["train_probe"], 48))
        env.close()


if __name__ == "__main__":
    cmd, out_s = sys.argv[1], Path(sys.argv[2])
    out_s.mkdir(parents=True, exist_ok=True)
    if cmd == "publish":
        publish(out_s)
    elif cmd == "continue":
        continue_run(out_s)
    elif cmd == "continuous":
        continuous(out_s)
    else:
        raise SystemExit(f"unknown command {cmd}")
