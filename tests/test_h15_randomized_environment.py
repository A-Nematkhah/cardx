import json

import numpy as np
import pytest
from stable_baselines3 import SAC

from cardx.checkpoint import advance, restore_checkpoint, simulator_fingerprint
from cardx.config import Config
from cardx.environment import SACEnvironment
from cardx.environment_profile import H10, H15, environment_contract
from cardx.experience.bank import BankIngestError, ExperienceBank
from cardx.experience.checkpoint_ext import restore_shared_checkpoint
from cardx.experience.relabel import RelabelCache, h4_modular_reward_spec
from cardx.experience.sb3_adapter import attach_shared_replay
from cardx.h4.contracts import parse_modular_spec
from cardx.h4.integration import ModularEventAwareReward
from cardx.integrated.xai_generation import request_body
from cardx.recording import TrainingObserver, publish_checkpoint
from cardx.run import deterministic_cpu
from cardx.checkpoint import PilotEnvironment
from cardx.transitions import open_recorder


def new_env(seed=400, *, pilot=False, reward=None, phase="train"):
    cls = PilotEnvironment if pilot else SACEnvironment
    return cls(phase, seed, reward, environment_profile=H15)


def initial_state(seed):
    env = new_env(seed, pilot=True)
    obs, _ = env.reset()
    sim = env.env.sim
    humans = np.array([(h.px, h.py, h.gx, h.gy, h.radius, h.v_pref) for h in sim.humans])
    assert obs.shape == (116,) and env.action_space.shape == (2,)
    assert env.env.max_episode_steps == 200
    assert humans.shape == (15, 6)
    assert np.abs(humans[:, :4]).max() <= 6.0
    assert np.all((0.3 <= humans[:, 4]) & (humans[:, 4] <= 0.5))
    assert np.all((0.5 <= humans[:, 5]) & (humans[:, 5] <= 1.5))
    assert sim.arena_size == 6 and sim.robot.sensor_range == 5
    assert sim.robot.v_pref == 1 and not sim.robot.visible
    assert all(h.policy.name == "ORCA" for h in sim.humans)
    assert sim.random_goal_changing and sim.goal_change_chance == 0.5
    env.close()
    return obs, humans


def test_h15_traits_geometry_and_seed_identity():
    a, traits_a = initial_state(400)
    repeat, traits_repeat = initial_state(400)
    b, traits_b = initial_state(401)
    np.testing.assert_array_equal(a, repeat)
    np.testing.assert_array_equal(traits_a, traits_repeat)
    assert not np.array_equal(a, b)
    assert not np.array_equal(traits_a, traits_b)


def test_mid_episode_goal_change_and_motion_bounds():
    env = new_env()
    obs, _ = env.reset()
    sim = env.env.sim
    before_switch = None
    for i in range(20):
        if i == 19:
            before_switch = [(h.gx, h.gy) for h in sim.humans]
        obs, _, terminated, truncated, _ = env.step([0, 0])
        assert not terminated and not truncated
        assert len(sim.humans) == 15
        for human in sim.humans:
            assert max(abs(human.px), abs(human.py), abs(human.gx), abs(human.gy)) <= 6.0 + 1e-8
            assert np.hypot(human.vx, human.vy) <= human.v_pref + 1e-6
    assert sim.global_time == 5.0
    assert before_switch != [(h.gx, h.gy) for h in sim.humans]
    sim.robot.px, sim.robot.py = 5.99, 5.99
    obs, *_ = env.step([1, 1])
    assert np.max(obs[:2]) <= 6.0
    assert np.linalg.norm(obs[2:4]) <= 1.0 + 1e-6


def test_orca_responds_to_humans_and_ignores_robot():
    env = new_env()
    env.reset()
    sim = env.env.sim
    ego, neighbor, *others = sim.humans
    ego.set(-1, 0, 4, 0, 0, 0, 0)
    neighbor.set(0, 0, -4, 0, 0, 0, 0)
    for i, person in enumerate(others):
        x, y = 3 + i % 4 * 0.5, 3 + i // 4 * 0.5
        person.set(x, y, x + 0.1, y + 0.1, 0, 0, 0)
    sim.robot.px, sim.robot.py = 0, 0
    with_neighbor = sim.get_human_actions()[0]
    sim.robot.px, sim.robot.py = 5, -5
    assert sim.get_human_actions()[0] == with_neighbor
    neighbor.px, neighbor.py = 0, 5
    without_neighbor = sim.get_human_actions()[0]
    assert without_neighbor.vx > with_neighbor.vx


