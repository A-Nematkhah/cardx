from pathlib import Path

from time import perf_counter

from cardx.config import Config

from cardx.experience.paired import PairedReplay, reward_specs

from cardx.h2.population import _train_bound_stage, load_pool

from cardx.h4.contracts import parse_modular_spec

from cardx.h4.integration import ModularEventAwareReward

from cardx.h4.trajectory_screen import digest

from cardx.integrated.architecture_a import PREFIX, SLOTS

from cardx.integrated.architecture_a_worker import plan


def engineering_plan(cfg, triplet, ages, warmup):
    """Two frontiers, fixed triplet and cohort. No development or verification dispatch."""
    base = plan(cfg, triplet)
    if (
        cfg["schedule"] != "short"
        or type(ages) is not list
        or len(ages) != 2
        or any(type(a) is not int for a in ages)
        or not 1 <= ages[0] < ages[1] <= 50_000
        or type(warmup) is not int
        or not 256 <= warmup <= PREFIX
    ):
        raise ValueError("Invalid bounded engineering schedule")
    private = cfg["method"].startswith("I")
    capacity = warmup + ages[-1] * (1 if private else len(SLOTS))
    from cardx.integrated.architecture_a_worker import ROW_BYTES

    return dict(
        base,
        ages=ages,
        warmup=warmup,
        capacity=capacity,
        replay_allocation=capacity * (len(SLOTS) if private else 1) * ROW_BYTES,
        payloads=[(warmup * (len(SLOTS) if private else 1) + age * len(SLOTS)) * ROW_BYTES for age in ages],
    )


def stage_setup(approval):
    manifest = approval["manifest"]
    cfg = manifest["budget"]["profile"]
    seeds = cfg["seeds"]["registry"]["1"]
    specs = reward_specs(manifest["triplet"])
    rewards = {
        cid: ModularEventAwareReward(
            parse_modular_spec(manifest["triplet"][cid]), reward_id=specs[cid].reward_id
        )
        for cid in SLOTS
    }
    configs = {
        cid: Config(
            seed=seeds["network_seed"],
            steps=manifest["ages"][-1],
            checkpoint_every=manifest["ages"][0],
            shard_size=500,
            threads=1,
            validation_seed=seeds["validation_seed"],
            validation_episodes=cfg["development"],
            environment_profile=cfg["environment"],
            sac_profile="explicit-sb3-2.9",
        )
        for cid in SLOTS
    }
    options = dict(
        campaign=digest(approval),
        contract=cfg["motion"]["contract"],
        capacity=manifest["capacity"],
        method=cfg["method"],
    )
    auth = dict(
        authorization_sha256=digest(approval),
        warmup_seed=cfg["seeds"]["warmup_seed"],
        modular_by_candidate={cid: dict(identity=rewards[cid].identity) for cid in SLOTS},
        candidate_configs={cid: dict(horizon=manifest["ages"][-1], scenario=seeds) for cid in SLOTS},
    )
    return auth, specs, rewards, configs, options


def _stage(root, approval, *, prior, target, previous, attempt, prefix_rows=None):
    auth, specs, rewards, configs, options = stage_setup(approval)
    warmup = 0 if prior else approval["manifest"]["warmup"]
    if prior:
        if prefix_rows is not None:
            raise ValueError("A resumed replay cannot import a second prefix")
        # The caller must validate the journal's settled receipt before reaching this load.
        if (
            previous["total"] != approval["manifest"]["warmup"] + len(SLOTS) * prior
            or previous["step"] != prior
            or set(previous["members"]) != set(SLOTS)
        ):
            raise ValueError("Invalid continuation frontier")
        replay_started = perf_counter()
        group = load_pool(
            Path(previous["path"]),
            previous["sha256"],
            campaign=options["campaign"],
            contract=options["contract"],
        )
        group.restore(specs, **options)
        if group.total != previous["total"]:
            raise ValueError("Replay counter disagrees with settled stage")
    else:
        group = PairedReplay(
            specs, seed=auth["candidate_configs"][SLOTS[0]]["scenario"]["learner_seed"], **options
        )
        if prefix_rows is not None:
            from cardx.experience.population import EVENTS

            if len(prefix_rows) != warmup:
                raise ValueError("Wrong imported prefix size")
            for row in prefix_rows:
                group.append(
                    "warmup",
                    row["obs"],
                    row["action"],
                    row["replay_action"],
                    row["next_obs"],
                    {key: row[key].item() for key in EVENTS},
                )
            warmup = 0  # Imported data costs no new physical interactions.
    replay_restore_seconds = perf_counter() - replay_started if prior else 0.0
    receipt = _train_bound_stage(
        root,
        auth,
        SLOTS,
        prior,
        target,
        previous,
        warmup,
        configs,
        group,
        rewards.__getitem__,
        attempt,
        paired=True,
    )
    receipt["replay_restore_seconds"] = replay_restore_seconds
    return receipt
