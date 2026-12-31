"""Fail-closed client for driven Jackal telemetry. No simulator launch or grants."""
from dataclasses import asdict, dataclass
import math
from types import SimpleNamespace

import gymnasium as gym
import numpy as np

from cardx.event_reward import CanonicalEvents
from cardx.observation import flatten_observation
from cardx.reward import _scalar_reward
from cardx.scenarios import canonical_digest

TICK_NS = 10_000_000
TICKS = 10
RADIUS = math.hypot(0.229, 0.207795)


@dataclass(frozen=True)
class Jackal:
    count: int = 15
    horizon: int = 500
    tolerance: float = 0.3

    def __post_init__(self):
        if type(self.count) is not int or self.count not in (0, 1, 5, 10, 15, 20):
            raise ValueError("Unsupported roster")
        if type(self.horizon) is not int or not 1 <= self.horizon <= 500:
            raise ValueError("Invalid horizon")
        if type(self.tolerance) not in (float, int) or not 0 < self.tolerance <= 1:
            raise ValueError("Invalid goal tolerance")

    def contract(self):
        return dict(version="arena-jackal-gt118-v1", physics="gazebo-dart", model="SFM",
                    frame="map", tick_ns=TICK_NS, ticks=TICKS, radius=RADIUS,
                    action="normalized body v x 1 m/s, yaw rate x 2 rad/s",
                    sensing_m=5, **asdict(self))

    @property
    def identity(self):
        return "gazebo-" + canonical_digest(self.contract())


class ProtocolError(RuntimeError):
    """The attempted operation cannot produce a learner transition."""


def require(condition):
    if not condition:
        raise ProtocolError("Invalid or incomplete driven interval")


def vector(values, size):
    require(isinstance(values, (list, tuple)) and len(values) == size)
    require(all(type(x) in (float, int) and math.isfinite(x) for x in values))
    return tuple(values)


def decode(frame, profile, stamp):
    require(type(frame["stamp"]) is int and frame["stamp"] == stamp)
    require(frame["frame"] == "map" and frame["fresh"] is True)
    x, y, vx, vy, yaw, omega = vector(frame["robot"], 6)
    gx, gy = vector(frame["goal"], 2)
    robot = SimpleNamespace(px=x, py=y, vx=vx, vy=vy, gx=gx, gy=gy, yaw=yaw,
                            omega=omega, radius=RADIUS, sensor_range=5.)
    roster = frame["people"]
    require(isinstance(roster, dict) and len(roster) == profile.count)
    people = []
    for name in sorted(roster):
        require(type(name) is str and name)
        px, py, dx, dy, radius = vector(roster[name], 5)
        require(radius > 0)
        people.append(SimpleNamespace(id=name, px=px, py=py, vx=dx, vy=dy, radius=radius))
    return SimpleNamespace(robot=robot, humans=people)


def observation(state):
    r = state.robot
    obs = np.append(flatten_observation(state, visible_only=True),
                    [math.sin(r.yaw), math.cos(r.yaw)]).astype(np.float32)
    require(np.isfinite(obs).all())
    return obs


def gaps(previous, state, frame):
    # Closest point on each relative segment, including both endpoints.
    r0, r = previous.robot, state.robot
    distances = []
    for a, b in zip(previous.humans, state.humans, strict=True):
        require((a.id, a.radius) == (b.id, b.radius))
        x, y = a.px - r0.px, a.py - r0.py
        dx, dy = b.px - r.px - x, b.py - r.py - y
        norm = dx * dx + dy * dy
        t = min(1., max(0., -(x * dx + y * dy) / norm)) if norm else 0.
        distances.append(math.hypot(x + t * dx, y + t * dy) - RADIUS - a.radius)
    # Require pre-resolution and static swept minima from the producer.
    wall, = vector([frame["obstacle_gap"]], 1)
    if distances:
        distances.extend(vector([frame["pre_resolution_gap"]], 1))
    return min(distances, default=15.), wall


