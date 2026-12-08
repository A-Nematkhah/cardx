import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from stable_baselines3.common.vec_env import DummyVecEnv
from stable_baselines3 import SAC
from cardx import recording
from cardx.checkpoint import PilotEnvironment, SCHEMA_VERSION
from cardx.files import file_sha256
from cardx.resources import BudgetExceeded, BudgetJournal, account_step
from cardx.scenarios import CASE_SIZES, PanelRegistry, Reservation
from cardx.transitions import SCHEMA, open_recorder, write_json


def _child(case, root, *, expected):
    paths = [str(Path(__file__).parents[1] / "src")]
    expression = ("import runpy,sys; sys.path[:0]=%r; "
                  "runpy.run_path(%r)['_fault_process'](sys.argv[1],sys.argv[2])"
                  % (paths, __file__))
    result = subprocess.run([sys.executable, "-I", "-B", "-c", expression, case, str(root)], check=False)
    assert result.returncode == expected


def _dummy_bundle(model, path, identity):
    path.mkdir(parents=True)
    files = {}
    for name in ("model.zip", "replay.pkl.gz", "state.pkl"):
        (path / name).write_text(name)
        files[name] = file_sha256(path / name)
    manifest = {"version": SCHEMA_VERSION, "identity": identity, "files": files,
                "training_steps": model.num_timesteps, "updates": 0}
    write_json(path / "checkpoint.json", manifest)
    return manifest


def _publish_fake(root, fail):
    identity = {"fixture": 1}
    recording.save_checkpoint = _dummy_bundle
    row = {k: np.zeros(shape, dtype=kind) for k, (kind, shape) in SCHEMA.items()}
    with open_recorder(root / "transitions", identity, shard_size=1) as recorder:
        recorder.append(**{**row, "training_step": 1})
        recording.publish_checkpoint(SimpleNamespace(num_timesteps=1), root, identity, recorder)
        recorder.append(**{**row, "training_step": 2})
        if fail == "before_bundle":
            recording.save_checkpoint = lambda *_: os._exit(87)
        else:
            real_link = recording._link

            def interrupt(*args):
                if fail == "after_link":
                    real_link(*args)
                os._exit(87)
            recording._link = interrupt
        recording.publish_checkpoint(SimpleNamespace(num_timesteps=2), root, identity, recorder)


def _fault_process(case, path):
    root = Path(path)
    if case == "budget":
        journal = BudgetJournal(root, {"train_probe": 2})
        try:
            with journal.reserve("failed", maxima={"train_probe": 1}, metadata={}):
                account_step("train_probe")
                account_step("train_probe")
        except BudgetExceeded:
            assert journal.snapshot()["attempted"]["train_probe"] == 1
        with journal.reserve("killed", maxima={"train_probe": 1}, metadata={}):
            os._exit(87)
    if case in {"before_receipt", "after_receipt"}:
        from cardx.run import _receipt
        from time import perf_counter, process_time
        journal = BudgetJournal(root, {"train_probe": 3})
        with journal.reserve("killed", maxima={"train_probe": 3}, metadata={"synthetic": True}):
            account_step("train_probe")
            if case == "after_receipt":
                _receipt(root, "training", {"environment_steps": 1}, (perf_counter(), process_time()))
            os._exit(87)
    _publish_fake(root, case)


@pytest.mark.parametrize(("case", "outcome", "step"), [
    ("before_bundle", "unpublished_bundle_retained_for_diagnostics", 1),
    ("after_bundle", "promoted_verified_bundle", 2),
    ("after_link", "already_linked", 2),
])
def test_process_death_checkpoint_publication(tmp_path, case, outcome, step):
    _child(case, tmp_path, expected=87)
    assert recording.recover_checkpoint_publication(tmp_path, {"fixture": 1}) == outcome
    assert recording.checkpoint_link(tmp_path)[1]["step"] == step
    assert recording.recover_checkpoint_publication(tmp_path, {"fixture": 1}) is None


def test_corrupt_pending_checkpoint_fails_closed(tmp_path):
    _child("after_bundle", tmp_path, expected=87)
    from cardx.transitions import read_json
    pending = read_json(tmp_path / "checkpoint_pending.json")
    (tmp_path / pending["path"] / "model.zip").write_text("corrupt")
    with pytest.raises(ValueError, match="corrupt"):
        recording.recover_checkpoint_publication(tmp_path, {"fixture": 1})
    assert recording.checkpoint_link(tmp_path)[1]["step"] == 1


def test_unknown_budget_remains_charged(tmp_path):
    _child("budget", tmp_path, expected=87)
    state = BudgetJournal(tmp_path, {"train_probe": 2}).snapshot()
    assert state["attempted"]["train_probe"] == 1
    assert state["unknown_reserved"]["killed"]["train_probe"] == 1
    assert state["remaining"]["train_probe"] == 0


