"""Synthetic verification. No CrowdNav reset, step, or learner update."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import gymnasium as gym
import numpy as np
import pytest
import torch
from stable_baselines3 import SAC
from stable_baselines3.common.buffers import ReplayBuffer
from stable_baselines3.sac import sac

from cardx import recording
from cardx.checkpoint import SCHEMA_VERSION
from cardx.event_reward import build_canonical_events, compose_total_reward
from cardx.experience import checkpoint_ext as shared
from cardx.experience.sb3_adapter import SharedReplayBuffer
from cardx.files import file_sha256
from cardx.transitions import SCHEMA, open_recorder, write_json


ROOT = Path(__file__).resolve().parents[2]
AUDIT = Path(__file__).resolve().parent


def _scout():
    spec = importlib.util.spec_from_file_location(
        "audit_scout", AUDIT / "isolated/scripts/run_rq2_300k_scout.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_scout_rejects_missing_canonical_approval_before_preflight(tmp_path, monkeypatch):
    module = _scout()
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "OUT", tmp_path / "out")
    monkeypatch.setattr(module, "EVIDENCE", tmp_path / "out/evidence")
    monkeypatch.setattr(module, "preflight", lambda: pytest.fail("Unauthorized preflight reached"))
    with pytest.raises(RuntimeError, match="authorization"):
        module.main()
    assert not module.OUT.exists()


def test_scout_requires_explicit_canonical_authorization(tmp_path, monkeypatch):
    module = _scout()
    monkeypatch.setattr(module, "ROOT", tmp_path)
    state = tmp_path / "research/master_plan/PROJECT_STATE.json"
    state.parent.mkdir(parents=True)
    for status in ("NOT_AUTHORIZED", "INCOMPLETE_NO_GO_NO_CHECKPOINT"):
        write_json(state, {"acceptance": {"rq2_300k_scout": status}})
        with pytest.raises(RuntimeError, match="authorization"):
            module.require_authorization()
    write_json(state, {"acceptance": {"rq2_300k_scout": "AUTHORIZED"}})
    module.require_authorization()


def test_scout_identity_uses_effective_torch_settings(tmp_path, monkeypatch):
    module = _scout()
    monkeypatch.setattr(module, "OUT", tmp_path / "out")
    monkeypatch.setattr(module, "EVIDENCE", tmp_path / "out/evidence")
    monkeypatch.setattr(module, "RUN", tmp_path / "run")
    monkeypatch.setattr(module, "CONFIG_PATH", ROOT / "configs/rq2-300k.json")
    monkeypatch.setattr(module, "require_authorization", lambda: None, raising=False)
    monkeypatch.setattr(module, "preflight", lambda: {})
    original = module._reward_and_identity
    observed = []

    def observe(*args, **kwargs):
        result = original(*args, **kwargs)
        observed.append(result[1]["runtime"])
        return result

    class BeforeReservation(BaseException):
        pass

    def stop(*args, **kwargs):
        raise BeforeReservation

    monkeypatch.setattr(module, "_reward_and_identity", observe)
    monkeypatch.setattr(module, "BudgetJournal", stop)
    with pytest.raises(BeforeReservation):
        module.main()
    assert observed[0]["threads"] == 1
    assert observed[0]["deterministic_algorithms"] is True


def _bundle(path, step, buffer):
    path.mkdir()
    files = {}
    for name in ("model.zip", "replay.pkl.gz", "state.pkl"):
        (path / name).write_text(f"{step}:{name}")
        files[name] = file_sha256(path / name)
    write_json(path / "checkpoint.json", {
        "version": SCHEMA_VERSION, "identity": {"reward_sha256": "reward"},
        "training_steps": step, "files": files,
    })
    shared.publish_shared_sidecar(path, buffer)
    return path


def test_shared_completeness_rejects_corruption_and_bundle_swap(tmp_path):
    cache = SimpleNamespace(reward_sha256="reward", spec=SimpleNamespace(reward_abi="numeric_flat_v1"))
    buffer = SimpleNamespace(
        _bank_content_digest="donor", shared_ratio=0.5, relabel_cache=cache,
        adapter_state=lambda: {"reward": {"reward_sha256": "reward"}, "sampler": {"step": 1}},
    )
    second = _bundle(tmp_path / "second", 2, buffer)
    first = _bundle(tmp_path / "first", 1, buffer)
    assert shared.shared_checkpoint_is_complete(first)
    files = (shared.SIDECAR_NAME, shared.SIDECAR_NAME + ".sha256", shared.COMPLETE_NAME)
    for name in files:
        (second / name).write_bytes((first / name).read_bytes())
    assert not shared.shared_checkpoint_is_complete(second)
    sidecar = first / shared.SIDECAR_NAME
    sidecar.write_bytes(sidecar.read_bytes() + b"corrupt")
    assert not shared.shared_checkpoint_is_complete(first)


def test_shared_recovery_keeps_previous_link_and_promotes_only_bound_cursor(tmp_path, monkeypatch):
    identity = {"reward_sha256": "reward"}
    cache = SimpleNamespace(reward_sha256="reward", spec=SimpleNamespace(reward_abi="numeric_flat_v1"))
    adapter = SimpleNamespace(
        _bank_content_digest="donor", shared_ratio=0.5, relabel_cache=cache,
        adapter_state=lambda: {"reward": {"reward_sha256": "reward"}},
    )
    row = {name: np.zeros(shape, dtype=dtype) for name, (dtype, shape) in SCHEMA.items()}

    def base_checkpoint(model, path, identity):
        path.mkdir(parents=True)
        files = {}
        for name in ("model.zip", "replay.pkl.gz", "state.pkl"):
            (path / name).write_bytes(name.encode())
            files[name] = file_sha256(path / name)
        manifest = {"version": SCHEMA_VERSION, "identity": identity, "files": files,
                    "training_steps": model.num_timesteps}
        write_json(path / "checkpoint.json", manifest)
        return manifest

    monkeypatch.setattr(recording, "save_checkpoint", base_checkpoint)
    monkeypatch.setattr(recording, "_shared_buffer", lambda model: adapter)
    with open_recorder(tmp_path / "transitions", identity, shard_size=1) as recorder:
        recorder.append(**{**row, "training_step": 1})
        first = recording.publish_checkpoint(SimpleNamespace(num_timesteps=1), tmp_path, identity, recorder)
        recorder.append(**{**row, "training_step": 2})
        with monkeypatch.context() as broken:
            broken.setattr(recording, "_link", lambda *args: pytest.fail("Simulated interruption before link"))
            with pytest.raises(pytest.fail.Exception):
                recording.publish_checkpoint(SimpleNamespace(num_timesteps=2), tmp_path, identity, recorder)
    second = next(p for p in (tmp_path / "checkpoints").iterdir() if p != first)
    sidecar = second / shared.SIDECAR_NAME
    valid = sidecar.read_bytes()
    sidecar.write_bytes(valid + b"bad")
    with pytest.raises(ValueError, match="digest"):
        recording.recover_checkpoint_publication(tmp_path, identity)
    assert recording.checkpoint_link(tmp_path)[0] == first
    sidecar.write_bytes(valid)
    assert recording.recover_checkpoint_publication(tmp_path, identity) == "promoted_verified_bundle"
    assert recording.checkpoint_link(tmp_path)[0] == second
    assert recording.recover_checkpoint_publication(tmp_path, identity) is None


class _NeverStepped(gym.Env):
    observation_space = gym.spaces.Box(-10, 10, (6,), dtype=np.float32)
    action_space = gym.spaces.Box(-1, 1, (2,), dtype=np.float32)

    def reset(self, *, seed=None, options=None):
        pytest.fail("The target probe must not reset an environment")

    def step(self, action):
        pytest.fail("The target probe must not step an environment")


def test_zero_sharing_matches_ordinary_replay_on_identical_rows():
    args = (3, _NeverStepped.observation_space, _NeverStepped.action_space)
    ordinary = ReplayBuffer(*args, device="cpu")
    shared_zero = SharedReplayBuffer(*args, device="cpu", shared_ratio=0)
    for i in range(3):
        pre = np.full((1, 6), i, dtype=np.float32)
        action = np.full((1, 2), i / 3, dtype=np.float32)
        for buffer in (ordinary, shared_zero):
            buffer.add(pre, pre + 1, action, np.array([i]), np.array([i > 0]),
                       [{"TimeLimit.truncated": i == 2}])
    state = np.random.get_state()
    try:
        expected = ordinary.sample(32)
        np.random.set_state(state)
        actual = shared_zero.sample(32)
        for want, got in zip(expected, actual):
            if want is None:
                assert got is None
            else:
                assert torch.equal(want, got)
    finally:
        np.random.set_state(state)


@pytest.mark.parametrize(("terminated", "expected"), [(False, -15.05), (True, -20.0)])
def test_installed_sac_critic_target_before_any_update(monkeypatch, terminated, expected):
    model = SAC("MlpPolicy", _NeverStepped(), gamma=.99, ent_coef=0.0, device="cpu",
                buffer_size=2, policy_kwargs={"net_arch": [4]})
    model._logger = SimpleNamespace(record=lambda *args: None)
    pre = np.zeros((1, 6), dtype=np.float32)
    successor = np.ones_like(pre)
    action = np.zeros((1, 2), dtype=np.float32)
    events = build_canonical_events(
        {"timeout": True, "collided": terminated}, minimum_clearance=-0.05, done=True,
    )
    reward, _ = compose_total_reward(pre[0], action[0], successor[0], events)
    model._last_obs = pre
    model._store_transition(model.replay_buffer, action, pre, np.array([reward]),
                            np.array([True]), [{
                                "TimeLimit.truncated": events.truncated,
                                "terminal_observation": successor[0],
                            }])
    batch = model.replay_buffer.sample(1)
    assert batch.dones.item() == int(terminated)
    np.testing.assert_array_equal(batch.next_observations.numpy(), successor)

    def q_values(obs, _action):
        np.testing.assert_array_equal(obs.numpy(), successor)
        return torch.full((1, 1), 5.0), torch.full((1, 1), 6.0)

    class TargetCaptured(Exception):
        pass

    def capture(_value, target):
        assert target.item() == pytest.approx(expected, abs=1e-6)
        raise TargetCaptured

    monkeypatch.setattr(model.critic_target, "forward", q_values)
    monkeypatch.setattr(sac.F, "mse_loss", capture)
    for optimizer in (model.actor.optimizer, model.critic.optimizer):
        monkeypatch.setattr(optimizer, "step", lambda: pytest.fail("Optimizer update reached"))
    with pytest.raises(TargetCaptured):
        model.train(gradient_steps=1, batch_size=1)
    assert model._n_updates == 0
