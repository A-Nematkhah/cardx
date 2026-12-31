"""G2 contract tests with no simulator, authorization or real provider."""
from copy import deepcopy

import numpy as np
import pytest

from cardx.event_reward import fixed_task_reward
from cardx.g2_evidence import EvidenceBridge
from cardx.g2_sync import Transcript
from cardx.gazebo import Jackal, DrivenEnv, TICK_NS, ProtocolError
from cardx.scenarios import canonical_digest

PROFILE = Jackal(count=1)
DRIVE = dict(wheel_radius=.098, wheel_separation=.37559,
             wheel_separation_multiplier=1.106, publish_limited_velocity=True)
ROSTER = {"1": [2., 0., 0., 0., .3, 4., 0.]}
START = dict(robot=[0., 0., 0.], goal=[.35, 0.], people={"1": ROSTER["1"][:5]},
             goals={"1": [4., 0.]}, seed=42)
SCENE = dict(actor_names={"1": "ped"}, world="isolated", model=8, model_name="jackal", shapes=[7],
             colliders={"1": dict(name="floor", kind="ground"), "9": dict(name="wall", kind="obstacle"),
                        "10": dict(name="person", kind="human")},
             bounds=[-6., -6., 6., 6.], map_translation=[0., 0.], interior_obstacles=[],
             goal=START["goal"], start_sha256=canonical_digest(START), human_dt_ns=2*TICK_NS)
ACTION = np.array([1., 0.], dtype=np.float32)


def capture(reset):
    contract = "fixture-" + PROFILE.identity
    action = [0., 0.] if reset else [1., 0.]
    key = (dict(contract=contract, sequence=1, op="reset", seed=42) if reset else
           dict(contract=contract, sequence=2, op="step", episode="A", start=0, velocity=action, ticks=10))
    clock = 0 if reset else 10*TICK_NS
    rows, people = [], []
    for i in ([0] if reset else range(1, 11)):
        wheels = {f"{axle}_{side}_wheel_joint": action[0]/.098 for axle in ("front", "rear")
                  for side in ("left", "right")}
        rows.append(dict(command_token=canonical_digest(key), iteration=i, stamp=i*TICK_NS, dt=TICK_NS, model=8, model_name="jackal",
                         actors={"ped": [2., 0.]}, bodies={"ped": dict(id=10, radius=.3, xy=[2., 0.])},
                         colliders=deepcopy(SCENE["colliders"]), complete=True, shapes=[7], pairs=[[7, 1]], names={"1": "floor"},
                         wheels=wheels, robot=[i*.01, 0., action[0], 0., 0., 0.]))
        if i % 2 == 0:
            people.append(dict(episode="A", command_token=canonical_digest(key), stamp=i*TICK_NS, tick=i//2, dt=2*TICK_NS, frame="map",
                               before=deepcopy(ROSTER), after=deepcopy(ROSTER)))
    return dict(command_token=canonical_digest(key), episode="A", lifecycle="RUNNING", previous_episode=None, reset_token=canonical_digest(key),
                controller_cleared=True, accepted=True, world="isolated", seed=42, gated=True, driven=True,
                clock=clock, idle_clocks=[clock, clock], fresh_pose_ns=clock, advanced_ns=clock, before=0,
                request_sha256=canonical_digest(key), physics="gz-physics7-dartsim",
                scene_sha256=canonical_digest(SCENE), drive_sha256=canonical_digest(DRIVE),
                native=rows, human=people, overlaps=[], command_count=1, command_ns=0,
                commands=[dict(stamp=0, velocity=action)],
                outputs=[dict(stamp=i*TICK_NS, velocity=action) for i in ([0] if reset else range(0, 10, 2))])


def make(start, step):
    bridge = EvidenceBridge(PROFILE, Transcript([start, step]), SCENE, DRIVE)
    return DrivenEnv(PROFILE, bridge, lambda *args: fixed_task_reward(args[-1])[0])


