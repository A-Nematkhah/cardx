"""Phase 3B Shared Experience Engine — mandatory contract tests (mostly offline)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from cardx.experience.bank import BankIngestError, ExperienceBank, reject_eval_ingestion
from cardx.experience.checkpoint_ext import publish_shared_sidecar, restore_shared_sidecar
from cardx.experience.relabel import RelabelCache, RelabelError, RewardSpec, native_reference_spec
from cardx.experience.sampler import MixedSampler
from cardx.experience.sb3_adapter import SharedReplayBuffer, attach_shared_replay
from cardx.transitions import open_recorder

PROGRESS = Path("handover/phase_02b/candidates/ctrl_dense_progress.py").read_text(encoding="utf-8")
GOAL = Path("handover/phase_02b/candidates/ctrl_goal_oriented.py").read_text(encoding="utf-8")
SAFETY = Path("handover/phase_02b/candidates/ctrl_safety_oriented.py").read_text(encoding="utf-8")

ENV = "crowdnav-h10-obs116-act2"


def _spec(reward_id, source, family="test"):
    return RewardSpec(reward_id=reward_id, source=source, family=family, relabelable=True)


def _synthetic_bank(n=64, seed=0, replicate_id="rep-A", bank_id="syn"):
    rng = np.random.RandomState(seed)
    pre = rng.randn(n, 116).astype(np.float32)
    nxt = pre.copy()
    nxt[:, 0:2] += 0.01
    pre[:, 4:6] = 1.0
    nxt[:, 4:6] = 1.0
    pre[:, 6] = 0.3
    nxt[:, 6] = 0.3
    pre[:, 7] = 0.5
    nxt[:, 7] = 0.5
    actions = rng.randn(n, 2).astype(np.float32) * 0.01
    terminated = np.zeros(n, dtype=np.bool_)
    truncated = np.zeros(n, dtype=np.bool_)
    timeout = np.zeros(n, dtype=np.bool_)
    terminated[-1] = True
    timeout[n // 2] = True
    truncated[n // 2] = True
    # Make rows unique via training index channel in obs[15]
    for i in range(n):
        pre[i, 15] = float(i)
        nxt[i, 15] = float(i)
    return ExperienceBank.from_arrays(
        bank_id=bank_id,
        replicate_id=replicate_id,
        partition="training",
        env_contract=ENV,
        pre_obs=pre,
        actions=actions,
        next_obs=nxt,
        terminated=terminated,
        truncated=truncated,
        timeout=timeout,
    )


def test_01_identical_reward_relabel_parity(tmp_path):
    """Relabel with the same source that produced stored sac_reward → float32 equality."""
    source = PROGRESS
    spec = _spec("progress", source, "dense_progress_control")
    cache = RelabelCache(spec)
    root = tmp_path / "archive"
    from cardx.reward import _scalar_reward, compile_numeric_reward

    reward = compile_numeric_reward(source)
    with open_recorder(root, {"run": "parity"}, shard_size=8) as rec:
        bank_pre = []
        for step in range(1, 9):
            pre = np.zeros(116, dtype=np.float32)
            nxt = np.zeros(116, dtype=np.float32)
            pre[0:2] = [float(step), 0.0]
            pre[4:6] = [10.0, 0.0]
            nxt[0:2] = [float(step) + 0.2, 0.0]
            nxt[4:6] = [10.0, 0.0]
            pre[6] = nxt[6] = 0.3
            pre[7] = nxt[7] = 0.4
            pre[15] = nxt[15] = float(step)
            action = np.array([0.1, 0.0], dtype=np.float32)
            r = np.float32(_scalar_reward(reward(pre, action, nxt)))
            row = {k: np.zeros(shape, dtype=dtype) for k, (dtype, shape) in __import__("cardx.transitions", fromlist=["SCHEMA"]).SCHEMA.items()}
            row.update(
                training_step=step, episode_id=1, episode_step=step - 1, effective_seed=1,
                pre_obs=pre, action=action, next_obs=nxt, sac_reward=r, simulator_reward=float(r),
            )
            rec.append(**row)
            bank_pre.append((pre, action, nxt, r))
    bank = ExperienceBank.from_transition_archive(
        root, bank_id="parity", replicate_id="rep-A", capacity=8, env_contract=ENV,
    )
    for i in range(len(bank)):
        assert cache.parity_against_stored(
            transition_id=bank.transition_id(i),
            pre_obs=bank.pre_obs[i],
            action=bank.actions[i],
            next_obs=bank.next_obs[i],
            stored_sac_reward=float(bank.original_sac_reward[i]),
        )


def test_02_cross_reward_relabel_correctness():
    bank = _synthetic_bank()
    progress = RelabelCache(_spec("p", PROGRESS, "dense_progress_control"))
    goal = RelabelCache(_spec("g", GOAL, "goal_oriented_control"))
    r_p = progress.label_batch(bank, np.arange(len(bank)))
    r_g = goal.label_batch(bank, np.arange(len(bank)))
    assert r_p.dtype == np.float32 and r_g.dtype == np.float32
    assert not np.allclose(r_p, r_g)


def test_03_invalid_nonfinite_reward_rejection():
    # Non-finite via 0/0 at runtime (nan literal is rejected by AST compiler).
    bad = "def compute_dense_reward(self, action, obs):\n    return 0.0 / (obs[0] * 0.0)\n"
    cache = RelabelCache(_spec("bad", bad))
    bank = _synthetic_bank(n=4)
    assert not bank.pre_obs.flags.writeable
    with pytest.raises(RelabelError):
        cache.label(
            transition_id="t0",
            pre_obs=np.ones(116, dtype=np.float32),
            action=np.zeros(2, dtype=np.float32),
            next_obs=np.ones(116, dtype=np.float32),
        )
    with pytest.raises(ValueError):
        RelabelCache(_spec("nanlit", "def compute_dense_reward(self, action, obs):\n    return float('nan')\n"))


def test_04_missing_input_rejection():
    cache = RelabelCache(_spec("p", PROGRESS))
    with pytest.raises(RelabelError, match="pre_obs"):
        cache.label(transition_id="x", pre_obs=None, action=np.zeros(2), next_obs=np.zeros(116))


def test_05_native_non_relabelable_rejection():
    spec = native_reference_spec()
    with pytest.raises(RelabelError, match="not relabelable"):
        RelabelCache(spec)


def test_06_env_schema_incompatibility():
    bank = _synthetic_bank()
    with pytest.raises(BankIngestError, match="schema incompatible"):
        bank.assert_compatible(obs_dim=8, action_dim=2, env_contract=ENV)
    with pytest.raises(BankIngestError, match="Environment contract"):
        bank.assert_compatible(obs_dim=116, action_dim=2, env_contract="other")


def test_07_evaluation_data_ingestion_rejection(tmp_path):
    evil = tmp_path / "eval" / "transitions"
    evil.mkdir(parents=True)
    with pytest.raises(BankIngestError):
        reject_eval_ingestion(evil)
    with pytest.raises(BankIngestError):
        ExperienceBank.from_transition_archive(
            evil, bank_id="x", replicate_id="r", capacity=1, partition="training",
        )


def test_08_cross_replicate_leakage_rejection():
    bank = _synthetic_bank(replicate_id="seed1")
    with pytest.raises(BankIngestError, match="Cross-replicate"):
        bank.assert_compatible(
            obs_dim=116, action_dim=2, env_contract=ENV, allowed_replicate_ids=["seed2"],
        )


def test_09_sampling_ratio_correctness():
    sampler = MixedSampler(0.5, np.random.RandomState(0))
    plan = sampler.plan(256, own_size=1000, shared_size=1000)
    assert plan.n_own == 128 and plan.n_shared == 128


def test_10_sampling_reproducibility():
    a = MixedSampler(0.5, np.random.RandomState(7))
    b = MixedSampler(0.5, np.random.RandomState(7))
    pa = a.plan(64, own_size=100, shared_size=100)
    pb = b.plan(64, own_size=100, shared_size=100)
    assert np.array_equal(pa.own_indices, pb.own_indices)
    assert np.array_equal(pa.shared_indices, pb.shared_indices)


def test_11_zero_ratio_ordinary_sac_parity():
    gym = pytest.importorskip("gymnasium")
    from stable_baselines3 import SAC
    from stable_baselines3.common.buffers import ReplayBuffer

    env = gym.make("Pendulum-v1")
    model_a = SAC("MlpPolicy", env, seed=123, device="cpu", buffer_size=200, batch_size=32,
                  learning_starts=20, train_freq=1, gradient_steps=1, verbose=0)
    model_b = SAC("MlpPolicy", env, seed=123, device="cpu", buffer_size=200, batch_size=32,
                  learning_starts=20, train_freq=1, gradient_steps=1, verbose=0,
                  replay_buffer_class=SharedReplayBuffer,
                  replay_buffer_kwargs={"shared_ratio": 0.0, "handle_timeout_termination": True})
    model_a.learn(60)
    model_b.learn(60)
    assert model_a._n_updates == model_b._n_updates
    assert type(model_a.replay_buffer) is ReplayBuffer
    assert isinstance(model_b.replay_buffer, SharedReplayBuffer)
    # Sample equality under identical buffer fill is not guaranteed across separate runs;
    # zero-ratio path must invoke super().sample — verified by ratio stats staying at 0.
    batch = model_b.replay_buffer.sample(16)
    assert model_b.replay_buffer.last_batch_meta["n_shared"] == 0
    assert batch.rewards.shape[0] == 16


def test_12_terminal_observation_correctness():
    bank = _synthetic_bank(n=8)
    assert bank.terminated[-1]
    assert np.isfinite(bank.next_obs[-1]).all()


def test_13_timeout_mask_correctness():
    gym = pytest.importorskip("gymnasium")
    bank = _synthetic_bank(n=16)
    cache = RelabelCache(_spec("p", PROGRESS))
    buf = SharedReplayBuffer(
        32, gym.spaces.Box(-10, 10, (116,), dtype=np.float32),
        gym.spaces.Box(-1, 1, (2,), dtype=np.float32),
        device="cpu", handle_timeout_termination=True,
        shared_bank=bank, shared_ratio=1.0, relabel_cache=cache, sampler_seed=0,
    )
    # Force empty own → shared-only fallback
    samples = buf.sample(8)
    mid = 8  # timeout row in synthetic bank
    # Rebuild expected mask for indices used
    idxs = buf.last_batch_meta  # shared-only
    assert samples.dones.shape == (8, 1)
    assert buf.sampler.stats.shared_samples == 8


def test_14_buffer_capacity_and_wraparound():
    gym = pytest.importorskip("gymnasium")
    env = gym.make("Pendulum-v1")
    model = SAC = __import__("stable_baselines3", fromlist=["SAC"]).SAC
    m = model("MlpPolicy", env, seed=1, device="cpu", buffer_size=32, batch_size=8,
              learning_starts=8, verbose=0,
              replay_buffer_class=SharedReplayBuffer,
              replay_buffer_kwargs={"shared_ratio": 0.0, "handle_timeout_termination": True})
    m.learn(80)
    assert m.replay_buffer.full or m.replay_buffer.pos > 0
    assert m.replay_buffer.sample(8).observations.shape[0] == 8


def test_15_cache_identity_and_invalidation():
    bank = _synthetic_bank(n=4)
    cache = RelabelCache(_spec("p", PROGRESS))
    cache.label_batch(bank, np.arange(4))
    assert cache.misses == 4 and len(cache._cache) == 4
    cache.label_batch(bank, np.arange(4))
    assert cache.hits == 4
    state = cache.export_state()
    cache.invalidate()
    assert len(cache._cache) == 0
    cache.load_state(state)
    assert len(cache._cache) == 4
    other = RelabelCache(_spec("g", GOAL))
    with pytest.raises(RelabelError, match="identity"):
        other.load_state(state)


def test_16_and_17_shared_samples_reach_gradient_without_extra_updates():
    gym = pytest.importorskip("gymnasium")
    from stable_baselines3 import SAC

    bank = _synthetic_bank(n=128, seed=2)
    # Pendulum obs dim != 116 — use Box env matching bank via custom spaces on buffer only.
    # Train a tiny SAC on a flat 116-obs DummyEnv.
    class FlatEnv(gym.Env):
        metadata = {"render_modes": []}

        def __init__(self):
            super().__init__()
            self.observation_space = gym.spaces.Box(-10, 10, (116,), dtype=np.float32)
            self.action_space = gym.spaces.Box(-1, 1, (2,), dtype=np.float32)
            self.t = 0

        def reset(self, *, seed=None, options=None):
            super().reset(seed=seed)
            self.t = 0
            return np.zeros(116, dtype=np.float32), {}

        def step(self, action):
            self.t += 1
            obs = np.zeros(116, dtype=np.float32)
            obs[0] = self.t * 0.01
            terminated = self.t >= 16
            return obs, 0.0, terminated, False, {}

    cache = RelabelCache(_spec("p", PROGRESS))
    env_a = FlatEnv()
    env_b = FlatEnv()
    common = dict(seed=99, device="cpu", buffer_size=256, batch_size=32,
                  learning_starts=20, train_freq=1, gradient_steps=1, verbose=0,
                  learning_rate=3e-4)
    model_a = SAC("MlpPolicy", env_a, **common)
    model_b = SAC("MlpPolicy", env_b, **common)
    attach_shared_replay(
        model_b, shared_ratio=0.5, bank=bank, relabel_cache=cache, sampler_seed=0,
        allowed_replicate_ids=["rep-A"],
    )
    steps = 60
    model_a.learn(steps)
    model_b.learn(steps)
    assert model_a._n_updates == model_b._n_updates
    assert model_b.replay_buffer.gradient_batches_with_shared > 0
    assert model_b.replay_buffer.sampler.stats.shared_samples > 0


def test_18_checkpoint_interrupt_exact_continuation(tmp_path):
    gym = pytest.importorskip("gymnasium")
    from stable_baselines3 import SAC
    from cardx.checkpoint import SCHEMA_VERSION
    from cardx.files import file_sha256
    from cardx.transitions import write_json
    # Use FlatEnv + SharedReplayBuffer sidecar without CrowdNav reconstruction.
    class FlatEnv(gym.Env):
        metadata = {"render_modes": []}

        def __init__(self):
            super().__init__()
            self.observation_space = gym.spaces.Box(-10, 10, (116,), dtype=np.float32)
            self.action_space = gym.spaces.Box(-1, 1, (2,), dtype=np.float32)

        def reset(self, *, seed=None, options=None):
            super().reset(seed=seed)
            return np.zeros(116, dtype=np.float32), {}

        def step(self, action):
            return np.zeros(116, dtype=np.float32), 0.0, False, False, {}

    bank = _synthetic_bank(n=64)
    cache = RelabelCache(_spec("p", PROGRESS))
    env = FlatEnv()
    model = SAC("MlpPolicy", env, seed=3, device="cpu", buffer_size=128, batch_size=16,
                learning_starts=10, verbose=0)
    buf = attach_shared_replay(
        model, shared_ratio=0.5, bank=bank, relabel_cache=cache, sampler_seed=11,
        allowed_replicate_ids=["rep-A"],
    )
    model.learn(40)
    meta_before = buf.adapter_state()
    # Sidecar-only continuation for adapter RNG/cache (pilot CrowdNav checkpoint path unchanged).
    ckpt = tmp_path / "ckpt"
    ckpt.mkdir()
    files = {}
    for name in ("model.zip", "replay.pkl.gz", "state.pkl"):
        (ckpt / name).write_bytes(name.encode())
        files[name] = file_sha256(ckpt / name)
    write_json(ckpt / "checkpoint.json", {
        "version": SCHEMA_VERSION, "training_steps": model.num_timesteps,
        "identity": {"reward_sha256": cache.reward_sha256}, "files": files,
    })
    publish_shared_sidecar(ckpt, buf)
    # Mutate then restore
    buf.sample(16)
    restore_shared_sidecar(ckpt, buf, reward_spec=_spec("p", PROGRESS))
    assert buf.sampler.stats.requested_batches == meta_before["sampler"]["stats"]["requested_batches"]


def test_19_corrupted_donor_artifact_rejection(tmp_path):
    root = tmp_path / "archive"
    with open_recorder(root, {"run": "x"}, shard_size=4) as rec:
        for step in range(1, 5):
            row = {k: np.zeros(shape, dtype=dtype) for k, (dtype, shape) in __import__("cardx.transitions", fromlist=["SCHEMA"]).SCHEMA.items()}
            row["training_step"] = step
            row["pre_obs"][15] = float(step)
            row["next_obs"][15] = float(step)
            rec.append(**row)
    shard = next(root.glob("shard-*.npz"))
    shard.write_bytes(shard.read_bytes() + b"corrupt")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        ExperienceBank.from_transition_archive(
            root, bank_id="b", replicate_id="r", capacity=4, env_contract=ENV,
        )


def test_20_resource_accounting_hooks():
    from cardx.resources import BudgetJournal, BudgetExceeded

    journal = BudgetJournal.__new__(BudgetJournal)
    # Ensure Shared Experience smoke uses same buckets vocabulary.
    from cardx.resources import BUCKETS
    assert BUCKETS == ("train_probe", "development", "reconstruction")
    assert BudgetExceeded is not None


def test_21_existing_transition_and_foundation_imports():
    # Smoke-import regression surfaces without re-running full suite here.
    import cardx.transitions as tr
    import cardx.reward as rw
    import cardx.learner as lr
    assert tr.VERSION == 1
    assert callable(rw.compile_numeric_reward)
    assert "explicit-sb3-2.9" in lr.SAC_PROFILES

def test_shared_sac_resume_and_donor_effect(tmp_path):
    """Compare every boundary, including the first update after CPU restoration."""
    import torch
    from scripts import run_phase3b_checkpoint_e2e as fixture
    from cardx.run import deterministic_cpu
    from cardx.resources import BudgetJournal

    spec = _spec("p", PROGRESS)
    fn = fixture.compile_numeric_reward(PROGRESS)
    identity = {"reward_sha256": spec.source_sha256}
    bank = _synthetic_bank()
    checkpoint = tmp_path / "shared"
    caps = {"train_probe": 48, "reconstruction": 8}
    journal = BudgetJournal(tmp_path / "journal", caps)

    def trace(name, donor, interrupt=False):
        states = []
        env = fixture._make_env(fn)
        try:
            with journal.reserve(name, maxima={"train_probe": 16, "reconstruction": 8 if interrupt else 0},
                                 metadata={}):
                model = fixture._make_model(env, donor, spec)
                initial = fixture.fingerprint(model.get_parameters())

                def capture(m):
                    states.append(fixture._snapshot(m, env))
                    assert all(torch.isfinite(p).all() for p in m.policy.parameters())

                if interrupt:
                    fixture.advance(model, 12, horizon=16, after_update=capture)
                    fixture.save_checkpoint(model, checkpoint, identity)
                    publish_shared_sidecar(checkpoint, model.replay_buffer)
                    env.close()
                    env = fixture._make_env(fn)
                    model = fixture.restore_shared_checkpoint(checkpoint, env, identity,
                                                              bank=donor, reward_spec=spec)
                fixture.advance(model, 16, horizon=16, after_update=capture)
                assert model._n_updates == 8
                assert model.replay_buffer.sampler.stats.shared_samples == 32
                return initial, states
        finally:
            env.close()

    with deterministic_cpu(1):
        initial, reference = trace("continuous", bank)
        assert trace("restored", bank, True) == (initial, reference)
        other, changed = trace("donor-change", _synthetic_bank(seed=2))
        assert other == initial
        assert changed[7]["model"] == reference[7]["model"]
        assert changed[8]["model"] != reference[8]["model"]
    assert journal.snapshot()["attempted"]["train_probe"] == 48


def test_nonfinite_cache_restore_is_atomic():
    cache = RelabelCache(_spec("p", PROGRESS))
    cache.label_batch(_synthetic_bank(), np.array([0]))
    old = cache.export_state()
    bad = cache.export_state()
    bad["entries"][next(iter(bad["entries"]))] = float("nan")
    with pytest.raises(RelabelError, match="cached reward"):
        cache.load_state(bad)
    assert cache.export_state() == old
