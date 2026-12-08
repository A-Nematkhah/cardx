import json

import numpy as np
import pytest

from cardx.checkpoint import fingerprint, rng_state
from cardx.config import Config
from cardx.reward import RewardEvaluationError, _scalar_reward
from cardx.run import train, validate
from cardx.transitions import iter_shards


def test_scenario_budget_and_disjoint_reservations():
    with pytest.raises(ValueError, match="overlap"):
        Config(1, 128, 32, 32, 1, 2001, 1)
    with pytest.raises(ValueError, match="wrap"):
        Config(1, 128, 32, 32, 1, 980017, 2, 99)


def test_finite_reward_contract():
    assert _scalar_reward((1.0, {"component": 0.25})) == 1.0
    with pytest.raises(RewardEvaluationError, match="component"):
        _scalar_reward((1.0, {"component": np.inf}))


def test_native_entry_points_resume_and_validate(tmp_path):
    configuration = tmp_path / "config.json"
    configuration.write_text(json.dumps(vars(Config(1, 116, 58, 29, 1, 980017, 1))), encoding="utf-8")
    run = tmp_path / "run"
    assert train(run, config_file=configuration, until=58)["end_step"] == 58
    continuation = train(run, resume=True)
    assert continuation["end_step"] == 116
    assert continuation["optimizer_updates"] == 16
    rows = np.concatenate([batch["training_step"] for _, batch in iter_shards(run / "transitions")])
    np.testing.assert_array_equal(rows, np.arange(1, 117))
    before_validation = fingerprint(rng_state())
    result = validate(run)
    assert fingerprint(rng_state()) == before_validation
    assert result["checkpoint_step"] == 116
    trial, = result["episodes"]
    assert trial["effective_seed"] == 980017
    assert len(trial["initial_observation_sha256"]) == len(trial["initial_state_sha256"]) == 64
    assert trial["terminated"] != trial["truncated"]
    assert result["environment_steps"] == trial["steps"]
    assert len(list((run / "resources").glob("*.json"))) == 3