@pytest.mark.parametrize("case", ["clear", "human", "wall", "hidden", "swept", "arena"])
def test_interval(case):
    step = capture(False)
    if case in ("human", "wall"):
        mid = step["native"][2]
        other = 10 if case == "human" else 9
        mid["pairs"].append([other, 7])
        mid["names"][str(other)] = "person" if other == 10 else "wall"
    if case in ("hidden", "swept"):
        step["human"][1]["before"]["1"][0] = .05 if case == "hidden" else -1.
    if case == "arena":
        step["overlaps"].append(dict(stamp=TICK_NS))
    env = make(capture(True), step)
    env.reset(seed=42)
    _, value, term, trunc, info = env.step(ACTION)
    assert term and not trunc and info["success"]
    assert info["episode_clean_success"] == (case == "clear")
    assert value == (10 if case == "clear" else -20)
    assert info["human_contact"] == (case == "human")
    assert info["obstacle_contact"] == (case == "wall")


@pytest.mark.parametrize("fault", [
    lambda p: p["human"][0].update(episode="B"),
    lambda p: p["human"][0].update(command_token="foreign"),
    lambda p: p["native"][0].update(command_token="foreign"),
    lambda p: p["native"].pop(1), lambda p: p["human"].pop(0),
    lambda p: p["native"][2].update(iteration=4), lambda p: p.update(command_count=2),
    lambda p: p["native"][0]["wheels"].update(front_right_wheel_joint=0.),
    lambda p: p.update(physics="mujoco"), lambda p: p.update(before=-1),
    lambda p: p.update(idle_clocks=[0, 1]), lambda p: p.update(fresh_pose_ns=0),
    lambda p: p["outputs"].pop(1), lambda p: p["commands"][0].update(velocity=[0., 0.]),
    lambda p: p["native"][2].update(shapes=[]), lambda p: p["native"][3].update(complete=False),
    lambda p: p["human"][0].update(tick=2), lambda p: p.update(advanced_ns=1),
    lambda p: p["native"][3]["actors"].clear(),
    lambda p: p["native"][5]["bodies"]["ped"].update(id=9),
    lambda p: p["native"][5]["bodies"]["ped"].update(xy=[1., 0.]),
    lambda p: p["native"][6]["bodies"]["ped"].update(radius=.2),
    lambda p: p["native"][7]["colliders"]["10"].update(kind="ground"),
    lambda p: p.update(episode="B"), lambda p: p.update(drive_sha256="wrong"),
])
def test_invalid_interval(fault):
    step = capture(False)
    fault(step)
    env = make(capture(True), step)
    env.reset(seed=42)
    with pytest.raises(ProtocolError):
        env.step(ACTION)
    with pytest.raises(ProtocolError):
        env.step(ACTION)


@pytest.mark.parametrize("fault", [lambda p: p.update(controller_cleared=False),
                                   lambda p: p.update(seed=2), lambda p: p.update(previous_episode="A"),
                                   lambda p: p["human"][0]["after"]["1"].__setitem__(5, .2)])
def test_failed_reset(fault):
    start = capture(True)
    fault(start)
    with pytest.raises(ProtocolError):
        make(start, capture(False)).reset(seed=42)


@pytest.mark.parametrize("ticks", [1, 10, 11, 0])
def test_bounded_reset_clock(ticks):
    from cardx.g2_sync import synchronize
    packet = capture(True)
    packet.update(before=0, reset_ticks=ticks, clock=ticks*TICK_NS, command_ns=(ticks-1)*TICK_NS)
    packet["commands"][0]["stamp"] = packet["command_ns"]
    packet["outputs"] = [dict(stamp=packet["command_ns"], velocity=[0., 0.])]
    packet["native"][0]["stamp"] = packet["clock"]
    req = dict(op="reset", contract="fixture-"+PROFILE.identity, sequence=1, seed=42)
    if 1 <= ticks <= 10:
        assert synchronize(req, packet)["reset_ticks"] == ticks
    else:
        with pytest.raises(ProtocolError):
            synchronize(req, packet)
