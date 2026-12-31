"""Shared controller for standalone SAC, paired populations and search."""

from pathlib import Path

from cardx.auth_seal import seal_authorization
from cardx.config import Config
from cardx.environment_profile import H10
from cardx.files import file_sha256
from cardx.h4.handwritten import HANDWRITTEN_MODE, handwritten_spec
from cardx.h4.trajectory_screen import examples
from cardx.integrated import population_pipeline, providers, search_pipeline
from cardx.resources import BUCKETS, BudgetExceeded, BudgetJournal
from cardx.run import _resolve_reward
from cardx.scenarios import canonical_digest
from cardx.transitions import read_json, write_json, writer_lock

VERSION = "A7_BASELINE_PIPELINE_V1"
REWARD_MODES = {"native": "native", "handwritten": HANDWRITTEN_MODE}


def pipeline_config(design):
    """Wrap the A7 planning receipt with offline execution limits."""
    plan = design["body"]
    total = plan["projected_cost_total"]
    reconstruction = sum(block["development"]["horizon"] for block in plan["blocks"].values())
    return dict(
        version=VERSION,
        mode="offline",
        design=design,
        limits=dict(
            train_probe=total["training"],
            development=total["evaluation"],
            reconstruction=len(REWARD_MODES) * (len(plan["development_ages"]) - 1) * reconstruction,
        ),
    )


def _operations(manifest):
    if manifest.get("mode") != "offline" or manifest.get("version") not in (
        VERSION,
        population_pipeline.VERSION,
        search_pipeline.VERSION,
    ):
        raise ValueError("The A7 pipeline accepts only offline manifests")
    limits = manifest["limits"]
    if set(limits) != set(BUCKETS) or any(type(v) is not int or v < 0 for v in limits.values()):
        raise ValueError("Invalid pipeline budget limits")
    if "fixture_backend" in manifest and manifest["version"] != search_pipeline.VERSION:
        raise ValueError("Fixture backend requires search")
    if manifest["version"] == population_pipeline.VERSION:
        return population_pipeline.population_operations(manifest)
    if manifest["version"] == search_pipeline.VERSION:
        return search_pipeline.inputs(manifest)
    design = manifest["design"]
    plan = design["body"]
    if (
        canonical_digest(plan) != design["sha256"]
        or plan["version"] != "A7_STANDALONE_BASELINES_V1"
        or plan["environment"] != H10
        or plan["offline_only"] is not True
        or plan["live_authorized"] is not False
    ):
        raise ValueError("Invalid offline baseline design binding")

    native = _resolve_reward(None, "native", None)
    handwritten = _resolve_reward(None, HANDWRITTEN_MODE, None)
    if plan["arms"] != dict(
        native=dict(sha256=native[1], **native[3]),
        handwritten=dict(spec=handwritten_spec(), identity=handwritten[3]),
    ):
        raise ValueError("Baseline reward identity differs")
    reward_digests = {"native": native[1], "handwritten": handwritten[1]}

    ages = plan["development_ages"]
    if (
        not ages
        or any(type(age) is not int or age <= 0 for age in ages)
        or sorted(set(ages)) != ages
        or not plan["blocks"]
    ):
        raise ValueError("Invalid baseline stage schedule")
    operations = {}
    for block, settings in sorted(plan["blocks"].items(), key=lambda item: int(item[0])):
        if (
            not block.isascii()
            or not block.isdecimal()
            or str(int(block)) != block
            or not 5 <= int(block) <= 100
        ):
            raise ValueError("Invalid baseline block identifier")
        cfg = Config(**settings["configuration"])
        panel = settings["development"]
        horizon = panel["horizon"]
        if (
            cfg.environment_profile != H10
            or cfg.steps != ages[-1]
            or type(horizon) is not int
            or not 1 <= horizon <= 200
            or panel
            != dict(
                seed=cfg.validation_seed,
                start_case=cfg.validation_start_case,
                episodes=cfg.validation_episodes,
                horizon=horizon,
            )
        ):
            raise ValueError("Development panel disagrees with learner configuration")
        learner = settings["learner"]
        starts = learner["kwargs"]["learning_starts"]
        if type(starts) is not int or starts < 0 or learner["kwargs"]["gradient_steps"] != 1:
            raise ValueError("A7 standalone baselines require the one-update SAC schedule")
        for arm, mode in REWARD_MODES.items():
            prior, parent = 0, None
            for age in ages:
                prefix = f"b{block}-{arm}-{age}"
                train, develop = prefix + "-train", prefix + "-development"
                operations[train] = dict(
                    arm=arm,
                    block=block,
                    mode=mode,
                    age=age,
                    prior=prior,
                    parent=parent,
                    reward_sha256=reward_digests[arm],
                    seed=cfg.seed,
                    starts=starts,
                    maxima=dict(train_probe=age - prior, development=0, reconstruction=min(prior, horizon)),
                )
                operations[develop] = dict(
                    arm=arm,
                    block=block,
                    age=age,
                    checkpoint=train,
                    panel=panel,
                    maxima=dict(train_probe=0, development=panel["episodes"] * horizon, reconstruction=0),
                )
                prior, parent = age, train
    return operations


