"""Physical dispatch with synthetic rollouts only, and read-only capacity arithmetic."""

import pytest
from stable_baselines3 import SAC

from cardx import checkpoint, run
from cardx.integrated import baseline_physical as physical
from cardx.integrated.baseline_pipeline import _operations, _run_schedule, pipeline_config
from cardx.resources import account_step
from cardx.scenarios import canonical_digest
from cardx.integrated.baseline_design import design
from test_architecture_a_baseline_worker import SyntheticEnvironment


def test_projection_and_missing_approval(tmp_path, monkeypatch):
    manifest = dict(pipeline_config(design([5])), mode="physical")
    projected = physical.projection(manifest)
    assert projected["interaction_limits"] == dict(train_probe=600_000, development=24_000, reconstruction=800)
    assert projected["gradient_updates"] == 599_800
    assert projected["replay_bytes"] == 948_000_000
    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "offline")
    with pytest.raises(PermissionError, match="pinned authorization"):
        physical.run_physical(tmp_path / "run", manifest, None)
    assert not (tmp_path / "run").exists()


def test_worker_uses_real_checkpoint_codec_under_shared_ledger(tmp_path, monkeypatch):
    plan = design([5])["body"]
    plan.update(development_ages=[2, 4], projected_cost_total=dict(training=8, evaluation=160))
    block = plan["blocks"]["5"]
    block["configuration"].update(steps=4, checkpoint_every=2, shard_size=2)
    block["development"]["horizon"] = 2
    block["learner"]["kwargs"]["learning_starts"] = 1
    manifest = pipeline_config(dict(body=plan, sha256=canonical_digest(plan)))
    operations = _operations(manifest)
    root = tmp_path / "run"
    backend = physical.BaselineWorker(root, manifest, {"test_fixture": True})
    monkeypatch.setattr(backend, "guard", lambda **_: None)
    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "reserved")
    monkeypatch.setattr(run, "PilotEnvironment", SyntheticEnvironment)
    monkeypatch.setattr(checkpoint, "PilotEnvironment", SyntheticEnvironment)
    monkeypatch.setattr(checkpoint, "simulator_fingerprint", lambda env: checkpoint.fingerprint(env.previous_obs))
    monkeypatch.setattr(run, "make_sac", lambda env, cfg: SAC(
        "MlpPolicy", env, seed=cfg.seed, device="cpu", buffer_size=16, learning_starts=1,
        policy_kwargs={"net_arch": [8]},
    ))

    def update(model, *, batch_size, gradient_steps):
        model._n_updates += gradient_steps

    def evaluate(model, seed, episodes, *, start_case, max_episode_steps, **kwargs):
        assert max_episode_steps == 2 and kwargs["frozen"] is True
        rows = []
        for i in range(start_case, start_case + episodes):
            account_step("development")
            rows.append(dict(steps=1, success=False, collision=False, clean_success=False,
                             scenario_case=i, effective_seed=seed+i, initial_state_sha256=str(i),
                             initial_observation_sha256=str(i)))
        return rows, 0.

    monkeypatch.setattr(SAC, "train", update)
    monkeypatch.setattr(run, "evaluate", evaluate)
    report = _run_schedule(root, dict(manifest, mode="physical"), operations, backend=backend)
    assert report["physical_attempted"] == dict(train_probe=8, development=80, reconstruction=4)
    assert report["physical_committed"]["train_probe"] == 8 and report["real_optimizer_steps"] == 6
    for arm in ("native", "handwritten"):
        row = report["operations"][f"b5-{arm}-4-train"]
        assert row["restored_from"] == f"b5-{arm}-2-train"
    ledger = root / "ledger" / "attempts.jsonl"
    saved = ledger.read_bytes()
    assert _run_schedule(root, dict(manifest, mode="physical"), operations, backend=backend, resume=True) == report
    assert ledger.read_bytes() == saved


def test_stop_waits_for_settlement_but_resource_guards_remain(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from cardx.resources import BudgetExceeded

    worker = physical.PhysicalWorker(tmp_path, {}, {})
    # Isolate the guard without issuing a grant or running a simulator.
    monkeypatch.setattr(physical, "time", lambda: 10)
    worker.grant = {"expires": 11}
    monkeypatch.setattr(physical, "memory_bytes", lambda: (physical.RAM_FLOOR, 1, None))
    monkeypatch.setattr(physical, "process_tree_rss_bytes", lambda: 1)
    monkeypatch.setattr(physical.shutil, "disk_usage", lambda _: SimpleNamespace(free=physical.DISK_FLOOR))
    (tmp_path / "STOP").touch()
    worker.guard()
    worker.guard(boundary=True)
    monkeypatch.setattr(physical, "memory_bytes", lambda: (0, 1, None))
    with pytest.raises(BudgetExceeded, match="RAM"):
        worker.guard()
    monkeypatch.setattr(physical, "time", lambda: 11)
    with pytest.raises(BudgetExceeded, match="deadline"):
        worker.guard()