def test_visibility_masks_entire_policy_observation_and_keeps_h10_legacy():
    from cardx.observation import flatten_observation

    env = new_env()
    env.reset()
    sim = env.env.sim
    sim.robot.px = sim.robot.py = 0
    for human in sim.humans:
        human.px, human.py = 5.125, 0
    nearest = sim.humans[0]
    nearest.px = 5.0
    shown = flatten_observation(sim, visible_only=True)
    assert shown[15] == 1
    assert shown[16] == 5 and not shown[21:].any()
    assert shown[13] == shown[14] == 15
    sim.humans[1].vx = 999
    sim.humans[1].py = 2
    np.testing.assert_array_equal(shown, flatten_observation(sim, visible_only=True))
    nearest.px = 5.001
    masked = flatten_observation(sim, visible_only=True)
    assert masked[15] == 0 and not masked[16:].any() and masked[7] == 15

    h10 = SACEnvironment("train", 400)
    obs, _ = h10.reset()
    assert len(h10.env.sim.humans) == 10 and obs.shape == (116,)
    assert np.count_nonzero(obs[20::5]) == 10
    assert Config(1, 2, 1, 1, 1, 1, 1).fields().get("environment_profile") is None


@pytest.mark.parametrize("phase", ["train", "val"])
def test_collision_and_success_use_original_protected_events(phase):
    spec = parse_modular_spec({"schema_version": "h4_modular_v1", "components": [
        {"component": "clearance_normalized@1", "params": {"margin_m": 0.5}, "weight": 1.0}
    ]})
    env = new_env(phase=phase, reward=ModularEventAwareReward(spec))
    env.reset()
    sim = env.env.sim
    sim.robot.gx, sim.robot.gy = sim.robot.px, sim.robot.py
    assert env.step([0, 0])[1:4] == (10.0, True, False)
    env.reset()
    sim.humans[0].px, sim.humans[0].py = sim.robot.px, sim.robot.py
    sim.robot.gx, sim.robot.gy = sim.robot.px, sim.robot.py
    obs, reward, terminated, truncated, info = env.step([0, 0])
    assert reward == -20 and terminated and not truncated
    assert info["cardx_canonical_events_v1"]["unsafe_event"]


def test_training_archive_reward_relabel_and_checkpoint_reconstruction(tmp_path):
    spec_json = json.dumps({"schema_version": "h4_modular_v1", "components": [
        {"component": "clearance_normalized@1", "params": {"margin_m": 0.5}, "weight": 1.0}
    ]})
    spec = h4_modular_reward_spec(spec_json)
    reward = ModularEventAwareReward(parse_modular_spec(spec_json))
    contract = environment_contract(H15)
    identity = {"environment_contract": contract, "reward_sha256": spec.source_sha256}
    archive = tmp_path / "donor" / "transitions"
    with deterministic_cpu(1):
        env = new_env(pilot=True, reward=reward)
        model = SAC("MlpPolicy", env, buffer_size=64, learning_starts=100, seed=7, device="cpu")
        with open_recorder(archive, identity, shard_size=4) as recorder:
            observer = TrainingObserver(recorder)
            env.reset_observer, env.step_observer = observer.reset, observer.step
            advance(model, 4, horizon=12)
        options = dict(bank_id="h15-fixture", replicate_id="h15-fixture", capacity=4, ingestion_policy="complete")
        with pytest.raises(BankIngestError, match="environment identity"):
            ExperienceBank.from_transition_archive(archive, env_contract=environment_contract(H10), **options)
        bank = ExperienceBank.from_transition_archive(archive, env_contract=contract, **options)
        indices = np.arange(4, dtype=np.int64)
        cache = RelabelCache(spec)
        np.testing.assert_allclose(cache.label_batch(bank, indices), model.replay_buffer.rewards[:4, 0])

        runner = new_env(401, pilot=True, reward=reward)
        recipient = SAC("MlpPolicy", runner, buffer_size=64, learning_starts=100, seed=8, device="cpu")
        attach_shared_replay(recipient, shared_ratio=0.5, bank=bank, relabel_cache=cache, sampler_seed=401,
                             env_contract=contract, consumer_replicate_id="h15-test-recipient",
                             allowed_replicate_ids=["h15-fixture"], scientific=True)
        output = tmp_path / "recipient"
        with open_recorder(output / "transitions", identity, shard_size=4) as recorder:
            observer = TrainingObserver(recorder)
            runner.reset_observer, runner.step_observer = observer.reset, observer.step
            advance(recipient, 4, horizon=12)
            checkpoint = publish_checkpoint(recipient, output, identity, recorder)
        assert model._n_updates == recipient._n_updates == 0
        wrong_env = PilotEnvironment("train", 401, reward)
        with pytest.raises(ValueError, match="restoration environment"):
            restore_checkpoint(checkpoint, wrong_env, identity)
        restored_env = new_env(401, pilot=True, reward=reward)
        restored = restore_shared_checkpoint(checkpoint, restored_env, identity, bank=bank, reward_spec=spec)
        assert simulator_fingerprint(restored_env) == simulator_fingerprint(runner)
        assert restored.replay_buffer.env_contract == contract
        np.testing.assert_array_equal(restored._last_obs, recipient._last_obs)


