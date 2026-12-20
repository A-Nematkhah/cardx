"""Headless legacy CrowdNav simulator adapter."""
import math
from time import perf_counter
from types import SimpleNamespace
from typing import Any, Dict, Optional, Tuple

import gym
import numpy as np
from cardx._vendor.crowd_sim.envs.crowd_sim_var_num import CrowdSimVarNum
from cardx.observation import MAX_HUMANS_PAD, OBS_DIM, SENSOR_RANGE, flatten_observation
from cardx.resources import account_reset, account_step, current_attempt, require_physical_execution
from cardx.environment_profile import H15, h15_configuration
from cardx._vendor.crowd_sim.envs.utils.action import ActionXY

INFO_PREFIX = "convert_info/"

EVONAV_ARENA_SIZE = 6.0
EVONAV_CIRCLE_RADIUS = 6.0 * math.sqrt(2)

CROWDNAV_TASKS = {
    # Default = EvoNav "with randomization" setting.
    "circle-crossing-v0": {
        "human_num": 20,
        "circle_radius": EVONAV_CIRCLE_RADIUS,
        "arena_size": EVONAV_ARENA_SIZE,
        "time_limit": 50.0,
        "time_step": 0.25,
        "success_reward": 10.0,
        "collision_penalty": -20.0,
        "discomfort_dist": 0.25,
        "discomfort_penalty_factor": 10.0,
        # False so ORCA humans ignore the robot (EvoNav §5.1 / CrowdNav++ default).
        "robot_visible": False,
        "humans_policy": "orca",
        # with_random | no_random  (EvoNav Table 1 two columns)
        "randomization": "with_random",
    },
}
CROWDNAV_TASKS[H15] = dict(
    CROWDNAV_TASKS["circle-crossing-v0"],
    human_num=h15_configuration()["human_count"],
    circle_radius=h15_configuration()["human_spawn_circle_radius_m"],
)

def _ns(**kwargs: Any) -> SimpleNamespace:
    return SimpleNamespace(**kwargs)


def build_config(task_name, env_config=None):
    """Build the headless flat simulator configuration."""
    if task_name not in CROWDNAV_TASKS:
        raise KeyError(f"Unknown CrowdNav task: {task_name}")
    task = dict(CROWDNAV_TASKS[task_name])
    if env_config and task_name == H15:
        raise ValueError("The versioned H15 configuration is immutable")
    if env_config:
        task.update(env_config)

    human_num = int(task["human_num"])
    if human_num < 1:
        raise ValueError(f"human_num={human_num} must be >= 1")
    if human_num > MAX_HUMANS_PAD:
        raise ValueError(f"human_num={human_num} exceeds MAX_HUMANS_PAD={MAX_HUMANS_PAD}")

    # EvoNav §5.1: with randomization → goal switches + v∈[0.5,1.5], r∈[0.3,0.5];
    # without → fixed traits, no mid-episode goal switches.
    randomization = str(task.get("randomization", "with_random"))
    with_random = randomization != "no_random"
    return _ns(
        args=_ns(cuda=False, num_processes=1, sort_humans=True),
        training=_ns(device="cpu"),
        env=_ns(
            time_limit=float(task["time_limit"]),
            time_step=float(task["time_step"]),
            # sample_random_attributes: v_pref~U(0.5,1.5), radius~U(0.3,0.5)
            randomize_attributes=with_random,
            val_size=100,
            test_size=500,
            num_processes=1,
            record=False,
            load_act=False,
            use_wrapper=False,
        ),
        reward=_ns(
            success_reward=float(task["success_reward"]),
            collision_penalty=float(task["collision_penalty"]),
            discomfort_dist=float(task["discomfort_dist"]),
            discomfort_penalty_factor=float(task["discomfort_penalty_factor"]),
            gamma=0.99,
        ),
        sim=_ns(
            circle_radius=float(task["circle_radius"]),
            arena_size=float(task["arena_size"]),
            human_num=human_num,
            human_num_range=0,
            predict_steps=5,
            predict_method="none",
            render=False,
        ),
        humans=_ns(
            visible=True,
            policy=str(task["humans_policy"]),
            radius=0.3,
            v_pref=1.0,
            sensor="coordinates",
            FOV=2.0,
            random_goal_changing=with_random,
            goal_change_chance=0.5,
            end_goal_changing=True,
            end_goal_change_chance=1.0,
            random_radii=False,
            random_v_pref=False,
            random_unobservability=False,
            unobservable_chance=0.3,
            random_policy_changing=False,
        ),
        robot=_ns(
            visible=bool(task["robot_visible"]),
            policy="srnn",
            radius=0.3,
            v_pref=1.0,
            sensor="coordinates",
            FOV=2.0,
            sensor_range=SENSOR_RANGE,
        ),
        action_space=_ns(kinematics="holonomic"),
        orca=_ns(neighbor_dist=10, safety_space=0.15, time_horizon=5, time_horizon_obst=5),
        sf=_ns(A=2.0, B=1.0, KI=1.0),
        data=_ns(
            tot_steps=40000,
            render=False,
            collect_train_data=False,
            num_processes=1,
            data_save_dir="",
            pred_timestep=0.25,
        ),
        pred=_ns(model_dir=""),
        lidar=_ns(angular_res=5, range=10),
        sim2real=_ns(
            use_dummy_detect=True,
            record=False,
            load_act=False,
            ROSStepInterval=0.03,
            fixed_time_interval=0.1,
            use_fixed_time_interval=True,
        ),
        render_traj=False,
        save_slides=False,
        save_path=None,
        # CARD-only marker (ignored by upstream configure).
        card_stack="flat",
    )


