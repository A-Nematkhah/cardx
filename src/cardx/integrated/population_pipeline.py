"""Paired operation plans, common prefix validation and offline execution."""

from types import SimpleNamespace

import numpy as np

from cardx.checkpoint import rng_state
from cardx.experience.paired import PairedReplay, reward_specs
from cardx.experience.population import EVENTS
from cardx.files import atomic_output, file_sha256
from cardx.h2.population import load_pool, run_cycles, save_pool
from cardx.integrated.architecture_a import SLOTS, decide, profile
from cardx.integrated.architecture_a_fixture import _fact, synthetic_panel
from cardx.integrated.architecture_a_physical import engineering_plan
from cardx.integrated.architecture_a_worker import plan as stage_plan
from cardx.resources import account_step
from cardx.scenarios import canonical_digest

VERSION = "A7_POPULATION_PIPELINE_V1"


def read_prefix(path, receipt, rows, seed):
    if receipt["seed"] != seed or receipt["rows"] != rows or file_sha256(path) != receipt["sha256"]:
        raise ValueError("Shared prefix receipt mismatch")
    data = np.load(path, allow_pickle=False)
    if (
        len(data) != rows
        or not np.array_equal(data["id"], np.arange(rows))
        or not np.all(data["source"] == -1)
        or not np.all(data["generation"] == 1)
    ):
        raise ValueError("Shared prefix provenance mismatch")
    return data


def population_config(triplet, *, block=5, ages=(2, 4), warmup=256, with_development=False):
    """Produce a small engineering fixture, independent of the pilot protocol."""
    manifest = dict(
        version=VERSION, mode="offline", block=block, ages=list(ages), warmup=warmup, triplet=triplet
    )
    if with_development:
        manifest["with_development"] = True
    operations = population_operations(manifest)
    manifest["limits"] = {
        key: sum(spec["maxima"][key] for spec in operations.values())
        for key in ("train_probe", "development", "reconstruction")
    }
    return manifest


def population_operations(manifest):
    block, ages, warmup = manifest["block"], manifest["ages"], manifest["warmup"]
    physical = manifest["mode"] == "physical"
    plans = {
        arm: stage_plan(profile(arm, "pilot", block), manifest["triplet"])
        if physical
        else engineering_plan(profile(arm, "short", block), manifest["triplet"], ages, warmup)
        for arm in ("Im", "Pm")
    }
    prefix = f"b{block}-prefix"
    operations = {
        prefix: dict(
            artifact="prefix.npy",
            plan=plans["Pm"],
            maxima=dict(train_probe=warmup, development=0, reconstruction=0),
        )
    }
    order = ("Pm", "Im") if physical and block == 3 else ("Im", "Pm")
    for arm in order:
        plan = plans[arm]
        prior, parent = 0, None
        for age in ages:
            key = f"b{block}-{arm}-{age}-train"
            steps = len(SLOTS) * (age - prior)
            operations[key] = dict(
                artifact="replay.pkl",
                plan=plan,
                arm=arm,
                age=age,
                prior=prior,
                parent=parent,
                prefix=prefix,
                updates=len(SLOTS) * steps,
                maxima=dict(
                    train_probe=steps,
                    development=0,
                    reconstruction=len(SLOTS) * (min(200, prior) if physical else prior),
                ),
            )
            if manifest.get("with_development"):
                cfg = plan["budget"]["profile"]
                operations[f"{key}-development"] = development_spec(
                    key, cfg, age, list(SLOTS), stage=ages.index(age) if physical else None
                )
            prior, parent = age, key
    return operations


def artifact_path(root, key, spec):
    return root / "operations" / f"{key}.{spec['artifact']}"


def verify_artifact(root, key, spec, receipt):
    path = artifact_path(root, key, spec)
    if not path.is_file() or file_sha256(path) != receipt.get("sha256"):
        raise ValueError(f"Missing or changed population artifact: {key}")
    return path


def prefix_rows(root, key, receipt, plan):
    seed = plan["budget"]["profile"]["seeds"]["warmup_seed"]
    if receipt.get("fixture_backend") != plan.get("fixture_backend"):
        raise ValueError("Shared prefix belongs to another environment")
    return read_prefix(root / "operations" / f"{key}.prefix.npy", receipt, plan["warmup"], seed)


def _new_group(plan, capacity, generation=1):
    cfg = plan["budget"]["profile"]
    specs = reward_specs(plan["triplet"])
    options = dict(
        method=cfg["method"],
        contract=plan.get("fixture_backend", cfg["motion"]["contract"]),
        capacity=capacity,
        campaign=canonical_digest(plan),
    )
    if generation != 1:
        options["campaign"] = canonical_digest(dict(plan=plan, generation=generation))
    return specs, options, cfg["seeds"]["registry"][str(generation)]


def _transition(plan, i, seed):
    if "fixture_backend" in plan:
        from cardx.gazebo_fixture import IDENTITY, fact
        if plan["fixture_backend"] != IDENTITY:
            raise ValueError("Unknown fixture contract")
        return fact(i, seed)
    return _fact(i, seed)


def _prefix(path, plan, attempt):
    rows = plan["warmup"]
    seed = plan["budget"]["profile"]["seeds"]["warmup_seed"]
    specs, options, _ = _new_group(plan, rows)
    replay = PairedReplay(specs, seed=seed, **options)
    for i in range(rows):
        account_step("train_probe")
        replay.append("warmup", *_transition(plan, i, seed))
    replay.validate_columns()
    with atomic_output(path) as output:
        np.save(output, replay.ring(SLOTS[0]).rows, allow_pickle=False)
    attempt.mark_committed(train_probe=rows)
    result = dict(seed=seed, rows=rows, sha256=file_sha256(path))
    if "fixture_backend" in plan:
        result["fixture_backend"] = plan["fixture_backend"]
    return result


