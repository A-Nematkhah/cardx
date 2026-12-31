"""Exercise SAC inference and replay with isolated data and no optimizer step."""
import numpy as np
import pytest

from cardx.gazebo_fixture import environment, IDENTITY


def test_sac_inference_roundtrip(tmp_path):
    from stable_baselines3 import SAC
    from cardx.learner import explicit_sac_kwargs

    env = environment()
    options = dict(explicit_sac_kwargs(), buffer_size=8)
    model = SAC("MlpPolicy", env, device="cpu", seed=17, **options)
    obs, _ = env.reset(seed=91)
    action, _ = model.predict(obs, deterministic=True)
    nxt, value, term, trunc, info = env.step(action)
    assert not term and not trunc
    model.replay_buffer.add(obs, nxt, action, np.array([value]), np.array([False]), [info])
    model.save(tmp_path / "policy")
    model.save_replay_buffer(tmp_path / "rows")
    recovered = SAC.load(tmp_path / "policy", env=env, device="cpu")
    recovered.load_replay_buffer(tmp_path / "rows")
    assert recovered._n_updates == 0 and recovered.replay_buffer.size() == 1
    assert np.array_equal(recovered.predict(obs, deterministic=True)[0], action)
    assert np.array_equal(recovered.replay_buffer.next_observations[0, 0], nxt)
    assert np.isfinite(recovered.replay_buffer.rewards[0]).all()
    env.close()


def test_foreign_prefix_and_replay_denied():
    from cardx.experience.paired import PairedReplay, reward_specs
    from cardx.integrated.literature_fixture import proposals
    from cardx.integrated.population_pipeline import prefix_rows
    from cardx.environment_profile import H10_CONTRACT
    from cardx.gazebo_fixture import fact

    specs = reward_specs(proposals(1, floor_m=0.))
    args = dict(method="Im", campaign="synthetic", capacity=5, contract=H10_CONTRACT)
    replay = PairedReplay(specs, seed=1, **args)
    with pytest.raises(ValueError, match="width"):
        replay.append("warmup", *fact(0, 17))
    with pytest.raises(ValueError, match="snapshot"):
        replay.restore(specs, **dict(args, contract=IDENTITY))
    plan = dict(budget=dict(profile=dict(seeds=dict(warmup_seed=42))), fixture_backend=IDENTITY)
    with pytest.raises(ValueError, match="another environment"):
        prefix_rows(None, "foreign", {}, plan)
