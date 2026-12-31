"""Offline Test50 qualification. No ROS, physical dispatch, grant or gradients."""
import math
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from cardx import train50 as t
from cardx.g2_scene import scenes
from cardx.gazebo_fixture import environment
from cardx.resources import account_reset, account_step


def test_scenes_and_authority(monkeypatch):
    for name, scene in scenes().items():
        short = name.split("/")[0] in ("one_generation", "two_generations")
        assert math.dist(scene["robot"][:2], scene["goal"]) == pytest.approx(.7 if short else 16.)
    monkeypatch.setattr(t.g, "runtime_identity", lambda: {})
    doc = t.request(dict(identity={}, native_human_collisions=[1]))
    m = doc["manifest"]
    assert m["kind"] != t.g.KIND and t.ROOT != t.g.ROOT and t.APPROVAL != t.g.APPROVAL
    assert m["phases"]["train50"]["limits"] == dict(train_probe=50000, reconstruction=5000, development=0)
    assert m["startup_units"] == 500
    assert m["ceiling"] == 55000 and t.g.protocol()["ceiling"] == 20000
    assert m["scene_bindings"] == {"train50/15/10000": t.g.canonical_digest(scenes()[t.SCENE])}
    assert m["updates"] == 49900 and not m["held_out"] and m["requests"] == m["cost"] == 0
    with pytest.raises(PermissionError):
        t.g.check_clock(dict(kind=t.g.KIND, issued=1, expires=10801, request_sha256="pin"), "pin", 2, kind=t.KIND)


def test_reward():
    pre = np.zeros(118)
    pre[4] = 16
    action = np.zeros(2)
    def reward(x, **events):
        post = pre.copy()
        post[0] = x
        e = dict(minimum_clearance=1., unsafe_event=False, native_collision=False,
                 geometric_overlap=False, step_safe_success=False, timeout=False)
        return t.navigation_reward(pre, action, post, SimpleNamespace(**(e | events)))
    assert reward(.1) == pytest.approx(.39)
    assert reward(0) < 0 and reward(-.1) < reward(0)
    assert reward(.1, minimum_clearance=.1) < reward(.1)
    assert reward(.1, step_safe_success=True) == 10
    assert reward(.1, step_safe_success=True, native_collision=True) == -20
    assert reward(.1, geometric_overlap=True) == -20
    assert reward(.1, timeout=True) == -3
    with pytest.raises(ValueError):
        reward(float("nan"))


@pytest.mark.parametrize("limit,stop,expected", [(100, False, 102), (1, False, 2), (100, True, 0)])
def test_loop(tmp_path, monkeypatch, limit, stop, expected):
    monkeypatch.setattr(t, "STEPS", 102)
    monkeypatch.setattr(t, "RESETS", limit)
    folder = tmp_path/"run"
    folder.mkdir()
    if stop:
        (tmp_path/"STOP").touch()
    env = environment()
    env.reward = t.navigation_reward
    def reset(**kw):
        account_step("reconstruction")
        account_reset("train")
        return env.reset(**kw)
    values = []
    def step(action):
        account_step("train_probe")
        result = env.step(action)
        values.append(result[1])
        return result
    model = SimpleNamespace(num_timesteps=0, learning_starts=100, batch_size=256,
                            replay_buffer=Mock(), _n_updates=0, predict=lambda *a, **kw: (np.zeros(2, np.float32), None))
    def update(**kw):
        model._n_updates += 1
    model.train = update
    monkeypatch.setattr(t, "save", lambda path, *args: path.write_bytes(b"fixture"))
    pin = "1"*64
    journal = t.g.bounded_journal(folder, t.PHASE, pin, (102, 0, limit, 2))
    with journal.reserve(t.PHASE, maxima=journal.limits, metadata={}, durable_progress=True, update_limit=2) as attempt:
        result = t.learn(SimpleNamespace(reset=reset, step=step), model, attempt, folder, pin)
        assert result["steps"] == expected and result["updates"] == max(0, expected-100)
        assert attempt.committed == attempt.used
        assert [c.args[3][0] for c in model.replay_buffer.add.call_args_list] == values
        assert result["status"] == ("COMPLETE" if expected == 102 else "STOPPED")
    env.close()


def test_offline_rejects_run(monkeypatch, tmp_path):
    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "offline")
    monkeypatch.setattr("sys.argv", ["train50", "run", str(tmp_path/"none.json")])
    with pytest.raises(PermissionError):
        t.main()
