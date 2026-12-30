"""Offline-only plan for the Native SAC and handwritten reward controls from A7."""

import argparse
import json

from cardx.config import Config
from cardx.environment_profile import H10, environment_contract
from cardx.h2.contracts import DEV_EPISODES
from cardx.h4.handwritten import handwritten_reward, handwritten_spec
from cardx.h4.trajectory_screen import digest, examples, screen
from cardx.integrated.seed_blocks import MAX_BLOCKS, allocation
from cardx.learner import resolved_sac
from cardx.run import _resolve_reward
from cardx.scenarios import CASE_SIZES, Reservation, check_isolation


AGES = (50_000, 100_000, 300_000)
HORIZON = 200


def design(blocks):
    blocks = list(blocks)
    if (not blocks or any(type(block) is not int or not 5 <= block <= MAX_BLOCKS for block in blocks)
            or len(set(blocks)) != len(blocks)):
        raise ValueError("Use distinct baseline blocks from 5 through 100")

    spec = handwritten_spec()
    shaped = handwritten_reward()
    diagnostic = screen(spec)
    if diagnostic["veto"]:
        raise ValueError("Handwritten comparator failed the frozen trajectory screen")
    native, native_digest, native_kind, native_meta = _resolve_reward(None, "native", None)
    if native is not None or native_kind != "native":
        raise ValueError("Native comparator must use the environment reward")
    examples_scalar = {
        name: shaped.evaluate_scalar(*examples()[name][-1])
        for name in ("safe", "collision", "both", "freeze")
    }

    schedule = {}
    partitions = {"train": [], "development": []}
    for block in blocks:
        seeds = allocation(H10, block)["registry"]["1"]
        # Standalone SAC uses Config.seed for both model initialization and train resets.
        cfg = Config(seed=seeds["train_env_seed"], steps=AGES[-1], checkpoint_every=AGES[0],
                     shard_size=500, threads=1, validation_seed=seeds["validation_seed"],
                     validation_episodes=DEV_EPISODES, sac_profile="explicit-sb3-2.9")
        partitions["train"].append(Reservation("train", cfg.seed, 0, cfg.steps + 1, CASE_SIZES["train"]))
        partitions["development"].append(Reservation("val", cfg.validation_seed, cfg.validation_start_case,
                                                    cfg.validation_episodes, CASE_SIZES["val"]))
        learner = resolved_sac(cfg)
        schedule[str(block)] = dict(configuration=cfg.fields(), learner=learner,
                                    development=dict(seed=cfg.validation_seed, start_case=cfg.validation_start_case,
                                                     episodes=cfg.validation_episodes, horizon=HORIZON))

    per_arm = dict(training=AGES[-1], evaluation=len(AGES) * DEV_EPISODES * HORIZON,
                   nominal_updates=max(0, AGES[-1] - learner["kwargs"]["learning_starts"])
                   * learner["kwargs"]["gradient_steps"])
    body = dict(version="A7_STANDALONE_BASELINES_V1", offline_only=True, live_authorized=False,
                environment=H10, environment_contract=environment_contract(H10),
                arms=dict(native=dict(sha256=native_digest, **native_meta),
                          handwritten=dict(spec=spec, identity=shaped.identity)),
                blocks=schedule, development_ages=list(AGES), seed_intervals=check_isolation(partitions),
                projected_cost_per_arm=per_arm,
                projected_cost_total={key: 2 * len(blocks) * cost for key, cost in per_arm.items()},
                synthetic_rewards=examples_scalar, trajectory_screen=diagnostic)
    return dict(body=body, sha256=digest(body))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blocks", nargs="+", type=int)
    parser.add_argument("--pipeline", action="store_true", help="Emit a configuration for cardx pipeline")
    args = parser.parse_args()
    output = design(args.blocks)
    if args.pipeline:
        from cardx.integrated.baseline_pipeline import pipeline_config

        output = pipeline_config(output)
    print(json.dumps(output, indent=2, sort_keys=True, allow_nan=False))
