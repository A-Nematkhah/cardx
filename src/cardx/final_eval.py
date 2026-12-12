"""Evaluate a frozen development selection against an operator-supplied reserve."""
import argparse
from pathlib import Path

from cardx.checkpoint import PilotEnvironment, restore_checkpoint, restore_rng, rng_state
from cardx.discovery_artifacts import load, sealed
from cardx.discovery_config import Experiment
from cardx.evaluation import evaluate
from cardx.recording import checkpoint_link
from cardx.run import _reward_and_identity, _settings, deterministic_cpu
from cardx.scenarios import CASE_SIZES, Reservation, check_isolation
from cardx.transitions import read_json
from cardx.resources import current_attempt


def confirm(root, panel, out):
    if out.resolve().is_relative_to(root.resolve()):
        raise ValueError("Final evaluation output must be outside the discovery run")
    chosen = load(root / "final_selection.json")
    if chosen["status"] != "SELECTED":
        raise ValueError("No frozen eligible candidate")
    cfg = Experiment.from_dict(load(root / "manifest.json")["configuration"])
    if set(panel) != {"seed", "start_case", "episodes"} or any(type(v) is not int for v in panel.values()):
        raise ValueError("Expected integer seed, start_case and episodes")
    seed, start, count = (panel[k] for k in ("seed", "start_case", "episodes"))
    if seed < 0 or start < 0 or count < 1 or start + count > CASE_SIZES["val"]:
        raise ValueError("Final reservation would wrap or is invalid")
    check_isolation({
        "train": [Reservation("train", value, 0, cfg.steps + 1, CASE_SIZES["train"]) for value in cfg.seeds],
        "validation": [Reservation("val", cfg.validation_seed, cfg.validation_start_case,
                                   cfg.validation_episodes, CASE_SIZES["val"])],
        "final": [Reservation("val", seed, start, count, CASE_SIZES["val"])],
    })
    if current_attempt() is not None:
        raise PermissionError("Final evaluation is unavailable in a bounded development attempt")
    if out.exists():
        raise FileExistsError(out)
    saved_rng = rng_state()
    results = []
    try:
        with deterministic_cpu(cfg.threads):
            for value in cfg.seeds:
                run = root / "iterations" / chosen["candidate"] / "training" / f"seed_{value}"
                config, source, expected, mode, reward_id = _settings(run)
                reward, identity, _, _ = _reward_and_identity(config, source, reward_mode=mode, reward_id=reward_id)
                if identity != expected:
                    raise ValueError("Incompatible frozen learner identity")
                path, cursor = checkpoint_link(run)
                if cursor["step"] != cfg.steps:
                    raise ValueError("Incomplete learner checkpoint")
                env = PilotEnvironment("train", config.seed, reward)
                try:
                    model = restore_checkpoint(path, env, identity)
                    rows, seconds = evaluate(model, seed, count, start_case=start)
                finally:
                    env.close()
                results.append({"training_seed": value, "wall_seconds": seconds, "episodes": rows,
                                "environment_steps": sum(row["steps"] for row in rows)})
    finally:
        restore_rng(saved_rng)
    sealed(out, {"candidate": chosen["candidate"], "panel": panel, "results": results})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if current_attempt() is not None:
        raise PermissionError("Final panel is unavailable in a bounded development attempt")
    confirm(args.run, read_json(args.panel), args.out)


if __name__ == "__main__":
    main()