def _fixture_stage(root, path, spec, receipts, attempt):
    plan, parent, prior = spec["plan"], spec["parent"], spec["prior"]
    specs, options, seeds = _new_group(plan, plan["capacity"], spec.get("generation", 1))
    active = spec.get("active", SLOTS)
    prefix = receipts[spec["prefix"]]
    if parent:
        previous = receipts[parent]
        replay = load_pool(
            root / "operations" / f"{parent}.replay.pkl",
            previous["sha256"],
            campaign=options["campaign"],
            contract=options["contract"],
        )
        replay.restore(specs, **options)
        if (
            previous["age"] != prior
            or replay.total != previous["replay_total"]
            or previous["prefix_sha256"] != prefix["sha256"]
        ):
            raise ValueError("Population continuation frontier differs")
    else:
        replay = PairedReplay(specs, seed=seeds["learner_seed"], **options)
        for row in prefix_rows(root, spec["prefix"], prefix, plan):
            replay.append(
                "warmup",
                row["obs"],
                row["action"],
                row["replay_action"],
                row["next_obs"],
                {key: row[key].item() for key in EVENTS},
            )

    previous_updates = receipts[parent]["fixture_cumulative_updates"] if parent else {}
    models = {
        cid: SimpleNamespace(num_timesteps=prior, _n_updates=previous_updates.get(cid, 0)) for cid in active
    }

    def collect(cid, model):
        account_step("train_probe")
        i = len(SLOTS) * model.num_timesteps + SLOTS.index(cid)
        replay.append(cid, *_transition(plan, i, seeds["train_env_seed"]))
        model.num_timesteps += 1

    def update(model, count):
        model._n_updates += count

    updates = run_cycles(
        models, {cid: rng_state() for cid in SLOTS}, replay, spec["age"], collect, update, attempt
    )
    source_counts = {}
    for cid in active:
        view = replay.views[cid]
        view.sample(64)
        source_counts[cid] = view.sample_counts.tolist()
    replay.validate_columns()
    return dict(
        sha256=save_pool(replay, path),
        age=spec["age"],
        arm=spec["arm"],
        replay_total=replay.total,
        fixture_update_deltas=updates,
        sample_counts=source_counts,
        fixture_cumulative_updates={cid: model._n_updates for cid, model in models.items()},
        prefix_sha256=prefix["sha256"],
        restored_from=parent,
    )


def development_spec(checkpoint, cfg, age, active, *, stage=None):
    episodes = cfg["development"]
    return dict(
        kind="population-development",
        checkpoint=checkpoint,
        active=active,
        age=age,
        decision_profile=cfg if stage is not None else None,
        stage=stage,
        panel=dict(
            environment=cfg["environment"],
            block=cfg["block_id"],
            development_seed=cfg["seeds"]["registry"]["1"]["validation_seed"],
            episodes=episodes,
            case_ids=list(range(episodes)),
            horizon=200,
        ),
        maxima=dict(train_probe=0, development=len(active) * episodes * 200, reconstruction=0),
    )


def development_operation(root, spec, receipts, attempt):
    key = spec["checkpoint"]
    checkpoint = receipts[key]
    verify_artifact(root, key, {"artifact": "replay.pkl"}, checkpoint)
    if "fixture_backend" in spec:
        from cardx.gazebo_fixture import panel_stats

        panel, telemetry = {}, {}
        rewards = reward_specs(spec["triplet"])
        for cid in spec["active"]:
            row, telemetry[cid] = panel_stats(rewards[cid], spec["panel"]["episodes"],
                                              spec["panel"]["development_seed"])
            panel[cid] = dict(row, age=spec["age"])
        steps = sum(row["steps"] for row in telemetry.values())
        attempt.mark_committed(development=steps)
        return dict(checkpoint=key, checkpoint_sha256=checkpoint["sha256"], panel=panel,
                    panel_identity=spec["panel"], fixture_steps=steps, telemetry=telemetry,
                    decision=decide(spec["decision_profile"], spec["stage"], spec["active"], panel))
    panel = synthetic_panel(spec["age"], spec["active"])
    cfg = spec["decision_profile"]
    decision = decide(cfg, spec["stage"], spec["active"], panel) if cfg is not None else None
    steps = 2 * sum(row["episodes"] for row in panel.values())
    for _ in range(steps):
        account_step("development")
    attempt.mark_committed(development=steps)
    return dict(
        checkpoint=key,
        checkpoint_sha256=checkpoint["sha256"],
        panel=panel,
        panel_identity=spec["panel"],
        fixture_steps=steps,
        decision=decision,
    )


def population_operation(root, key, spec, receipts, attempt):
    path = artifact_path(root, key, spec)
    if spec["artifact"] == "prefix.npy":
        return _prefix(path, spec["plan"], attempt)
    receipt = _fixture_stage(root, path, spec, receipts, attempt)
    if (
        attempt.used["train_probe"] != spec["maxima"]["train_probe"]
        or attempt.update_iterations_started != spec["updates"]
        or attempt.update_iterations_completed != spec["updates"]
    ):
        raise ValueError("Population stage counts differ from the reservation")
    attempt.mark_committed(train_probe=attempt.used["train_probe"])
    return receipt
