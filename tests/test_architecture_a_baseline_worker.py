"""Standalone checkpoint I/O and budget tests with synthetic steps and updates."""

from types import SimpleNamespace

import gymnasium as gym
import numpy as np
import pytest
import torch
from stable_baselines3 import SAC

from cardx import checkpoint, run
from cardx.event_reward import build_canonical_events
from cardx.h4.handwritten import HANDWRITTEN_MODE
from cardx.recording import checkpoint_link
from cardx.resources import BudgetExceeded, BudgetJournal, account_reset, account_step
from cardx.transitions import iter_shards, read_json, write_json
from cardx.integrated.baseline_design import design


class SyntheticEnvironment(gym.Env):
    environment_profile = "H10"
    scenario_seed = None

    def __init__(self, phase, seed, reward, *, environment_profile):
        self.action_space = gym.spaces.Box(-1., 1., (2,), dtype=np.float32)
        self.observation_space = gym.spaces.Box(-10., 10., (116,), dtype=np.float32)
        robot = SimpleNamespace(px=0., py=0., vx=0., vy=0., radius=.3)
        human = SimpleNamespace(px=4., py=4., radius=.3)
        sim = SimpleNamespace(thisSeed=seed, phase=phase, case_counter={phase: 0}, robot=robot, humans=[human])
        self.env = SimpleNamespace(sim=sim, action_space=self.action_space, observation_space=self.observation_space)
        self.reward = reward
        self.reconstructing = False
        self.reset_observer = self.step_observer = None

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        account_reset("train")
        sim = self.env.sim
        self.start_case = sim.case_counter["train"]
        sim.rand_seed = sim.thisSeed + self.start_case
        sim.case_counter["train"] += 1
        sim.robot.px = 0.
        self.prefix, self.prefix_numpy_rng = [], []
        self.previous_obs = np.zeros(116, dtype=np.float32)
        self.previous_obs[4:8] = [2., 0., .3, 1.]
        if self.reset_observer:
            self.reset_observer(self, self.previous_obs)
        return self.previous_obs.copy(), {}

    def step(self, action):
        account_step("reconstruction" if self.reconstructing else "train_probe")
        self.prefix.append(action.copy())
        self.prefix_numpy_rng.append(np.random.get_state())
        nxt = self.previous_obs.copy()
        nxt[0] += .125
        self.env.sim.robot.px = float(nxt[0])
        info = dict(ground_truth_reward=-.25, success=False, timeout=False, collided=False)
        events = build_canonical_events(info, minimum_clearance=1., done=False)
        value = (self.reward.evaluate_scalar(self.previous_obs, action, nxt, events)
                 if self.reward is not None else info["ground_truth_reward"])
        result = (nxt, value, False, False, info)
        self.previous_obs = nxt
        if self.step_observer:
            self.step_observer(self, action, result)
        return result


def small_config(path):
    cfg = design([5])["body"]["blocks"]["5"]["configuration"]
    write_json(path, dict(cfg, steps=4, checkpoint_every=2, shard_size=2))
    return path


def test_fixed_reward_binding_and_default_offline_denial(tmp_path, monkeypatch):
    config = small_config(tmp_path / "config.json")
    root = tmp_path / "run"
    reward, checksum, kind, meta = run._resolve_reward(None, HANDWRITTEN_MODE, None)
    assert reward.identity == design([5])["body"]["arms"]["handwritten"]["identity"] == meta
    assert checksum == meta["composer_sha256"] and kind == HANDWRITTEN_MODE
    with pytest.raises(ValueError, match="does not accept"):
        run._resolve_reward("replacement", HANDWRITTEN_MODE, None)
    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "offline")
    with pytest.raises(PermissionError, match="Offline authorization"):
        run.train(root, config_file=config, reward_mode=kind)
    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "legacy")
    with pytest.raises(PermissionError, match="resource reservation"):
        run.train(root, config_file=config, reward_mode=kind)
    assert not root.exists()


