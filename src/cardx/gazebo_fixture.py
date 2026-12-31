"""Scripted map-frame telemetry. Never opens ROS, loads a policy or trains SAC."""
import math

import numpy as np

from cardx.backends import make_environment
from cardx.event_reward import fixed_task_reward
from cardx.gazebo import Jackal, TICKS, TICK_NS
from cardx.scenarios import canonical_digest

PROFILE = Jackal(horizon=2)
IDENTITY = "fixture-" + PROFILE.identity


class ScriptedTransport:
    def __init__(self, profile):
        self.profile = profile
        self.contract = "fixture-" + profile.identity
        self.closed = False
        self.clock = 0

    def exchange(self, request):
        if self.closed or request["contract"] != self.contract:
            raise ConnectionError("Invalid fixture session")
        result = dict(complete=True, paused=True, native_dart=True, applied_once=True,
                      request_sha256=canonical_digest(request))
        reset = request["op"] == "reset"
        if reset:
            self.episode = str(request["sequence"])
            self.x = self.y = self.yaw = self.clock = 0
            rng = np.random.default_rng(request["seed"])
            self.people = {}
            for i in range(self.profile.count):
                angle = i * 2 * math.pi / self.profile.count
                self.people[str(i)] = [4*math.cos(angle), 4*math.sin(angle),
                                       0., 0., float(rng.uniform(.3, .45))]
            result.update(seed=request["seed"], reset_verified=True)
            v = w = 0.
        else:
            if request["start"] != self.clock or request["episode"] != self.episode:
                raise ValueError("Wrong fixture episode or clock")
            v, w = request["velocity"]
        frames = []
        for _ in range(1 if reset else TICKS):
            self.clock += 0 if reset else TICK_NS
            self.yaw += w * .01
            vx, vy = v * math.cos(self.yaw), v * math.sin(self.yaw)
            self.x += vx * .01
            self.y += vy * .01
            frames.append(dict(episode=self.episode, stamp=self.clock, frame="map", fresh=True,
                               robot=[self.x, self.y, vx, vy, self.yaw, w], goal=[.45, 0.],
                               people={k: list(p) for k, p in self.people.items()},
                               pre_resolution_gap=5., obstacle_gap=5.,
                               human_contact=False, obstacle_contact=False, arena_overlap=False))
        return dict(result, episode=self.episode, frames=frames, clock=self.clock)

    def close(self):
        self.closed = True


def environment(profile=PROFILE):
    return make_environment("gazebo-fixture", profile=profile, transport=ScriptedTransport(profile),
                            reward=lambda pre, action, post, events: fixed_task_reward(events)[0])


def fact(index, seed):
    from cardx.resources import account_reset

    env = environment()
    try:
        account_reset("train")
        obs, _ = env.reset(seed=seed + index)
        action = np.array([.5, .1], dtype=np.float32)
        nxt, _, _, _, info = env.step(action)
        return obs, action, action.copy(), nxt, info["cardx_canonical_events_v1"]
    finally:
        env.close()


def panel_stats(reward, episodes, seed):
    from cardx.h4.composer import compose_modular_reward
    from cardx.resources import account_step, account_reset

    env = environment()
    totals = {term.component: 0. for term in reward.spec.components}
    clean = unsafe = timeout = steps = 0

    def evaluate(pre, action, post, events):
        value, terms = compose_modular_reward(pre, action, post, events, spec=reward.spec)
        for key in totals:
            totals[key] += terms["w::" + key]
        return value

    env.reward = evaluate
    try:
        for case in range(episodes):
            account_reset("val")
            env.reset(seed=seed + case)
            action = np.array([.5 if case % 5 == 0 else 1., 0.], dtype=np.float32)
            while True:
                account_step("development")
                _, _, terminated, truncated, info = env.step(action)
                steps += 1
                if terminated or truncated:
                    clean += int(info["episode_clean_success"])
                    unsafe += int(info["cardx_canonical_events_v1"]["unsafe_event"])
                    timeout += int(truncated)
                    break
    finally:
        env.close()
    return (dict(clean=clean, unsafe=unsafe, episodes=episodes),
            dict(timeout=timeout, steps=steps, mean_weighted={k: v / steps for k, v in totals.items()}))


