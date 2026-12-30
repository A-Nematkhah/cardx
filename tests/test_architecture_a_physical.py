"""Exercise real SB3 checkpoint I/O with a deterministic Gym stand-in and no optimizer."""
from types import SimpleNamespace

import gymnasium as gym
import numpy as np

from cardx.integrated.architecture_a_fixture import _fact
from cardx.resources import account_step


class TestEnvironment(gym.Env):
    __test__ = False
    environment_profile = "H10"

    def __init__(self, cfg, scenario, reward, seed):
        self.action_space = gym.spaces.Box(-1., 1., (2,), dtype=np.float32)
        self.observation_space = gym.spaces.Box(-10., 10., (116,), dtype=np.float32)
        self.env = SimpleNamespace(action_space=self.action_space, observation_space=self.observation_space,
                                   sim=SimpleNamespace(thisSeed=seed, case_counter={"train": 0}, phase="train"))
        self.scenario_seed = seed
        self.step_observer = None
        self.reconstructing = False

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        sim = self.env.sim
        self.start_case = sim.case_counter["train"]
        sim.rand_seed = sim.thisSeed+self.start_case
        sim.case_counter["train"] += 1
        self.prefix, self.prefix_numpy_rng = [], []
        self.previous_obs = np.zeros(116, dtype=np.float32)
        self.previous_obs[4:8] = [2,0,.3,.1]
        return self.previous_obs.copy(), {}

    def step(self, action):
        account_step("reconstruction" if self.reconstructing else "train_probe")
        self.prefix_numpy_rng.append(np.random.get_state())
        self.prefix.append(np.array(action, copy=True))
        obs = self.previous_obs.copy()
        obs[0] += np.float32(action[0]*.05)
        self.previous_obs = obs
        info = {"cardx_canonical_events_v1": _fact(1, 123)[-1]}
        result = (obs.copy(), 0., False, False, info)
        if self.step_observer:
            self.step_observer(self, action, result)
        return result
