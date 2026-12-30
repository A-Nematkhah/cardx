"""Exercise the shared A7 entry point and ledger without simulator or optimizer work."""

import json
import sys

import pytest
from stable_baselines3 import SAC

from cardx import checkpoint, run
from cardx.cli import main
from cardx.files import file_sha256
from cardx.integrated import baseline_pipeline as pipeline
from cardx.recording import checkpoint_link
from cardx.resources import BudgetExceeded, BudgetJournal
from cardx.scenarios import canonical_digest
from cardx.transitions import read_json, write_json
from cardx.integrated.baseline_design import design
from test_architecture_a_baseline_worker import SyntheticEnvironment


def test_common_cli_runs_both_baselines_to_one_report(tmp_path, monkeypatch, capsys):
    manifest = pipeline.pipeline_config(design([5]))
    config, root = tmp_path / "config.json", tmp_path / "run"
    write_json(config, manifest)
    monkeypatch.setattr(sys, "argv", ["cardx", "pipeline", "--config", str(config), "--out", str(root)])
    main()
    report = json.loads(capsys.readouterr().out)
    assert report == read_json(root / "report.json")
    assert report["status"] == "COMPLETE" and report["fixture_only"] is True
    assert report["real_interactions"] == report["real_optimizer_steps"] == report["api_calls"] == 0
    assert report["fixture_attempted"] == dict(train_probe=600_000, development=240, reconstruction=800)
    assert report["fixture_updates"] == 599_800
    assert len(report["operations"]) == 12
    operations = report["operations"]
    assert operations["b5-native-50000-train"]["fixture_reward_sample"] == -.25
    assert operations["b5-handwritten-50000-train"]["fixture_reward_sample"] == .25
    for age in (50_000, 100_000, 300_000):
        assert operations[f"b5-native-{age}-development"]["panel"] == (
            operations[f"b5-handwritten-{age}-development"]["panel"]
        )
    assert list(root.rglob("attempts.jsonl")) == [root / "ledger" / "attempts.jsonl"]


def test_resume_after_checkpoint_settlement_never_rebills_and_rejects_tampering(tmp_path, monkeypatch):
    manifest = pipeline.pipeline_config(design([5]))
    root = tmp_path / "run"
    original_perform = pipeline._perform

    def interrupt(*args):
        original_perform(*args)
        raise KeyboardInterrupt

    with monkeypatch.context() as interrupted:
        interrupted.setattr(pipeline, "_perform", interrupt)
        with pytest.raises(KeyboardInterrupt):
            pipeline.run_pipeline(root, manifest)

    journal_path = root / "ledger" / "attempts.jsonl"
    journal_prefix = journal_path.read_bytes()
    state = BudgetJournal(journal_path.parent, manifest["limits"], create=False).snapshot()
    first = "b5-native-50000-train"
    assert list(state["settlements"]) == [first]
    assert state["attempted"]["train_probe"] == 50_000

    checkpoint = root / "operations" / f"{first}.checkpoint.json"
    saved = checkpoint.read_bytes()
    checkpoint.write_bytes(saved + b" ")
    with pytest.raises(ValueError, match="changed fixture checkpoint"):
        pipeline.run_pipeline(root, manifest, resume=True)
    assert journal_path.read_bytes() == journal_prefix
    checkpoint.write_bytes(saved)

    report = pipeline.run_pipeline(root, manifest, resume=True)
    assert report["operations"]["b5-native-100000-train"]["restored_from"] == first
    assert report["fixture_attempted"]["train_probe"] == 600_000
    finished = journal_path.read_bytes()
    assert finished.startswith(journal_prefix)
    assert finished.count(b'"attempt_id": "b5-native-50000-train"') == 2  # Reserve and settle.
    assert pipeline.run_pipeline(root, manifest, resume=True) == report
    assert journal_path.read_bytes() == finished


def test_budget_stop_preserves_settled_checkpoint(tmp_path):
    manifest = pipeline.pipeline_config(design([5]))
    manifest["limits"]["train_probe"] = 50_000
    root = tmp_path / "run"
    with pytest.raises(BudgetExceeded, match="remaining simulator budget"):
        pipeline.run_pipeline(root, manifest)
    report = read_json(root / "report.json")
    assert report["status"] == "BUDGET_STOP"
    assert report["fixture_attempted"] == dict(train_probe=50_000, development=40, reconstruction=0)
    assert list(report["operations"]) == ["b5-native-50000-train", "b5-native-50000-development"]


def test_shared_controller_accounts_for_real_checkpoint_format_with_synthetic_worker(tmp_path, monkeypatch):
    plan = design([5])["body"]
    plan.update(development_ages=[2, 4], projected_cost_total=dict(training=8, evaluation=160))
    block = plan["blocks"]["5"]
    block["configuration"].update(steps=4, checkpoint_every=2, shard_size=2)
    block["development"]["horizon"] = 2
    block["learner"]["kwargs"]["learning_starts"] = 1
    manifest = pipeline.pipeline_config(dict(body=plan, sha256=canonical_digest(plan)))
    config = tmp_path / "learner.json"
    write_json(config, block["configuration"])
    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "reserved")
    monkeypatch.setattr(run, "PilotEnvironment", SyntheticEnvironment)
    monkeypatch.setattr(checkpoint, "PilotEnvironment", SyntheticEnvironment)
    monkeypatch.setattr(checkpoint, "simulator_fingerprint", lambda env: checkpoint.fingerprint(env.previous_obs))
    monkeypatch.setattr(run, "make_sac", lambda env, cfg: SAC(
        "MlpPolicy", env, seed=cfg.seed, device="cpu", buffer_size=16, learning_starts=1,
        policy_kwargs={"net_arch": [8]},
    ))

    def synthetic_update(model, *, batch_size, gradient_steps):
        model._n_updates += gradient_steps

    monkeypatch.setattr(SAC, "train", synthetic_update)
    offline_operation = pipeline._fixture_operation

    def worker_operation(root, key, spec, receipts, attempt):
        if "panel" in spec:
            return offline_operation(root, key, spec, receipts, attempt)
        worker_root = root / spec["arm"]
        if spec["prior"]:
            result = run.train(worker_root, resume=True, until=spec["age"])
        else:
            result = run.train(worker_root, config_file=config, reward_mode=spec["mode"], until=spec["age"])
        directory, cursor = checkpoint_link(worker_root)
        model_manifest = read_json(directory / "checkpoint.json")
        assert cursor["step"] == model_manifest["training_steps"] == result["end_step"] == spec["age"]
        assert model_manifest["identity"]["reward_sha256"] == spec["reward_sha256"]
        path = pipeline._checkpoint_path(root, key)
        write_json(path, dict(age=cursor["step"], worker_checkpoint=file_sha256(directory / "checkpoint.json")))
        return dict(checkpoint_sha256=file_sha256(path), restored_from=spec["parent"])

    monkeypatch.setattr(pipeline, "_fixture_operation", worker_operation)
    report = pipeline.run_pipeline(tmp_path / "run", manifest)
    assert report["fixture_attempted"] == dict(train_probe=8, development=160, reconstruction=4)
    assert report["fixture_committed"]["train_probe"] == 8  # Only the standalone worker commits.
    assert report["fixture_updates"] == 6
    for arm in ("native", "handwritten"):
        assert report["operations"][f"b5-{arm}-4-train"]["restored_from"] == f"b5-{arm}-2-train"
