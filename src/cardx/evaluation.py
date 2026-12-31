"""Native validation in a fresh CrowdNav environment."""
import numpy as np
from time import perf_counter
from cardx.backends import make_environment
from cardx.checkpoint import PilotEnvironment, isolated_evaluation, restore_rng, rng_state
from cardx.scenarios import scene_identity
from cardx.safety import EVENT_CONTRACT
from cardx.environment_profile import H10
from cardx.event_reward import build_events_from_sim
from cardx.h4.composer import compose_modular_reward

NORMALIZED_GOAL_PROGRESS_UNITS = "unitless_normalized_goal_progress"

def evaluate(model, seed, episodes, *, reset_observer=None, start_case=0, frozen=False,
             panels=None, event_sink=None, capture_events=False, environment_profile=H10,
             development_spec=None, max_episode_steps=None):
    """Evaluate native task outcomes and geometric diagnostics on separate validation cases."""
    from cardx.resources import require_physical_execution

    require_physical_execution("evaluation dispatch", bucket="development")

    def run():
        env = make_environment("crowdnav", "val", seed, crowdnav_factory=PilotEnvironment, reset_observer=reset_observer,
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
                if development_spec is not None:
                    hits = {term.component: 0 for term in development_spec.components}
                    sums = dict.fromkeys(hits, 0.0)
                    protected_steps = stall_run = stall_runs = stall_steps = 0
                    telemetry_seconds = 0.0
                    dt = env.env.config.env.time_step
                while True:
                    action, _ = model.predict(obs, deterministic=True)
                    next_obs, reward, terminated, truncated, info = env.step(action)
                    travel += float(np.linalg.norm(next_obs[:2] - obs[:2]))
                    if development_spec is not None:
                        started_telemetry = perf_counter()
                        events = build_events_from_sim(sim, info, terminated or truncated)
                        _, parts = compose_modular_reward(obs, action, next_obs, events, spec=development_spec)
                        protected_steps += int(events.unsafe_event or events.success)
                        for name in hits:
                            value = parts[f"w::{name}"]
                            hits[name] += abs(value) > 1e-8
                            sums[name] += value
                        speed = np.linalg.norm(next_obs[2:4])
                        goal_distance = np.linalg.norm(next_obs[:2] - next_obs[4:6])
                        stall_run = stall_run + 1 if speed < 0.05 and goal_distance > 0.5 and not (
                            events.unsafe_event or events.success
                        ) else 0
                        stall_runs += stall_run == 4
                        stall_steps += 4 if stall_run == 4 else int(stall_run > 4)
                        telemetry_seconds += perf_counter() - started_telemetry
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
                    if max_episode_steps is not None and steps >= max_episode_steps:
                        raise ValueError("Evaluation exceeded the authorized episode horizon")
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
                    **({"development_telemetry": {"activation_count": hits, "protected_steps": protected_steps,
                         "weighted_sum": sums, "stall_runs": stall_runs,
                         "stall_seconds": stall_steps * dt, "compute_seconds": telemetry_seconds}}
                       if development_spec is not None else {}),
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