def ros_probe():
    """Send one bounded fixture transcript through the installed WSL ROS serializers."""
    import json
    from pathlib import Path
    import subprocess
    from cardx.integrated.external_llm_interface import parse_json_strict

    transcript = []
    script = ScriptedTransport(PROFILE)
    for request in (dict(op="reset", seed=42, sequence=1),
                    dict(op="step", episode="1", start=0, ticks=TICKS, sequence=2, velocity=[.5, .25])):
        request.update(contract=IDENTITY)
        transcript.append(dict(request=request, reply=script.exchange(request)))
    result = subprocess.run(
        ["wsl.exe", "-d", "Ubuntu-24.04", "--cd", str(Path(__file__).resolve().parent),
         "--", "bash", "-lc", "source ~/arena_ws/cardx_environment/scripts/setup_environment.sh"
         " >&2 && exec python -B arena_codec.py"],
        input=json.dumps(transcript), capture_output=True, text=True, timeout=45, check=True)
    replies = parse_json_strict(result.stdout)
    if len(replies) != 2:
        raise ValueError("Incomplete ROS transcript")
    env = environment()
    try:
        env.transport.exchange = lambda request: replies.pop(0)
        env.reset(seed=42)
        obs, _, _, _, _ = env.step(np.array([.5, .125], dtype=np.float32))
        if not np.allclose(obs[:4], transcript[1]["reply"]["frames"][-1]["robot"][:4]):
            raise ValueError("Map velocity or pose changed in ROS serialization")
        return dict(fixture_only=True, real_interactions=0, ros_cdr=True, clock_ns=env.stamp,
                    width=len(obs), people=int(obs[15]), contract=IDENTITY)
    finally:
        env.close()


def command(args):
    if args.action == "ros-probe":
        return ros_probe()
    if args.action == "smoke":
        obs, _, _, nxt, events = fact(0, 42)
        return dict(fixture_only=True, contract=IDENTITY, width=len(obs),
                    delta_x=float(nxt[0]-obs[0]), events=events, real_interactions=0)
    if args.action == "request":
        from cardx.integrated.baseline_physical import runtime_identity
        from cardx.integrated.architecture_a_worker import (
            START_DISK_FLOOR, DISK_FLOOR, RAM_FLOOR, RSS_LIMIT, DISK_LIMIT)
        return dict(kind="REQUEST_ONLY_NOT_AUTHORIZATION", contract=Jackal().contract(),
                    policy=dict(start_disk_bytes=START_DISK_FLOOR, runtime_disk_bytes=DISK_FLOOR,
                                ram_floor_bytes=RAM_FLOOR, rss_cap_bytes=RSS_LIMIT, disk_cap_bytes=DISK_LIMIT),
                    scenario_seeds=dict(engineering_train=[10000, 29999], engineering_dev=[30000, 49999],
                                        engineering_check=[50000, 59999], engineering_benchmark=[60000, 79999]),
                    selection="Thin3; three slots; fixed generations; no H3",
                    dependencies=["instrumented contact and action proof", "dedicated grant validator",
                                  "approved engineering ages and horizons", "independent pin and expiry"],
                    root=r"D:\CXG\eng01", runtime=runtime_identity(),
                    max_elapsed_seconds=10800, max_interactions=20000, llm_calls=0, cost=0,
                    phases=dict(contract=2000, benchmark=6000, independent=2000,
                                one_generation=3000, two_generations=6000, recovery=1000),
                    production=False, held_out=False, source="fixed", method="Im")
    from cardx.integrated.search_pipeline import search_config
    cfg = search_config(method=args.method, generations=args.generations)
    cfg["fixture_backend"] = IDENTITY
    cfg["limits"]["development"] = (6 * args.generations * 20 + 100) * PROFILE.horizon
    return cfg


def describe(task):
    task.update(task="Synthetic engineering fixture for Arena Jackal with native Gazebo target. "
                     "Navigate to a fixed goal. Scripted people stand in for HumanSim SFM.",
                environment=PROFILE.contract(), environment_contract=IDENTITY,
                action=PROFILE.contract()["action"], motion=dict(dt=.1, fixed_goal=True),
                observation=task["observation"].replace("116 floats", "118 privileged map-frame floats")
                + " 116:118 sin and cos yaw. Humans within 5m sorted by gap. Zero padding.",
                definitions="d is goal distance. c is minimum swept human or obstacle gap in m. "
                            "Contact or overlap overrides goal. Analytic probes retain the original "
                            "grammar and are not physical trajectories.")
    return task
