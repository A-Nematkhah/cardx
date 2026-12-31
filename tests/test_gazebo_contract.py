import numpy as np
import pytest
from gymnasium.utils.env_checker import check_env

from cardx.backends import make_environment
from cardx.gazebo import Jackal, ProtocolError, RADIUS
from cardx.gazebo_fixture import environment

FORWARD = np.array([1., 0.], np.float32)


@pytest.mark.parametrize("count", [0, 1, 5, 10, 15, 20])
def test_gym(count):
    env = environment(Jackal(count=count))
    check_env(env, skip_render_check=True)
    obs, _ = env.reset(seed=91)
    first = env.episode
    assert obs[15] == count and not obs[16 + 5*count:116].any()
    assert obs[116:].tolist() == [0., 1.]
    assert np.array_equal(obs, env.reset(seed=91)[0]) and env.episode != first
    nxt = env.step(np.array([0., .5], np.float32))[0]
    assert nxt[116] == pytest.approx(np.sin(.1)) and nxt[0] == 0
    env.close()
    with pytest.raises(ProtocolError):
        env.reset(seed=91)


def change(env, mutate):
    original = env.transport.exchange

    def exchange(request):
        result = original(request)
        mutate(result)
        return result

    env.transport.exchange = exchange


@pytest.mark.parametrize("kind", ["wall", "person", "swept", "hidden", "static", "arena", "same"])
def test_contact(kind):
    env = environment(Jackal(count=1))
    env.reset(seed=4)
    if kind == "same":
        env.step(FORWARD)

    def inject(reply):
        mid = reply["frames"][4]
        if kind == "swept":
            mid["people"]["0"][0] = -2.
        elif kind == "hidden":
            mid["pre_resolution_gap"] = -.02
        elif kind == "static":
            mid["obstacle_gap"] = -.01
        else:
            mid[dict(wall="obstacle_contact", person="human_contact",
                     arena="arena_overlap", same="human_contact")[kind]] = True

    change(env, inject)
    _, value, term, trunc, info = env.step(FORWARD)
    events = info["cardx_canonical_events_v1"]
    assert events["unsafe_event"] and value == -20. and term and not trunc
    assert not info["episode_clean_success"] and info["success"] == (kind == "same")
    assert events["native_collision"] == (kind in ("wall", "person", "same"))
    with pytest.raises(ProtocolError):
        env.step(FORWARD)


@pytest.mark.parametrize("fault", [
    lambda r: r.update(clock=1), lambda r: r.update(paused=False),
    lambda r: r.update(request_sha256="stale"), lambda r: r.update(applied_once=False),
    lambda r: r.update(native_dart=False), lambda r: r.update(complete=False),
    lambda r: r["frames"].pop(), lambda r: r["frames"][2].update(fresh=False),
    lambda r: r["frames"][4].update(episode="bad"), lambda r: r["frames"][3].update(frame="odom"),
    lambda r: r["frames"][1].update(stamp=0), lambda r: r["frames"][3].update(people={}),
    lambda r: r["frames"][0].update(obstacle_gap=float("nan")),
])
def test_fault_latches(fault):
    env = environment()
    env.reset(seed=8)
    change(env, fault)
    with pytest.raises(ProtocolError):
        env.step(FORWARD)
    with pytest.raises(ProtocolError):
        env.step(FORWARD)


def test_action_disconnect_and_reset():
    env = environment()
    env.reset(seed=8)
    for value in (2., np.nan):
        with pytest.raises(ProtocolError):
            env.step(np.array([value, 0.], np.float32))
    assert env.sequence == 1
    env.transport.close()
    with pytest.raises(ConnectionError):
        env.step(FORWARD)
    with pytest.raises(ProtocolError):
        env.step(FORWARD)
    for fail in (lambda r: r.update(reset_verified=False), lambda r: r.update(seed=1),
                 lambda r: r["frames"][0].update(pre_resolution_gap=-.1),
                 lambda r: r["frames"][0]["robot"].__setitem__(2, .1)):
        env = environment()
        change(env, fail)
        with pytest.raises(ProtocolError):
            env.reset(seed=2)
    with pytest.raises(PermissionError):
        make_environment("gazebo")


def test_goal_timeout_and_near_miss():
    env = environment()
    env.reset(seed=10)
    change(env, lambda r: r["frames"][-1].update(obstacle_gap=.001))
    assert not env.step(FORWARD)[2]
    _, reward, term, trunc, info = env.step(FORWARD)
    assert term and not trunc and reward == 10 and info["episode_clean_success"]
    assert info["obstacle_clearance"] == .001
    env.reset(seed=10)
    for _ in range(2):
        _, _, term, trunc, info = env.step(FORWARD * 0)
    assert trunc and not term and info["timeout"]


def test_stationary_pedestrian():
    env = environment(Jackal(count=1))

    def place(reply):
        for frame in reply["frames"]:
            frame["people"]["0"] = [RADIUS + .35, 0., 0., 0., .3]

    change(env, place)
    obs, _ = env.reset(seed=10)
    assert obs[7] == pytest.approx(.05)
    _, reward, _, _, info = env.step(FORWARD)
    assert reward == -20 and info["human_clearance"] < 0
