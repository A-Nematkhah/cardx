"""Im/Pm use the common offline entry point, one prefix and one journal."""

import json
import shutil
import sys

import numpy as np
import pytest
from stable_baselines3 import SAC

from cardx import checkpoint
from cardx.cli import main
from cardx.files import file_sha256
from cardx.h2 import population
from cardx.integrated import baseline_pipeline as pipeline, population_pipeline as paired
from cardx.integrated.architecture_a_physical import _stage
from cardx.integrated.literature_fixture import proposals
from cardx.resources import BudgetJournal
from cardx.run import deterministic_cpu
from cardx.transitions import write_json
from test_architecture_a_physical import TestEnvironment


def manifest():
    return paired.population_config(proposals(1, floor_m=0.))


def test_common_cli_resumes_population_with_one_prefix_and_no_duplicate_charge(tmp_path, monkeypatch, capsys):
    config = manifest()
    root, input_path = tmp_path / "run", tmp_path / "p.json"
    write_json(input_path, config)
    argv = ["cardx", "pipeline", "--config", str(input_path), "--out", str(root)]
    monkeypatch.setattr(sys, "argv", argv)
    original = pipeline._perform

    def interrupt(*args):
        receipt = original(*args)
        if args[1] == "b5-Im-2-train":
            raise KeyboardInterrupt
        return receipt

    with monkeypatch.context() as stopped:
        stopped.setattr(pipeline, "_perform", interrupt)
        with pytest.raises(KeyboardInterrupt):
            main()

    ledger = BudgetJournal(root / "ledger", config["limits"], create=False)
    previous_bytes = ledger.path.read_bytes()
    assert ledger.snapshot()["attempted"]["train_probe"] == 262
    prefix_file = root / "operations" / "b5-prefix.prefix.npy"
    prefix_bytes = prefix_file.read_bytes()
    prefix_file.write_bytes(prefix_bytes + b" ")
    monkeypatch.setattr(sys, "argv", argv + ["--resume"])
    with pytest.raises(ValueError, match="changed population artifact: b5-prefix"):
        main()
    assert ledger.path.read_bytes() == previous_bytes
    prefix_file.write_bytes(prefix_bytes)
    replay_file = root / "operations" / "b5-Im-2-train.replay.pkl"
    snapshot = replay_file.read_bytes()
    replay_file.write_bytes(snapshot + b" ")
    with pytest.raises(ValueError, match="changed population artifact: b5-Im-2-train"):
        main()
    assert ledger.path.read_bytes() == previous_bytes
    replay_file.write_bytes(snapshot)
    main()
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "COMPLETE" and report["fixture_only"] is True
    assert (report["real_interactions"], report["real_optimizer_steps"], report["api_calls"]) == (0, 0, 0)
    assert report["fixture_attempted"] == dict(train_probe=280, development=0, reconstruction=0)
    assert report["fixture_committed"]["train_probe"] == 280
    assert report["fixture_updates"] == 72
    assert len(report["operations"]) == 5
    assert ledger.snapshot()["charged_by_purpose"]["b5-prefix"]["train_probe"] == 256
    operations = paired.population_operations(config)
    prefix = np.load(prefix_file, allow_pickle=False)
    prefix_sha = file_sha256(prefix_file)
    for arm in ("Im", "Pm"):
        first, last = f"b5-{arm}-2-train", f"b5-{arm}-4-train"
        receipt = report["operations"][last]
        assert receipt["restored_from"] == first and receipt["prefix_sha256"] == prefix_sha
        plan = operations[last]["plan"]
        _, options, _ = paired._new_group(plan, plan["capacity"])
        replay = population.load_pool(paired.artifact_path(root, last, operations[last]), receipt["sha256"],
                                      campaign=options["campaign"], contract=options["contract"])
        for i, cid in enumerate(paired.SLOTS):
            rows = replay.ring(cid).rows
            assert rows[:len(prefix)].tobytes() == prefix.tobytes()
            assert set(rows[len(prefix):]["source"]) == ({i} if arm == "Im" else {0, 1, 2})
    finished_bytes = ledger.path.read_bytes()
    assert finished_bytes.startswith(previous_bytes)
    main()
    assert json.loads(capsys.readouterr().out) == report
    assert ledger.path.read_bytes() == finished_bytes


def test_population_worker_restores_sb3_checkpoints_inside_shared_reservations(tmp_path, monkeypatch):
    config = manifest()
    root = tmp_path / "run"
    monkeypatch.setattr(population, "_environment", TestEnvironment)
    monkeypatch.setattr(checkpoint, "PilotEnvironment", TestEnvironment)
    monkeypatch.setattr(checkpoint, "simulator_fingerprint", lambda env: checkpoint.fingerprint(env.previous_obs))

    def forbidden(*args, **kwargs):
        pytest.fail("Imported prefix must never trigger CrowdNav warmup")

    monkeypatch.setattr(population, "_warmup", forbidden)

    def synthetic_update(model, *, batch_size, gradient_steps):
        model._n_updates += gradient_steps

    monkeypatch.setattr(SAC, "train", synthetic_update)

    def synthetic_sb3_stage(root, path, spec, receipts, attempt):
        plan, parent = spec["plan"], spec["parent"]
        prefix_receipt = receipts[spec["prefix"]]
        rows = None if parent else paired.prefix_rows(root, spec["prefix"], prefix_receipt, plan)
        previous = receipts[parent]["sb3"] if parent else None
        with deterministic_cpu(1):
            result = _stage(root / spec["arm"], {"manifest": plan}, prior=spec["prior"],
                            target=spec["age"], previous=previous, attempt=attempt, prefix_rows=rows)
        assert result["warmup"] == 0
        shutil.copyfile(result["path"], path)
        return dict(sha256=file_sha256(path), age=result["step"], sb3=result,
                    prefix_sha256=prefix_receipt["sha256"], restored_from=parent)

    monkeypatch.setattr(paired, "_fixture_stage", synthetic_sb3_stage)
    report = pipeline.run_pipeline(root, config)
    assert report["fixture_attempted"] == dict(train_probe=280, development=0, reconstruction=12)
    assert report["fixture_updates"] == 72
    for arm in ("Im", "Pm"):
        result = report["operations"][f"b5-{arm}-4-train"]["sb3"]
        assert result["total"] == 268
        assert {restore["restored_steps"] for restore in result["checkpoint_restores"].values()} == {2}
        assert {restore["restored_updates"] for restore in result["checkpoint_restores"].values()} == {6}