def _checkpoint_path(root, key):
    return root / "operations" / f"{key}.checkpoint.json"


def _load_checkpoint(root, key, receipt):
    path = _checkpoint_path(root, key)
    if not path.is_file() or file_sha256(path) != receipt.get("checkpoint_sha256"):
        raise ValueError(f"Missing or changed fixture checkpoint: {key}")
    return read_json(path)


def _record_fixture_usage(attempt, **counts):
    for bucket, count in counts.items():
        if count:
            attempt.progress.grant(attempt, bucket, count)
            attempt.used[bucket] = count


def _fixture_operation(root, key, spec, receipts, attempt):
    """Produce explicit synthetic results and charges without constructing a learner or environment."""
    if "panel" in spec:
        checkpoint = _load_checkpoint(root, spec["checkpoint"], receipts[spec["checkpoint"]])
        panel = spec["panel"]
        steps = panel["episodes"] * min(2, panel["horizon"])
        _record_fixture_usage(attempt, development=steps)
        attempt.mark_committed(development=steps)
        return dict(
            checkpoint=spec["checkpoint"],
            checkpoint_age=checkpoint["age"],
            panel=panel,
            fixture_episodes=panel["episodes"],
            fixture_steps=steps,
        )

    parent = spec["parent"]
    if parent:
        previous = _load_checkpoint(root, parent, receipts[parent])
        if (previous["age"], previous["seed"], previous["reward_sha256"]) != (
            spec["prior"],
            spec["seed"],
            spec["reward_sha256"],
        ):
            raise ValueError("Fixture continuation checkpoint identity differs")
    reward, checksum, _, _ = _resolve_reward(None, spec["mode"], None)
    raw_reward = -0.25
    selected_reward = raw_reward if reward is None else reward.evaluate_scalar(*examples()["safe"][0])
    updates = max(0, spec["age"] - spec["starts"]) - max(0, spec["prior"] - spec["starts"])
    _record_fixture_usage(
        attempt, train_probe=spec["maxima"]["train_probe"], reconstruction=spec["maxima"]["reconstruction"]
    )
    if updates:
        attempt.begin_updates(updates)
        attempt.update_iterations_completed = updates
    checkpoint = _checkpoint_path(root, key)
    write_json(
        checkpoint,
        dict(
            fixture_only=True,
            age=spec["age"],
            seed=spec["seed"],
            reward_sha256=checksum,
            parent=receipts[parent]["checkpoint_sha256"] if parent else None,
            fixture_updates=max(0, spec["age"] - spec["starts"]),
        ),
    )
    attempt.mark_committed(train_probe=spec["maxima"]["train_probe"])
    return dict(
        checkpoint_sha256=file_sha256(checkpoint),
        checkpoint_age=spec["age"],
        restored_from=parent,
        fixture_reward_sample=selected_reward,
    )


