"""Gymnasium adapter for flat CrowdNav SAC."""
import gymnasium as gym
import numpy as np
from cardx.crowdnav import make_crowdnav_env
from cardx.event_reward import EventAwareReward, build_events_from_sim
from cardx.reward import _scalar_reward
from cardx.safety import event_before, observe_event
from cardx.environment_profile import H10, H15, environment_contract, h15_configuration

DEFAULT_HUMAN_NUM = 10


def step_circle_gt(env, action: np.ndarray):
    """Step with test-case layout but CARD-train circle GT (not future-danger).

    Scenarios stay locked via ``phase='test'`` + ``test_case``. Upstream
    ``CrowdSimVarNum.step`` uses future-danger when ``phase=='test'``; CARD's
    default env keeps ``phase='train'`` (circle). Dataset recording matches CARD
    GT by flipping phase only for the duration of ``env.step``.
    """
    sim = env.sim
    locked_phase = sim.phase
    sim.phase = "train"
    try:
        return env.step(action, budget_role="development")
    finally:
        sim.phase = locked_phase


class SACEnvironment(gym.Env):
    def __init__(self, phase, seed, reward_fn=None, *, human_num=None, environment_profile=H10):
        self.environment_profile = environment_profile
        self.environment_contract = environment_contract(environment_profile)
        if environment_profile == H15:
            self.human_num = h15_configuration()["human_count"]
            if human_num is not None and human_num != self.human_num:
                raise ValueError("H15 requires exactly 15 humans")
            self.env = make_crowdnav_env(H15)
        else:
            self.human_num = DEFAULT_HUMAN_NUM if human_num is None else human_num
            self.env = make_crowdnav_env("circle-crossing-v0", {"human_num": self.human_num})
        self.env.sim.phase = phase
        self.env.seed(seed)
        self.reward_fn = reward_fn
        self.observe_events = False
        self._clean_tracker = None
        obs = self.env.observation_space
        action = self.env.action_space
        self.observation_space = gym.spaces.Box(obs.low, obs.high, dtype=obs.dtype)
        self.action_space = gym.spaces.Box(action.low, action.high, dtype=action.dtype)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        if seed is not None:
            self.env.seed(seed)
        obs = self.env.reset()
        if len(self.env.sim.humans) != self.human_num:
            raise RuntimeError(f"Expected exactly {self.human_num} pedestrians")
        self.previous_obs = obs
        if self._clean_tracker is not None:
            self._clean_tracker.reset()
        return obs, {}

    def step(self, action):
        before = event_before(self.env.sim) if self.observe_events else None
        if self.env.sim.phase == "val":
            obs, reward, done, info = step_circle_gt(self.env, action)
        else:
            role = "reconstruction" if getattr(self, "reconstructing", False) else None
            obs, reward, done, info = self.env.step(action, budget_role=role)
        events = None
        # EventAwareReward and ModularEventAwareReward share event_aware_v1 ABI
        # (callable(pre, action, next, events)); modular must not fall through to
        # the 3-arg path.
        if isinstance(self.reward_fn, EventAwareReward) or getattr(
            self.reward_fn, "abi", None
        ) == "event_aware_v1":
            # Canonical factual events BEFORE reward calculation (RQ-1 contract).
            events = build_events_from_sim(self.env.sim, info, done)
            reward = _scalar_reward(self.reward_fn(self.previous_obs, action, obs, events))
            info["cardx_canonical_events_v1"] = events.to_dict()
            if self._clean_tracker is not None:
                self._clean_tracker.observe(events)
                info["episode_clean_success"] = self._clean_tracker.episode_clean_success
        elif self.reward_fn is not None:
            reward = _scalar_reward(self.reward_fn(self.previous_obs, action, obs))
        self.previous_obs = obs
        truncated = done and bool(info["timeout"]) and not (info["success"] or info["collided"])
        terminated = done and not truncated
        if before is not None:
            info["cardx_event_v1"] = observe_event(before, self.env.sim, info, terminated, truncated)
        return obs, reward, terminated, truncated, info

    def close(self):
        self.env.close()
