"""Offline physical controller checks. No CrowdNav steps or optimizer calls."""

from pathlib import Path

import pytest
from stable_baselines3 import SAC
from test_architecture_a_physical import TestEnvironment

from cardx import checkpoint, run
from cardx.h2 import population
from cardx.integrated import baseline_physical as physical
from cardx.integrated import baseline_pipeline as pipeline
from cardx.integrated import population_physical as worker
from cardx.integrated import population_pipeline as paired
from cardx.integrated import search_pipeline as search
from cardx.integrated.literature_fixture import proposals
from cardx.resources import account_step


def pair():
    return worker.physical_config(paired.population_config(proposals(1, floor_m=0.0)))


def generations(method="Pm"):
    return worker.physical_config(search.search_config(schedule="thin3", method=method))


def test_exact_physical_plans_and_denial(tmp_path):
    m = pair()
    assert m["limits"] == dict(train_probe=610000, development=48000, reconstruction=1200)
    assert m["updates"] == 1800000
    ops = physical.execution_plan(m)
    assert [ops[f"b5-{arm}-100000-train"]["plan"]["capacity"] for arm in ("Im", "Pm")] == [110000, 310000]
    for config in [m, generations(), generations("Im")]:
        assert physical.projection(config)["gradient_updates"] == config["updates"]
        with pytest.raises(PermissionError):
            physical.run_physical(tmp_path / "run", config, None)
        with pytest.raises(ValueError):
            physical.execution_plan(dict(config, updates=config["updates"] + 1))
    assert not (tmp_path / "run").exists()
    with pytest.raises(ValueError, match="Over budget"):
        worker.physical_config(search.search_config(schedule="full"))
    m = generations()
    assert m["limits"] == dict(train_probe=1360000, development=92000, reconstruction=1800)
    assert m["updates"] == 2550000
    receipts = {}
    it = search.schedule(m, physical.execution_plan(m), receipts)
    key, op = next(it)
    receipts[key] = search.proposal_receipt(op)
    assert next(it)[1]["maxima"]["train_probe"] == 10000
    assert next(it)[1]["updates"] == 450000


def synthetic_evaluation(model, seed, episodes, **kwargs):
    assert kwargs["frozen"] and kwargs["capture_events"]
    if episodes == 100:
        assert seed == 777 and "development_spec" not in kwargs
    rows = []
    for case in range(episodes):
        account_step("development")
        rows.append(
            dict(
                scenario_case=case,
                effective_seed=seed + case,
                steps=1,
                initial_state_sha256=str(case),
                initial_observation_sha256=str(case),
                clean_success=True,
                unsafe_episode=False,
                timeout=False,
                development_telemetry=dict(
                    weighted_sum={
                        t.component: 0.25 for t in getattr(kwargs.get("development_spec"), "components", ())
                    }
                ),
            )
        )
    return rows, 0.0


def shrink(op):
    # Materialize one synthetic transition per active learner per stage.
    if "artifact" not in op:
        return op
    plan = dict(op["plan"], capacity=270, warmup=256)
    if "arm" not in op:
        return dict(op, plan=plan, maxima=dict(op["maxima"], train_probe=256))
    n = len(op.get("active", paired.SLOTS))
    prior = plan["ages"].index(op["age"])
    return dict(
        op,
        plan=plan,
        age=prior + 1,
        prior=prior,
        updates=n * n,
        maxima=dict(train_probe=n, development=0, reconstruction=prior * n),
    )


