"""Native validation in a fresh CrowdNav environment."""
import numpy as np
from time import perf_counter
from cardx.checkpoint import PilotEnvironment, isolated_evaluation, restore_rng, rng_state
from cardx.scenarios import scene_identity
from cardx.safety import EVENT_CONTRACT
from cardx.environment_profile import H10

NORMALIZED_GOAL_PROGRESS_UNITS = "unitless_normalized_goal_progress"

def evaluate(model, seed, episodes, *, reset_observer=None, start_case=0, frozen=False,
             panels=None, event_sink=None, capture_events=False, environment_profile=H10):
    """Evaluate native task outcomes and geometric diagnostics on separate validation cases."""
    def run():
        env = PilotEnvironment("val", seed, reset_observer=reset_observer,
                               environment_profile=environment_profile)
        env.observe_events = capture_events or event_sink is not None or panels is not None
        env.env.sim.case_counter["val"] = start_case
        rows = []
        try:
            for _ in range(episodes):
                obs, _ = env.reset()
                sim = env.env.sim
                identities = scene_identity(env, obs)
                if panels is not None:
                    panels.observe("development", env, obs, identities=identities)
                initial = float(np.linalg.norm(obs[:2] - obs[4:6]))
                travel = 0.0
                overlaps = discomfort = steps = 0
                minimum = float("inf")
                task_return = 0.0
                unsafe = False
                while True:
                    action, _ = model.predict(obs, deterministic=True)
                    next_obs, reward, terminated, truncated, info = env.step(action)
                    travel += float(np.linalg.norm(next_obs[:2] - obs[:2]))
                    obs = next_obs
                    robot = sim.robot
                    separation = min(float(np.hypot(robot.px - h.px, robot.py - h.py) - robot.radius - h.radius)
                                     for h in sim.humans)
                    minimum = min(minimum, separation)
                    overlaps += separation < 0
                    discomfort += separation < env.env.config.reward.discomfort_dist
                    task_return += reward
                    steps += 1
                    if env.observe_events:
                        event = info["cardx_event_v1"]
                        unsafe |= event["unsafe_event"]
                        if event_sink is not None:
                            event_sink({"contract": EVENT_CONTRACT, "role": "development", **identities,
                                        "episode_step": steps - 1, **event})
                    if terminated or truncated:
                        break
                dt = env.env.config.env.time_step
                final = float(np.linalg.norm(obs[:2] - obs[4:6]))
                rows.append({
                    **identities,
                    "success": bool(info["success"]), "collision": bool(info["collided"]),
                    "timeout": bool(info["timeout"]), "terminated": terminated, "truncated": truncated,
                    "normalized_goal_progress": (initial - final) / max(initial, 1e-9),
                    "discomfort_steps": int(discomfort), "discomfort_seconds": float(discomfort * dt),
                    "geometric_overlap_steps": int(overlaps), "minimum_clearance_m": minimum,
                    "navigation_seconds": steps * dt if info["success"] else None,
                    "path_efficiency": initial / travel if travel and info["success"] else None,
                    "steps": steps, "simulator_return": task_return,
                    **({
                        "unsafe_episode": unsafe,
                        # EpisodeCleanSuccess: independent of StepSafeSuccess / reward shaping.
                        "clean_success": bool(info["success"]) and not unsafe,
                        "episode_clean_success": bool(info["success"]) and not unsafe,
                    } if env.observe_events else {}),
                })
        finally:
            env.close()
        return rows

    if not frozen:
        return isolated_evaluation(model, run)
    state, mode, started = rng_state(), model.policy.training, perf_counter()
    try:
        return run(), perf_counter() - started
    finally:
        model.policy.set_training_mode(mode)
        restore_rng(state)