class DrivenEnv(gym.Env):
    """Single-episode transactions. The transport owns deadlines and resource charging."""

    def __init__(self, profile, transport, reward):
        self.profile, self.transport, self.reward = profile, transport, reward
        if transport.contract == profile.identity:
            from cardx.g2_channel import Session
            from cardx.g2_evidence import EvidenceBridge
            require(type(transport) is EvidenceBridge and type(transport.channel) is Session)
            transport.channel.check()
        else:
            require(transport.contract == "fixture-" + profile.identity)
        self.environment_contract = transport.contract
        self.observation_space = gym.spaces.Box(-np.inf, np.inf, (118,), np.float32)
        self.action_space = gym.spaces.Box(-1., 1., (2,), np.float32)
        self.seen = set()
        self.active = self.closed = False
        self.sequence = 0

    def _exchange(self, **op):
        require(not self.closed)
        self.sequence += 1
        request = dict(contract=self.environment_contract, sequence=self.sequence, **op)
        self.active = False
        require(self.transport.contract == self.environment_contract)
        if self.transport.contract == self.profile.identity:
            request["session"] = self.transport.channel.uid
        reply = self.transport.exchange(request)
        require(reply["request_sha256"] == canonical_digest(request))
        require(reply["paused"] is True and reply["native_dart"] is True)
        require(reply["complete"] is True and reply["applied_once"] is True)
        return reply

    def reset(self, *, seed=None, options=None):
        self.active = False
        if seed is None:
            seed = int(self.np_random.integers(0, 2**31))
        require(type(seed) is int and 0 <= seed < 2**32 and not options)
        super().reset(seed=seed)
        rep = self._exchange(op="reset", seed=seed)
        episode = rep["episode"]
        require(type(episode) is str and episode and episode not in self.seen)
        self.seen.add(episode)
        require(type(rep["seed"]) is int and rep["seed"] == seed and rep["reset_verified"] is True)
        self.stamp = rep["clock"]
        require(type(self.stamp) is int and self.stamp >= 0)
        frame, = rep["frames"]
        state = decode(frame, self.profile, self.stamp)
        require(frame["episode"] == episode)
        r = state.robot
        require(max(abs(r.vx), abs(r.vy), abs(r.omega)) <= 1e-4)
        require(min(gaps(state, state, frame)) > 0 and not self._contacts(frame))
        require(math.hypot(r.gx - r.px, r.gy - r.py) >= self.profile.tolerance)
        self.state, self.previous = state, observation(state)
        self.episode, self.steps, self.scenario_seed = episode, 0, seed
        self.active = True
        return self.previous.copy(), {"seed": seed, "contract": self.environment_contract}

    @staticmethod
    def _contacts(frame):
        names = ("human_contact", "obstacle_contact", "arena_overlap")
        require(all(type(frame[k]) is bool for k in names))
        return {key for key in names if frame[key]}

    def step(self, action):
        require(self.active and isinstance(action, np.ndarray) and self.action_space.contains(action))
        rep = self._exchange(op="step", episode=self.episode, start=self.stamp,
                             velocity=[float(action[0]), float(action[1]) * 2], ticks=TICKS)
        require(rep["episode"] == self.episode and len(rep["frames"]) == TICKS)
        require(type(rep["clock"]) is int and rep["clock"] == self.stamp + TICKS * TICK_NS)
        previous = self.state
        human = wall = math.inf
        contacts = set()
        goal = False
        for k, frame in enumerate(rep["frames"], 1):
            require(frame["episode"] == self.episode)
            state = decode(frame, self.profile, self.stamp + k * TICK_NS)
            r = state.robot
            require((r.gx, r.gy) == (previous.robot.gx, previous.robot.gy))
            h, w = gaps(previous, state, frame)
            human, wall = min(human, h), min(wall, w)
            contacts.update(self._contacts(frame))
            goal |= math.hypot(r.gx - r.px, r.gy - r.py) < self.profile.tolerance
            previous = state
        self.steps += 1
        timeout = self.steps >= self.profile.horizon
        overlap = min(human, wall) <= 0 or "arena_overlap" in contacts
        collision = bool(contacts - {"arena_overlap"})
        unsafe = collision or overlap
        terminated = goal or unsafe
        truncated = timeout and not terminated
        events = CanonicalEvents(goal, collision, overlap, timeout, terminated, truncated,
                                 min(human, wall), unsafe, goal and not unsafe)
        obs = observation(state)
        value = _scalar_reward(self.reward(self.previous.copy(), action, obs.copy(), events))
        self.state, self.previous, self.stamp = state, obs, rep["clock"]
        self.active = not (terminated or truncated)
        info = dict(cardx_canonical_events_v1=events.to_dict(), success=goal, collided=collision,
                    timeout=timeout, episode_clean_success=events.step_safe_success,
                    human_contact="human_contact" in contacts, obstacle_contact="obstacle_contact" in contacts,
                    human_clearance=human, obstacle_clearance=wall, elapsed_ns=self.steps*TICKS*TICK_NS)
        return obs.copy(), value, terminated, truncated, info

    def close(self):
        if not self.closed:
            self.active, self.closed = False, True
            self.transport.close()