@pytest.mark.parametrize("searching", [False, True])
def test_physical_resume_and_frozen_selection(tmp_path, monkeypatch, searching):
    monkeypatch.setattr(population, "_environment", TestEnvironment)
    monkeypatch.setattr(checkpoint, "PilotEnvironment", TestEnvironment)
    monkeypatch.setattr(
        checkpoint, "simulator_fingerprint", lambda env: checkpoint.fingerprint(env.previous_obs)
    )
    monkeypatch.setattr(worker, "evaluate", synthetic_evaluation)
    monkeypatch.setattr(search, "verification_seed", lambda cfg, g: 777)
    monkeypatch.setattr(
        SAC,
        "train",
        lambda model, *, batch_size, gradient_steps: setattr(
            model, "_n_updates", model._n_updates + gradient_steps
        ),
    )
    manifest = generations() if searching else pair()
    ops = physical.execution_plan(manifest)
    if searching:
        original = search.schedule

        def schedule(*args):
            for key, spec in original(*args):
                yield key, shrink(spec)

        monkeypatch.setattr(search, "schedule", schedule)
    else:
        ops = {k: shrink(v) for k, v in ops.items()}
    root = tmp_path / "r"
    backend = worker.PopulationWorker(root, manifest, {"test": True})
    monkeypatch.setattr(backend, "guard", lambda **kwargs: None)

    def execute(resume):
        with run.deterministic_cpu(1):
            return pipeline._run_schedule(root, manifest, ops, backend=backend, resume=resume)

    perform = pipeline._perform

    def stop(*args, **kwargs):
        result = perform(*args, **kwargs)
        if "members" in result:
            (root / "STOP").touch()
        return result

    with monkeypatch.context() as mp:
        mp.setattr(pipeline, "_perform", stop)
        assert execute(False)["status"] == "PAUSED"
    (root / "STOP").unlink()
    report = execute(True)
    assert report["status"] == "COMPLETE" and report["api_calls"] == 0
    assert report["real_optimizer_steps"] == (42 if searching else 36)
    assert report["physical_attempted"]["train_probe"] == 256 + (18 if searching else 12)
    journal = root / "ledger/attempts.jsonl"
    before = journal.read_bytes()
    assert execute(True)["status"] == "COMPLETE" and journal.read_bytes() == before
    results = report["operations"]
    if searching:
        assert report["search"]["outcome"] == "LOCK"
        assert results["g3-Pm-300000-train"]["generation"] == 3
        assert len(results["g3-Pm-300000-train"]["members"]) == 1
        assert (
            results["g2-50000-development"]["telemetry"]["slot_0"]["mean_weighted"]["progress_delta@1"]
            == 0.25
        )
        winner = report["search"]["selection"]
        assert Path(winner["checkpoint_directory"]).is_dir()
        assert (
            winner["checkpoint_sha256"]
            == results[winner["checkpoint"]]["members"][winner["slot"]]["checkpoint_digest"]
        )
    else:
        assert report["paired_100k"]["block_mean"] == 0.0
    last = next(r for r in results.values() if "members" in r)
    member = next(iter(last["members"].values()))
    (Path(member["checkpoint_directory"]) / "model.zip").write_bytes(b"changed")
    with pytest.raises(ValueError, match="corrupt"):
        execute(True)
    assert journal.read_bytes() == before


def test_pair_order_generation_seeds_and_common_development():
    for block, first in [(2, "Im"), (3, "Pm")]:
        cfg = worker.physical_config(paired.population_config(proposals(1, floor_m=0.0), block=block))
        ops = physical.execution_plan(cfg)
        assert list(ops)[1] == f"b{block}-{first}-50000-train"
        plan = ops[list(ops)[1]]["plan"]
        seeds = plan["budget"]["profile"]["seeds"]
        assert seeds["warmup_seed"] == 1500000001 + (block - 1) * 10000000
        for generation in (1, 2, 3):
            auth, _, configs, _ = worker.stage_setup(dict(manifest=plan, generation=generation))
            entry = seeds["registry"][str(generation)]
            assert configs["slot_0"].seed == entry["network_seed"]
            assert auth["candidate_configs"]["slot_0"]["scenario"] == entry
        assert {op["panel"]["development_seed"] for op in ops.values() if "panel" in op} == {
            seeds["registry"]["1"]["validation_seed"]
        }


def test_journal_enforces_cumulative_update_limit(tmp_path):
    from cardx.auth_seal import seal_authorization
    from cardx.resources import BudgetExceeded, BudgetJournal

    limits = dict(train_probe=2, development=0, reconstruction=0)
    auth = seal_authorization(
        dict(
            interaction_limits=limits, replay_mode="LARES_POPULATION_V1", attempted_gradient_update_ceiling=3
        )
    )
    journal = BudgetJournal(tmp_path / "cost", limits, sealed_authorization=auth)

    def reserve(key):
        return journal.reserve(
            key,
            maxima=dict(limits, train_probe=1),
            metadata={"purpose": key},
            durable_progress=True,
            update_limit=2,
        )

    with reserve("one") as attempt:
        attempt.begin_updates(2)
        attempt.update_iterations_completed = 2
    with pytest.raises(BudgetExceeded):
        with reserve("two"):
            pytest.fail("Second reservation exceeds the total update ceiling")
