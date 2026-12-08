"""Run identical simulator and SAC probes in separate processes for CARD-X and CARD++."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys


REWARD = """def compute_dense_reward(self, action, obs):
    return obs[0] - self.pre_obs[0] + 0.1 * action[1]
"""


def probe(reference):
    import numpy as np
    import torch
    from stable_baselines3 import SAC

    if reference:
        from card_plus.dataset.numeric_reward import compile_numeric_reward
        from research.gate1_v3.phase_0_6.pilot_checkpoint import (
            PilotEnvironment, advance, evaluate_pilot as evaluate, fingerprint,
            replay_fingerprint, rng_state, simulator_fingerprint,
        )
    else:
        from cardx.reward import compile_numeric_reward
        from cardx.checkpoint import (
            PilotEnvironment, advance, fingerprint, replay_fingerprint, rng_state, simulator_fingerprint,
        )
        from cardx.evaluation import evaluate

    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    observed = []
    action_rng = np.random.default_rng(31)
    for phase, seed in (("train", 1), ("val", 980017), ("train", 7), ("val", 980018)):
        reward = compile_numeric_reward(REWARD) if seed in (7, 980018) else None
        env = PilotEnvironment(phase, seed, reward)
        try:
            obs, _ = env.reset()
            trace = [(obs, simulator_fingerprint(env))]
            for _ in range(250):
                action = action_rng.uniform(-1, 1, 2).astype(np.float32)
                obs, value, terminated, truncated, info = env.step(action)
                trace.append((obs, value, terminated, truncated, info, simulator_fingerprint(env)))
                if terminated or truncated:
                    break
            observed.append({"phase": phase, "seed": seed, "steps": len(trace)-1, "sha256": fingerprint(trace)})
        finally:
            env.close()

    env = PilotEnvironment("train", 33, compile_numeric_reward(REWARD))
    env.env.max_episode_steps = 9
    try:
        model = SAC("MlpPolicy", env, device="cpu", seed=33, buffer_size=128, batch_size=8, learning_starts=4)
        states = []
        def snapshot(model):
            states.append({
                "parameters": fingerprint(model.get_parameters()),
                "entropy": fingerprint(model.log_ent_coef),
                "replay": replay_fingerprint(model.replay_buffer),
                "rng": fingerprint(rng_state()),
                "environment": simulator_fingerprint(env),
                "observation": fingerprint(model._last_obs),
                "updates": model._n_updates,
            })
        advance(model, 45, horizon=45, after_update=snapshot)
        rows, _ = evaluate(model, 980017, 2)
        for row in rows:
            for label in ("scenario_case","initial_observation_sha256","initial_state_sha256"):
                row.pop(label, None)
    finally:
        env.close()
    return {"trajectories": observed, "learner_states": states, "validation": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--probe", choices=("reference","cardx"))
    args = parser.parse_args()
    if args.probe:
        print(json.dumps(probe(args.probe == "reference"), sort_keys=True, allow_nan=False))
        return
    if args.reference is None or args.report is None:
        parser.error("--reference and --report are required")
    config = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    config.pop("PYTHONPATH", None)
    command = [sys.executable, str(Path(__file__).resolve()), "--probe"]
    own = json.loads(subprocess.check_output(command + ["cardx"], env=config))
    config["PYTHONPATH"] = str(args.reference.resolve())
    original = json.loads(subprocess.check_output(command + ["reference"], env=config))
    matched = {key: own[key] == original[key] for key in own}
    report = {
        "reference_revision": subprocess.check_output(["git", "-C", str(args.reference), "rev-parse", "HEAD"],text=True).strip(),
        "matched": matched, "trajectory_probes": own["trajectories"],
        "learner_checkpoints_compared": len(own["learner_states"]),
        "learner_states_sha256": sha256(json.dumps(own["learner_states"],sort_keys=True).encode()).hexdigest(),
        "validation_cases": len(own["validation"]),
    }
    if not all(matched.values()):
        for key in matched:
            if not matched[key]:
                report[key + "_mismatch"] = {"cardx": own[key], "reference": original[key]}
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if not all(matched.values()):
        raise SystemExit(f"Parity mismatch: {matched}")
    print(json.dumps(matched))


if __name__ == "__main__":
    main()