def test_handwritten_worker_resumes_and_accounts_for_failed_reconstruction(tmp_path, monkeypatch):
    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "reserved")
    monkeypatch.setattr(run, "PilotEnvironment", SyntheticEnvironment)
    monkeypatch.setattr(checkpoint, "PilotEnvironment", SyntheticEnvironment)
    monkeypatch.setattr(checkpoint, "simulator_fingerprint", lambda env: checkpoint.fingerprint(env.previous_obs))
    monkeypatch.setattr(run, "make_sac", lambda env, cfg: SAC(
        "MlpPolicy", env, seed=cfg.seed, device="cpu", buffer_size=16, learning_starts=1,
        policy_kwargs={"net_arch": [8]},
    ))

    def synthetic_update(model, *, batch_size, gradient_steps):
        param = next(iter(model.actor.parameters()))
        slot = model.actor.optimizer.state[param]
        if model.num_timesteps == 2:
            slot.update(step=torch.tensor(7.), exp_avg=torch.full_like(param, .25),
                        exp_avg_sq=torch.full_like(param, .5))
        else:
            assert slot["step"].item() == 7.
            assert torch.all(slot["exp_avg"] == .25)
        model._n_updates += gradient_steps

    monkeypatch.setattr(SAC, "train", synthetic_update)
    config = small_config(tmp_path / "config.json")
    root = tmp_path / "run"
    journal = BudgetJournal(tmp_path / "ledger", {"train_probe": 4, "reconstruction": 3})
    with journal.reserve("start", maxima={"train_probe": 2}, metadata={}, durable_progress=True):
        first = run.train(root, config_file=config, reward_mode=HANDWRITTEN_MODE, until=2)
    first_path, first_cursor = checkpoint_link(root)
    assert first["optimizer_updates"] == 1 and first_cursor["step"] == 2
    assert read_json(first_path / "checkpoint.json")["identity"]["reward_sha256"] == (
        read_json(root / "reward_event_aware.json")["composer_sha256"]
    )
    with pytest.raises(BudgetExceeded, match="reconstruction"):
        with journal.reserve("limited", maxima={"train_probe": 2, "reconstruction": 1}, metadata={},
                             durable_progress=True):
            run.train(root, resume=True, until=4)
    assert checkpoint_link(root) == (first_path, first_cursor)
    with journal.reserve("resume", maxima={"train_probe": 2, "reconstruction": 2}, metadata={},
                         durable_progress=True):
        second = run.train(root, resume=True, until=4)
    assert (second["start_step"], second["end_step"], second["optimizer_updates"]) == (2, 4, 2)
    state = BudgetJournal(journal.root, journal.limits, create=False).snapshot()
    assert state["attempted"] == dict(train_probe=4, development=0, reconstruction=3)
    assert state["committed"] == dict(train_probe=4, development=0, reconstruction=0)
    assert [row["updates_started"] for row in state["settlements"].values()] == [1, 0, 2]
    assert [row["updates_completed"] for row in state["settlements"].values()] == [1, 0, 2]
    assert state["settlements"]["limited"]["status"] == "BudgetExceeded"
    assert state["settlements"]["resume"]["restore_seconds"] > 0
    actual = [data for _, data in iter_shards(root / "transitions")]
    assert np.concatenate([data["training_step"] for data in actual]).tolist() == [1, 2, 3, 4]
    assert np.concatenate([data["sac_reward"] for data in actual]).tolist() == [.125] * 4
    assert np.concatenate([data["simulator_reward"] for data in actual]).tolist() == [-.25] * 4
    with pytest.raises(ValueError, match="already reserved"):
        with journal.reserve("resume", maxima={}, metadata={}):
            pytest.fail("A settled attempt cannot be charged again")

    stored = read_json(root / "run.json")
    stored["reward_meta"]["spec_sha256"] = "changed"
    write_json(root / "run.json", stored)
    with pytest.raises(ValueError, match="Stored A7 handwritten reward identity differs"):
        run._settings(root)
