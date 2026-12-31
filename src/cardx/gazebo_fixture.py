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
        self.closed = False
        self.clock = 0

    def exchange(self, request):
        if self.closed or request["contract"] != self.profile.identity:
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
    env = environment()
    try:
        obs, _ = env.reset(seed=seed + index)
        action = np.array([.5, .1], dtype=np.float32)
        nxt, _, _, _, info = env.step(action)
        return obs, action, action.copy(), nxt, info["cardx_canonical_events_v1"]
    finally:
        env.close()


def panel_stats(reward, episodes, seed):
    from cardx.h4.composer import compose_modular_reward
    from cardx.resources import account_step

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