def _perform(root, key, spec, journal, receipts, backend=None):
    path = root / "operations" / f"{key}.json"
    artifact = (
        population_pipeline.artifact_path(root, key, spec)
        if "artifact" in spec
        else _checkpoint_path(root, key)
    )
    if path.exists() or artifact.exists():
        raise ValueError(f"Orphan operation requires reconciliation: {key}")
    with journal.reserve(
        key,
        maxima=spec["maxima"],
        metadata=dict(purpose=key, spec_sha256=canonical_digest(spec)),
        durable_progress=True,
        update_limit=spec.get("updates"),
        runtime_guard=backend.guard if backend else None,
    ) as attempt:
        if spec.get("kind") == "search-proposal":
            receipt = search_pipeline.proposal_receipt(spec, root, key, backend)
        elif spec.get("kind") == "search-record":
            receipt = spec["record"]
        elif backend:
            receipt = backend.execute(root, key, spec, receipts, attempt)
            backend.guard(boundary=True)
        elif spec.get("kind") == "verification":
            selected = receipts["search-lock"]["selection"]
            population_pipeline.verify_artifact(
                root, selected["checkpoint"], {"artifact": "replay.pkl"}, receipts[selected["checkpoint"]]
            )
            if spec["environment"].startswith("fixture-gazebo-"):
                from cardx.gazebo_fixture import panel_stats
                from cardx.h4.contracts import parse_modular_spec
                from cardx.h4.integration import ModularEventAwareReward

                reward = ModularEventAwareReward(parse_modular_spec(selected["spec"]))
                scores, telemetry = panel_stats(reward, spec["episodes"], 89000)
                steps = telemetry["steps"]
            else:
                scores = None
                steps = 2 * spec["episodes"]
                _record_fixture_usage(attempt, development=steps)
            attempt.mark_committed(development=steps)
            receipt = dict(
                fixture_only=True,
                episodes=spec["episodes"],
                steps=steps,
                lock_sha256=spec["lock_sha256"],
                checkpoint_sha256=selected["checkpoint_sha256"],
            )
            if scores is not None:
                receipt.update(scripted_scores=scores, fixture_backend=spec["environment"])
        elif "artifact" in spec:
            receipt = population_pipeline.population_operation(root, key, spec, receipts, attempt)
        elif spec.get("kind") == "population-development":
            receipt = population_pipeline.development_operation(root, spec, receipts, attempt)
        else:
            receipt = _fixture_operation(root, key, spec, receipts, attempt)
        write_json(path, receipt)
        attempt.receipt_sha256 = file_sha256(path)
    return receipt


def _report(root, journal, receipts, status, *, physical=False):
    state = journal.snapshot()
    report = dict(
        status=status,
        fixture_only=True,
        real_interactions=0,
        real_optimizer_steps=0,
        api_calls=sum(x.get("api_calls", 0) for x in receipts.values()),
        fixture_attempted=state["attempted"],
        fixture_committed=state["committed"],
        fixture_updates=sum(row["updates_completed"] for row in state["settlements"].values()),
        operations=receipts,
    )
    if "search-lock" in receipts:
        report["search"] = receipts["search-lock"]
        if "verification" in receipts:
            report["verification"] = receipts["verification"]
    if physical and status == "COMPLETE" and "search-lock" not in receipts:
        panels = {
            key.split("-")[1]: row["panel"]
            for key, row in receipts.items()
            if key.endswith("-100000-train-development") and "panel" in row
        }
        if set(panels) == {"Im", "Pm"}:
            deltas = {
                cid: (row["clean"] - panels["Im"][cid]["clean"]) / row["episodes"]
                for cid, row in panels["Pm"].items()
            }
            report["paired_100k"] = dict(
                clean_rate_pm_minus_im=deltas, block_mean=sum(deltas.values()) / len(deltas)
            )
    if physical:
        report.update(
            fixture_only=False,
            physical_attempted=report.pop("fixture_attempted"),
            physical_committed=report.pop("fixture_committed"),
            real_optimizer_steps=report.pop("fixture_updates"),
        )
        report["real_interactions"] = sum(report["physical_attempted"].values())
    write_json(root / "report.json", report)
    return report


def run_pipeline(root, manifest, *, resume=False):
    if manifest.get("source") == "http":
        raise PermissionError("HTTP proposals require separate physical authorization")
    return _run_schedule(root, manifest, _operations(manifest), resume=resume)