def test_h15_llm_description_and_donor_pin_fail_closed(tmp_path):
    from cardx.h2.source import bind_campaign_donor
    from cardx.integrated.xai_campaign import seed_registry
    from cardx.integrated.xai_generation import seal_live_grant

    prompt = request_body(1, None, environment_profile=H15)["messages"][0]["content"]
    description = json.loads(prompt.rsplit("\n", 1)[1])["environment"]
    assert description["human_count"] == 15
    assert description["contract"] == environment_contract(H15)
    assert 5 == description["robot_sensing_range_m"]
    assert "environment" not in json.loads(request_body(1, None)["messages"][0]["content"].rsplit("\n", 1)[1])
    assert seed_registry(H15) != seed_registry(H10)
    with pytest.raises(ValueError, match="explicit content and manifest pins"):
        bind_campaign_donor({"path": str(tmp_path), "environment_contract": environment_contract(H15)},
                            verify_filesystem=False)
    grant = seal_live_grant(run_root=tmp_path, evidence_root=tmp_path, runtime_binding={}, seed_registry=seed_registry(H15),
                            issued_epoch_seconds=1, expires_epoch_seconds=2, environment_profile=H15)
    assert grant["donor_bootstrap"] == "CAMPAIGN_OWNED_NATIVE_V1"
    assert grant["new_donor_training"] == 300_000 and "h15_donor" not in grant
    assert grant["donor_inclusive_committed_training_ceiling"] == 1_650_000


def test_fresh_evaluation_gets_h15_profile_and_actual_scene_identity(monkeypatch):
    from types import SimpleNamespace
    import cardx.evaluation as evaluation

    def initialize(phase, seed, *, reset_observer, environment_profile):
        assert environment_profile == H15
        assert phase == "val"

        def place_at_goal(environment, _observation):
            sim = environment.env.sim
            assert len(sim.humans) == 15
            sim.robot.gx, sim.robot.gy = sim.robot.px, sim.robot.py

        return PilotEnvironment(phase, seed, reset_observer=place_at_goal, environment_profile=environment_profile)

    monkeypatch.setattr(evaluation, "PilotEnvironment", initialize)
    model = SimpleNamespace(
        predict=lambda obs, deterministic: (np.zeros(2, dtype=np.float32), None),
        policy=SimpleNamespace(training=False, set_training_mode=lambda mode: None),
    )
    rows, _ = evaluation.evaluate(model, 1_209_008_000, 1, start_case=2, frozen=True,
                                  environment_profile=H15, capture_events=True)
    assert rows[0]["environment_contract"] == environment_contract(H15)
    assert rows[0]["scenario_case"] == 2 and rows[0]["steps"] == 1
    assert rows[0]["episode_clean_success"]