def _episode_flags(episode_info: Any) -> Tuple[bool, bool, bool]:
    """Map CrowdNav episode info to (success, collided, timeout).

    Prefer class names (``ReachGoal`` / ``Collision`` / ``Timeout``), then
    ``__str__`` markers and dict keys so upstream renames do not silently clear flags.
    """
    if isinstance(episode_info, dict):
        success = bool(episode_info.get("success", False) or episode_info.get("is_success", False))
        collided = bool(
            episode_info.get("collided", False)
            or episode_info.get("collision", False)
        )
        timeout = bool(episode_info.get("timeout", False))
        return success, collided, timeout

    name = type(episode_info).__name__.lower()
    text = str(episode_info).lower()
    success = name == "reachgoal" or "reaching goal" in text or "reachgoal" in name
    collided = name == "collision" or text == "collision" or "collision" in name
    timeout = name == "timeout" or text == "timeout" or "timeout" in name
    return success, collided, timeout


def extract_feedback_state_from_obs(obs: np.ndarray) -> Dict[str, Any]:
    """Build reward-feedback dict from a flat obs (no second sim scan)."""
    goal_dist = float(math.hypot(float(obs[0] - obs[4]), float(obs[1] - obs[5])))
    return {
        "self.robot.position": obs[0:2],
        "self.robot.velocity": obs[2:4],
        "self.robot.goal_position": obs[4:6],
        "self.robot.radius": float(obs[6]),
        "self.robot.goal_distance": goal_dist,
        "self.robot.speed": float(math.hypot(float(obs[2]), float(obs[3]))),
        "self.robot.reached_goal": bool(goal_dist < float(obs[6])),
        "self.min_separation": float(obs[7]),
        "self.nearest_human.distance": float(obs[8]),
        "self.nearest_human.relative_position": obs[9:11],
        "self.nearest_human.relative_velocity": obs[11:13],
        "self.second_nearest_human.distance": float(obs[13]),
        "self.third_nearest_human.distance": float(obs[14]),
        "self.detected_human_num": float(obs[15]),
    }


class MeteredCrowdSim(CrowdSimVarNum):
    """The concrete H10 simulator boundary, including direct simulator calls."""

    def __init__(self):
        require_physical_execution("simulator initialization")
        super().__init__()

    def reset(self, *args, **kwargs):
        require_physical_execution("simulator reset")
        return super().reset(*args, **kwargs)

    def step(self, action, update=True, *, budget_role=None):
        require_physical_execution("simulator step")
        account_step(budget_role or {"train": "train_probe", "val": "development"}.get(self.phase))
        return super().step(action, update=update)