@pytest.mark.parametrize("case", ["before_receipt", "after_receipt"])
def test_receipt_survives_process_exit_without_releasing_unknown_budget(tmp_path, case):
    _child(case, tmp_path, expected=87)
    ledger = BudgetJournal(tmp_path, {"train_probe": 3}).snapshot()
    assert ledger["unknown_reserved"]["killed"]["train_probe"] == 3
    assert ledger["remaining"]["train_probe"] == 0
    receipts = list((tmp_path / "resources").glob("*.json"))
    assert len(receipts) == (case == "after_receipt")
    if receipts:
        from cardx.transitions import read_json
        assert read_json(receipts[0])["environment_steps"] == 1


def test_panel_registry_denies_roles_wrap_and_overlap():
    val = lambda seed, start=0, count=1: Reservation("val", seed, start, count, CASE_SIZES["val"])
    registry = PanelRegistry({"development": [val(950000), val(960000)]})
    registry.authorize("development", 960000, 0, 1)
    with pytest.raises(PermissionError):
        registry.authorize("final", 960000, 0, 1)
    with pytest.raises(PermissionError):
        PanelRegistry({"final": [val(950000)]})
    with pytest.raises(ValueError, match="wrapping"):
        PanelRegistry({"development": [val(950000, 99, 2)]})
    with pytest.raises(ValueError, match="overlap"):
        PanelRegistry({"development": [val(950000)], "calibration": [val(950000)]})
    with pytest.raises(ValueError, match="Overlapping"):
        PanelRegistry({"development": [val(950000, 0, 2), val(950001)]})


def test_panel_registry_rejects_cross_role_state_or_observation_reuse():
    train = Reservation("train", 1, 0, 3, CASE_SIZES["train"])
    dev = Reservation("val", 950000, 0, 2, CASE_SIZES["val"])
    registry = PanelRegistry({"train": [train], "development": [dev]})
    sim = SimpleNamespace(phase="train", thisSeed=1)
    env = SimpleNamespace(env=SimpleNamespace(sim=sim))
    train_identity = {"scenario_case": 0, "effective_seed": 2001,
                      "initial_state_sha256": "t-state", "initial_observation_sha256": "t-observation"}
    registry.observe("train", env, None, identities=train_identity)
    sim.phase, sim.thisSeed = "val", 950000
    with pytest.raises(ValueError, match="overlaps roles"):
        registry.observe("development", env, None, identities={**train_identity, "effective_seed": 950000,
                                                               "initial_observation_sha256": "d-observation"})
    with pytest.raises(ValueError, match="overlaps roles"):
        registry.observe("development", env, None, identities={**train_identity, "effective_seed": 950000,
                                                               "initial_state_sha256": "d-state"})


def test_native_timeout_precedence_and_post_step_event():
    env = PilotEnvironment("train", 17)
    try:
        env.observe_events = True
        env.reset()
        sim = env.env.sim
        sim.global_time = sim.time_limit - 1
        sim.robot.gx, sim.robot.gy = sim.robot.px, sim.robot.py
        sim.humans[0].px, sim.humans[0].py = sim.robot.px + .01, sim.robot.py
        _, reward, terminated, truncated, info = env.step(np.array([1., 1.], np.float32))
        assert reward == 0 and not terminated and truncated
        event = info["cardx_event_v1"]
        assert event["timeout_with_pre_overlap"] and event["timeout_with_pre_goal"]
        assert not event["native_collision"] and not event["goal"] and event["post_overlap"] == event["unsafe_event"]
        assert np.linalg.norm([sim.robot.vx, sim.robot.vy]) == pytest.approx(1)
    finally:
        env.close()


def test_terminal_observation_bootstraps_timeout_not_terminal():
    env = PilotEnvironment("train", 17)
    env.env.max_episode_steps = 1
    vector = DummyVecEnv([lambda: env])
    try:
        model = SAC("MlpPolicy", vector, device="cpu", buffer_size=2, seed=17)
        model._last_obs = vector.reset()
        action = np.array([[1., 1.]], np.float32)
        obs, reward, done, info = vector.step(action)
        assert done[0] and info[0]["TimeLimit.truncated"]
        successor = info[0]["terminal_observation"]
        assert not np.array_equal(successor, obs[0])
        model._store_transition(model.replay_buffer, action, obs, reward, done, info)
        batch = model.replay_buffer._get_samples(np.array([0]))
        np.testing.assert_array_equal(batch.next_observations.numpy()[0], successor)
        assert batch.dones.item() == 0
        model.replay_buffer.timeouts[0] = 0
        assert model.replay_buffer._get_samples(np.array([0])).dones.item() == 1
    finally:
        vector.close()
