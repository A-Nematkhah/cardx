"""Native validation in a fresh CrowdNav environment."""
from hashlib import sha256
import numpy as np
from cardx.checkpoint import PilotEnvironment, isolated_evaluation
from cardx.scenarios import state_digest

def evaluate(model, seed, episodes, *, reset_observer=None, start_case=0):
    """Evaluate native task outcomes and geometric diagnostics on separate validation cases."""
    def run():
        env = PilotEnvironment("val", seed, reset_observer=reset_observer)
        env.env.sim.case_counter["val"] = start_case
        rows = []
        try:
            for _ in range(episodes):
                obs, _ = env.reset()
                sim = env.env.sim
                fields = ("px", "py", "vx", "vy", "gx", "gy", "theta", "radius", "v_pref")
                agents = [[float(getattr(a, field)) for field in fields] for a in (sim.robot, *sim.humans)]
                initial_state = state_digest(agents[0], agents[1:])
                initial_observation = sha256(np.asarray(obs, dtype="<f4").tobytes()).hexdigest()
                initial = float(np.linalg.norm(obs[:2] - obs[4:6]))
                travel = 0.0
                overlaps = discomfort = steps = 0
                minimum = float("inf")
                task_return = 0.0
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
                    if terminated or truncated:
                        break
                dt = env.env.config.env.time_step
                final = float(np.linalg.norm(obs[:2] - obs[4:6]))
                rows.append({
                    "effective_seed": int(sim.rand_seed),
                    "scenario_case": env.start_case,
                    "initial_observation_sha256": initial_observation,
                    "initial_state_sha256": initial_state,
                    "success": bool(info["success"]), "collision": bool(info["collided"]),
                    "timeout": bool(info["timeout"]), "terminated": terminated, "truncated": truncated,
                    "normalized_goal_progress": (initial - final) / max(initial, 1e-9),
                    "discomfort_steps": int(discomfort), "discomfort_seconds": float(discomfort * dt),
                    "geometric_overlap_steps": int(overlaps), "minimum_clearance_m": minimum,
                    "navigation_seconds": steps * dt if info["success"] else None,
                    "path_efficiency": initial / travel if travel and info["success"] else None,
                    "steps": steps, "simulator_return": task_return,
                })
        finally:
            env.close()
        return rows

    return isolated_evaluation(model, run)