class RandomizedH15CrowdSim(MeteredCrowdSim):
    """Keep simulated centers inside the square with the existing ORCA controller."""

    def bounded_velocity(self, agent, velocity):
        half = self.arena_size
        x, y = velocity
        return (
            min(max(x, (-half - agent.px) / self.time_step), (half - agent.px) / self.time_step),
            min(max(y, (-half - agent.py) / self.time_step), (half - agent.py) / self.time_step),
        )

    def get_human_actions(self):
        return [ActionXY(*self.bounded_velocity(human, action))
                for human, action in zip(self.humans, super().get_human_actions())]

    def step(self, action, update=True, *, budget_role=None):
        require_physical_execution("simulator step")
        speed = float(np.linalg.norm(action))
        if speed > self.robot.v_pref:
            action = action * (self.robot.v_pref / speed)
        velocity = np.asarray(self.bounded_velocity(self.robot, action), dtype=np.float64)
        account_step(budget_role or {"train": "train_probe", "val": "development"}.get(self.phase))
        started = perf_counter()
        try:
            return CrowdSimVarNum.step(self, velocity, update=update)
        finally:
            if (attempt := current_attempt()) is not None:
                attempt.simulator_seconds += perf_counter() - started


class CrowdNavEnv(gym.Env):
    """gym 0.21 wrapper: Box obs/action around CrowdNav++ ``CrowdSimVarNum``."""

    metadata = {"render.modes": ["human", "rgb_array"]}

    def __init__(self, task_name: str = "circle-crossing-v0", env_config: Optional[Dict[str, Any]] = None):
        super().__init__()
        self.task_name = task_name
        self.config = build_config(task_name, env_config)
        self._sim = RandomizedH15CrowdSim() if task_name == H15 else MeteredCrowdSim()
        self._sim.configure(self.config)
        self._sim.thisSeed = 0
        self._sim.nenv = 1
        self._sim.phase = "train"

        self.max_episode_steps = int(self.config.env.time_limit / self.config.env.time_step)
        self.observation_space = gym.spaces.Box(low=-np.inf, high=np.inf, shape=(OBS_DIM,), dtype=np.float32)
        self.action_space = gym.spaces.Box(low=-1.0, high=1.0, shape=(2,), dtype=np.float32)
        self._elapsed_steps = 0

    @property
    def sim(self):
        return self._sim

    def seed(self, seed=None):
        if seed is not None:
            self._sim.thisSeed = int(seed)
            np.random.seed(int(seed))
        return [seed]

    def reset(self):
        account_reset(self._sim.phase)
        self._elapsed_steps = 0
        self._sim.reset(phase=self._sim.phase or "train")
        return flatten_observation(self._sim, visible_only=self.task_name == H15)

    def step(self, action, *, budget_role=None):
        action = np.asarray(action, dtype=np.float32).reshape(2)
        # Map [-1,1] -> preferred-speed scaled holonomic velocity for clip_action.
        scaled = action * float(self._sim.robot.v_pref)
        ob_dict, reward, done, info = self._sim.step(scaled, budget_role=budget_role)
        del ob_dict  # dict obs unused; we flatten from sim state
        self._elapsed_steps += 1

        episode_info = info.get("info", info) if isinstance(info, dict) else info
        success, collided, timeout = _episode_flags(episode_info)
        obs = flatten_observation(self._sim, visible_only=self.task_name == H15)

        out_info: Dict[str, Any] = {
            "success": float(success),
            "collided": float(collided),
            "timeout": float(timeout),
            "ground_truth_reward": float(reward),
            "episode_info": str(episode_info),
        }
        # One pass: derive feedback from the same obs used as the transition observation.
        for key, value in extract_feedback_state_from_obs(obs).items():
            out_info[INFO_PREFIX + key] = value
            out_info[key] = value

        if self._elapsed_steps >= self.max_episode_steps and not done:
            done = True
            out_info["TimeLimit.truncated"] = True
            out_info["timeout"] = 1.0

        return obs, float(reward), bool(done), out_info

    def close(self):
        pass


def make_crowdnav_env(task_name: str, env_config: Optional[Dict[str, Any]] = None) -> CrowdNavEnv:
    return CrowdNavEnv(task_name=task_name, env_config=env_config)