def _run_schedule(root, manifest, operations, *, resume=False, backend=None):
    binding = dict(manifest=manifest, controller_sha256=file_sha256(__file__))
    if manifest.get("fixture_backend"):
        from cardx import gazebo, gazebo_fixture
        binding.update(adapter=file_sha256(gazebo.__file__), fixture=file_sha256(gazebo_fixture.__file__))
    if backend:
        binding["physical_approval"] = backend.binding
    journal_binding = None
    searching = manifest["version"] == search_pipeline.VERSION
    if manifest["version"] != VERSION:
        binding["population_sha256"] = file_sha256(population_pipeline.__file__)
        if searching:
            binding["search_sha256"] = file_sha256(search_pipeline.__file__)
            cfg, batches = operations
            update_ceiling = (
                manifest["updates"] if backend else len(batches) * sum(count**2 for _, count in cfg["stages"])
            )
        else:
            update_ceiling = sum(spec.get("updates", 0) for spec in operations.values())
        journal_binding = seal_authorization(
            dict(
                fixture_only=backend is None,
                run_sha256=canonical_digest(binding),
                interaction_limits=manifest["limits"],
                replay_mode="LARES_POPULATION_V1",
                attempted_gradient_update_ceiling=update_ceiling,
            )
        )
    root = Path(root)
    if not resume:
        root.mkdir(parents=True, exist_ok=False)
    with writer_lock(root):
        config_path = root / "pipeline.json"
        if resume:
            if canonical_digest(read_json(config_path)) != canonical_digest(binding):
                raise ValueError("Existing run belongs to another pipeline manifest")
        else:
            write_json(config_path, binding)
            (root / "operations").mkdir()
        journal = BudgetJournal(root / "ledger", manifest["limits"], sealed_authorization=journal_binding)
        state = journal.snapshot()
        history = list(state["reservations"])
        if state["unknown_reserved"] or any(
            row["status"] != "complete" for row in state["settlements"].values()
        ):
            raise ValueError("Unsettled or unexpected operations require reconciliation")
        receipts = {}
        expected_files = set()
        schedule = iter(
            search_pipeline.schedule(manifest, operations, receipts) if searching else operations.items()
        )
        for key in history:
            upcoming = next(schedule, None)
            if upcoming is None or upcoming[0] != key:
                raise ValueError("Unexpected settled operation order")
            _, spec = upcoming
            path = root / "operations" / f"{key}.json"
            if (
                state["reservations"][key] != spec["maxima"]
                or state["metadata"][key]["spec_sha256"] != canonical_digest(spec)
                or not path.is_file()
                or file_sha256(path) != state["settlements"][key]["receipt_sha256"]
            ):
                raise ValueError(f"Changed settled receipt: {key}")
            receipt = read_json(path)
            expected_files.add(path.name)
            if "artifact" in spec:
                if backend and "arm" in spec:
                    backend.verify(root, key, spec, receipt)
                else:
                    expected_files.add(population_pipeline.verify_artifact(root, key, spec, receipt).name)
                settlement = state["settlements"][key]
                if settlement["updates_started"] != spec.get("updates", 0) or settlement[
                    "updates_completed"
                ] != spec.get("updates", 0):
                    raise ValueError(f"Changed population update count: {key}")
            elif "panel" not in spec and "kind" not in spec:
                if backend:
                    backend.verify(root, key, spec, receipt)
                else:
                    _load_checkpoint(root, key, receipt)
                expected_files.add(_checkpoint_path(root, key).name)
            receipts[key] = receipt
        if {path.name for path in (root / "operations").iterdir()} != expected_files:
            raise ValueError("Orphan operation files require reconciliation")

        def halted():
            return not searching and any(
                (r.get("decision") or {}).get("action") == "HARM_STOP" for r in receipts.values()
            )

        for key, spec in schedule:
            if halted():
                return _report(root, journal, receipts, "HARM_STOP", physical=backend is not None)
            if (root / "STOP").exists():
                return _report(root, journal, receipts, "PAUSED", physical=backend is not None)
            if spec.get("kind") == "search-proposal" and manifest["source"] == "manual":
                if not providers.manual_ready(root, key, spec["request"]["prompt"]):
                    return _report(root, journal, receipts, "AWAITING_RESPONSE", physical=backend is not None)
            try:
                extras = {"backend": backend} if backend else {}
                receipts[key] = _perform(root, key, spec, journal, receipts, **extras)
            except BudgetExceeded:
                _report(
                    root,
                    journal,
                    receipts,
                    "RESOURCE_OR_BUDGET_STOP" if backend else "BUDGET_STOP",
                    physical=backend is not None,
                )
                raise
        return _report(
            root,
            journal,
            receipts,
            receipts.get("search-lock", {}).get("status", "HARM_STOP" if halted() else "COMPLETE"),
            physical=backend is not None,
        )
