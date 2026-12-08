"""Gymnasium adapter for flat CrowdNav SAC."""
import gymnasium as gym
import numpy as np
from cardx.crowdnav import make_crowdnav_env
from cardx.reward import _scalar_reward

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
        return env.step(action)
    finally:
        sim.phase = locked_phase


class SACEnvironment(gym.Env):
    def __init__(self, phase, seed, reward_fn=None, *, human_num=DEFAULT_HUMAN_NUM):
        self.human_num = human_num
        self.env = make_crowdnav_env("circle-crossing-v0", {"human_num": human_num})
        self.env.sim.phase = phase
        self.env.seed(seed)
        self.reward_fn = reward_fn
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
        return obs, {}

    def step(self, action):
        if self.env.sim.phase == "val":
            obs, reward, done, info = step_circle_gt(self.env, action)
        else:
            obs, reward, done, info = self.env.step(action)
        if self.reward_fn is not None:
            reward = _scalar_reward(self.reward_fn(self.previous_obs, action, obs))
        self.previous_obs = obs
        truncated = done and bool(info["timeout"]) and not (info["success"] or info["collided"])
        return obs, reward, done and not truncated, truncated, info

    def close(self):
        self.env.close()
