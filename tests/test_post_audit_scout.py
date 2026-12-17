"""Offline and synthetic fixtures for the production RQ-2 entry point."""
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import shutil

import numpy as np
import pytest

from cardx import recording, run, scout
from cardx.checkpoint import PilotEnvironment, SCHEMA_VERSION, verified_checkpoint
from cardx.config import Config
from cardx.event_reward import REWARD_ABI, REFERENCE_REWARD_ID
from cardx.files import file_sha256
from cardx.resources import BudgetExceeded, BudgetJournal, account_step
from cardx.scenarios import CASE_SIZES, study_panels
from cardx.transitions import SCHEMA, open_recorder, read_json, write_json


NOW = datetime(2026, 12, 9, tzinfo=timezone.utc)
RUNNER = Path("scripts/run_rq2_300k_scout.py").resolve()
IDENTITY = {"reward_sha256": "reward", "scenario_manifest_sha256": "panel"}
LIMITS = scout.ScoutLimits(14_400, 60, 10 * scout.GIB, 8 * scout.GIB,
                           2 * scout.GIB, 2 * scout.GIB, 8 * scout.GIB)


def _design():
    config = Config(seed=131, steps=300_000, checkpoint_every=50_000, shard_size=10_000,
                    threads=1, validation_seed=4_000_000, validation_episodes=20)
    scenario = {"outer_replicate_id": "outer", "member_id": "outer",
                "development_panel_id": "dev", "network_seed": 131, "learner_seed": 132}
    registry = {"version": 1, "historical_intervals": [[2001, 2870]], "blocks": {
        "outer": {"role": "train", "reservation": {
            "phase": "train", "seed": 2_000_000, "start_case": 0, "resets": 300_001,
            "case_size": CASE_SIZES["train"],
        }},
        "dev": {"role": "development", "reservation": {
            "phase": "val", "seed": 4_000_000, "start_case": 0, "resets": 20,
            "case_size": CASE_SIZES["val"],
        }},
    }}
    return config, scenario, registry


def _approval(root):
    config, scenario, registry = _design()
    canonical = root / "research/master_plan/PROJECT_STATE.json"
    canonical.parent.mkdir(parents=True)
    config_path, registry_path = root / "config.json", root / "scenario.json"
    write_json(config_path, asdict(config))
    write_json(registry_path, registry)
    registry_sha = file_sha256(registry_path)
    with run.deterministic_cpu(config.threads):
        _, identity, _, _ = run._reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID,
            scenario_contract={**scenario, "registry_sha256": registry_sha},
        )
    approval = {
        "version": 1, "attempt_id": "attempt-one", "experiment_id": "scout", "allow_resume": True,
        "authorization_reference": "synthetic fixture only",
        "not_before": "2026-12-01T00:00:00+00:00", "expires": "2026-12-31T00:00:00+00:00",
        "output": "runs/rq2/scout/attempt-one", "runner_sha256": file_sha256(RUNNER),
        "configuration": config_path.name, "configuration_file_sha256": file_sha256(config_path),
        "scenario_registry": registry_path.name, "scenario_registry_sha256": registry_sha,
        "scenario": scenario, "identity": identity, "reward_id": REFERENCE_REWARD_ID,
        "interactions": scout.LIMITS, "resources": asdict(LIMITS),
    }
    key = root / "approval.json"
    _authorize(key, canonical, approval)
    return approval, key, canonical


def _authorize(key, state, approval):
    write_json(key, approval)
    write_json(state, {"active_rq2_execution": {
        "status": "approved", "attempt_id": "attempt-one", "experiment_id": "scout",
        "authorization_sha256": file_sha256(key),
    }})


def _bundle(path, step, identity=IDENTITY):
    path.mkdir(parents=True, exist_ok=True)
    for name in ("model.zip", "state.pkl", "replay.pkl.gz"):
        (path / name).write_bytes(f"{name} at {step}".encode())
    manifest = {"version": SCHEMA_VERSION, "identity": identity, "training_steps": step,
                "updates": step - 100, "files": {
                    name: file_sha256(path / name) for name in ("model.zip", "state.pkl", "replay.pkl.gz")
                }}
    write_json(path / "checkpoint.json", manifest)
    return manifest


def _link(root, step, identity=IDENTITY):
    folder = root / "checkpoints" / f"step-{step}"
    _bundle(folder, step, identity)
    recording._link(root, folder, {"step": step, "head": str(step)})
    return folder


def test_scout_admission_positive_and_explicit_resume(tmp_path):
    approval, key, _ = _approval(tmp_path)
    admission = scout.admit_scout(tmp_path, key, RUNNER, resume=False, now=NOW)
    assert not admission.root.exists()
    assert admission.identity["runtime"]["threads"] == 1
    assert admission.identity["runtime"]["deterministic_algorithms"]
    assert admission.identity["runtime"]["device"] == "cpu"
    assert scout.authorization_ledger(tmp_path).find(authorization_sha256=file_sha256(key))
    admission.root.mkdir(parents=True)
    write_json(admission.root / "run.json", {
        "identity": admission.identity, "scenario_contract": admission.scenario,
        "attempt_id": admission.attempt_id, "authorization_sha256": file_sha256(key),
    })
    _link(admission.root, 10_000, admission.identity)
    budget = BudgetJournal(admission.root / "budget", scout.LIMITS)
    with budget.reserve("prev", maxima={"train_probe": 10_000}, metadata={}):
        for _ in range(10_000):
            account_step("train_probe")
    assert scout.admit_scout(tmp_path, key, RUNNER, resume=True, now=NOW).resume
    with pytest.raises(PermissionError, match="unused output"):
        scout.admit_scout(tmp_path, key, RUNNER, resume=False, now=NOW)
    run_path = admission.root / "run.json"
    stored = read_json(run_path)
    stored["identity"]["runtime"]["threads"] = 8
    write_json(run_path, stored)
    with pytest.raises(PermissionError, match="identity"):
        scout.admit_scout(tmp_path, key, RUNNER, resume=True, now=NOW)


def test_scout_fresh_admission_seal_survives_output_deletion(tmp_path):
    """Deleting the attempt tree must not reopen the same hash-bound authorization."""
    _, key, _ = _approval(tmp_path)
    admission = scout.admit_scout(tmp_path, key, RUNNER, resume=False, now=NOW)
    admission.root.mkdir(parents=True)
    write_json(admission.root / "marker.json", {"opened": True})
    shutil.rmtree(admission.root)
    assert not admission.root.exists()
    with pytest.raises(PermissionError, match="already sealed"):
        scout.admit_scout(tmp_path, key, RUNNER, resume=False, now=NOW)


def test_failed_attempt_consumes_budget_and_blocks_exhausted_retry(tmp_path):
    """Physical used counts remain charged after failure; exhausted auth cannot reserve again."""
    from cardx.resources import AuthorizationLedger

    limits = {"train_probe": 10, "development": 0, "reconstruction": 0}
    journal = BudgetJournal(tmp_path / "budget", limits)
    with pytest.raises(RuntimeError, match="boom"):
        with journal.reserve("fail", maxima=limits, metadata={}):
            for _ in range(7):
                account_step("train_probe")
            raise RuntimeError("boom")
    snap = journal.snapshot()
    assert snap["attempted"]["train_probe"] == 7
    assert snap["remaining"]["train_probe"] == 3
    with pytest.raises(BudgetExceeded, match="remaining"):
        with journal.reserve("retry", maxima=limits, metadata={}):
            pass
    ledger = AuthorizationLedger(tmp_path / "seals.jsonl")
    ledger.seal_open(authorization_sha256="auth", attempt_key="exp/one", interactions=limits)
    with pytest.raises(PermissionError, match="already sealed"):
        ledger.seal_open(authorization_sha256="auth", attempt_key="exp/one", interactions=limits)


@pytest.mark.parametrize("reason", ["missing", "stale", "expired", "runtime", "output", "limits", "config"])
def test_scout_admission_fail_closed(tmp_path, reason):
    approval, key, canonical = _approval(tmp_path)
    if reason == "missing":
        write_json(canonical, {"acceptance": {"rq2_300k_scout": "AUTHORIZED"}})
    elif reason == "stale":
        key.write_text("{}")
    elif reason == "config":
        (tmp_path / "config.json").write_text("{}")
    else:
        if reason == "expired":
            approval["expires"] = "2026-12-02T00:00:00+00:00"
        elif reason == "runtime":
            approval["identity"]["runtime"]["threads"] = 8
        elif reason == "limits":
            approval["interactions"] = {**scout.LIMITS, "train_probe": 300_001}
        else:
            approval["output"] = "handover/phase_rq2"
        _authorize(key, canonical, approval)
    with pytest.raises(PermissionError):
        scout.admit_scout(tmp_path, key, RUNNER, resume=False, now=NOW)
    assert not (tmp_path / "runs").exists()


def test_study_scenario_registry_blocks_collisions_wrap_and_unmatched_reuse():
    import copy

    config, contract, registry = _design()
    assert study_panels(registry, contract, config).intervals["train"][-1][1] == 2_302_000
    registry["blocks"]["outer"]["matched_members"] = ["A", "B"]
    for member in ("A", "B"):
        study_panels(registry, {**contract, "member_id": member}, config)
    with pytest.raises(ValueError, match="matched member"):
        study_panels(registry, contract, config)
    registry["blocks"]["other"] = copy.deepcopy(registry["blocks"]["outer"])
    with pytest.raises(ValueError, match="effective scenario overlap"):
        study_panels(registry, {**contract, "member_id": "A"}, config)
    del registry["blocks"]["other"]
    registry["blocks"]["outer"]["reservation"]["start_case"] = CASE_SIZES["train"] - 1
    with pytest.raises(ValueError, match="wrapping"):
        study_panels(registry, {**contract, "member_id": "A"}, config)
    registry["blocks"]["outer"]["reservation"]["start_case"] = 0
    registry["historical_intervals"].append([2_002_000, 2_002_000])
    with pytest.raises(ValueError, match="historical"):
        study_panels(registry, {**contract, "member_id": "A"}, config)


def test_scenario_numpy_stream_isolated_without_instantiating_environment():
    rng = np.random.RandomState(51)
    env = PilotEnvironment.__new__(PilotEnvironment)
    env._scenario_rng = rng.get_state()
    before = np.random.get_state()
    with env._simulator_randomness():
        assert np.random.random() == rng.random()
    assert np.array_equal(before[1], np.random.get_state()[1])
    assert before[2:] == np.random.get_state()[2:]
    with env._simulator_randomness():
        assert np.random.random() == rng.random()


def test_scenario_receipts_restore_cross_role_overlap_guard(tmp_path):
    config, contract, registry = _design()
    panels = study_panels(registry, contract, config)
    train = {"effective_seed": 2_002_000, "scenario_case": 0, "initial_state_sha256": "state",
             "initial_observation_sha256": "observation"}
    scout.save_scene_receipt(tmp_path, "train", train)
    scout.restore_scene_receipts(tmp_path, panels)
    with pytest.raises(ValueError, match="overlaps roles"):
        panels.remember("development", {**train, "effective_seed": 4_000_000})


def test_recovery_evaluation_fault_windows_and_retention(tmp_path, monkeypatch):
    journal = BudgetJournal(tmp_path / "budget", {"development": 50})
    calls = []

    def evaluate(_policy, journal_path, binding, *, fail=False):
        calls.append(binding["checkpoint_step"])
        account_step("development")
        if fail:
            raise RuntimeError("interrupted during evaluation")
        episodes = [{"effective_seed": 400 + i, "steps": 1} for i in range(20)]
        for _ in episodes[1:]:
            account_step("development")
        write_json(journal_path, {"checkpoint_step": binding["checkpoint_step"], "episodes": episodes,
                                  "environment_steps": 20, "evaluation_binding": binding})

    for step in (30_000, 40_000):
        _link(tmp_path, step)
        scout.index_checkpoint(tmp_path, IDENTITY)
    linked = _link(tmp_path, 50_000)
    assert not scout._entry(tmp_path, 50_000).exists()
    with monkeypatch.context() as invocation:
        invocation.chdir(tmp_path.parent)
        assert scout.index_checkpoint(Path(tmp_path.name), IDENTITY) == 50_000
    assert read_json(scout._entry(tmp_path, 50_000))["directory"] == "checkpoints/step-50000"
    with pytest.raises(ValueError, match="pending evaluation"):
        # Older full 50k must not be pruned until its receipt is published.
        original_latest = recording.checkpoint_link(tmp_path)
        for step in (60_000, 70_000):
            _link(tmp_path, step)
            scout.index_checkpoint(tmp_path, IDENTITY)
        scout.prune_recovery(tmp_path, IDENTITY)
    assert original_latest[0] == linked and (linked / "state.pkl").is_file()
    with pytest.raises(RuntimeError, match="interrupted"):
        with journal.reserve("failed", maxima={"development": 25}, metadata={}):
            scout.reconcile_evaluations(tmp_path, IDENTITY, 70_000,
                                        lambda *args: evaluate(*args, fail=True))
    with journal.reserve("success", maxima={"development": 25}, metadata={}):
        episodes = scout.reconcile_evaluations(tmp_path, IDENTITY, 70_000, evaluate)[0]["episodes"]
    # Publication of the evaluation receipt is sufficient even with no progress/aggregate file.
    output = scout.reconcile_evaluations(tmp_path, IDENTITY, 70_000, lambda *_: pytest.fail("duplicate"))
    assert output[0]["episodes"] == episodes and len(episodes) == 20
    assert calls == [50_000, 50_000] and journal.snapshot()["attempted"]["development"] == 21
    scout.prune_recovery(tmp_path, IDENTITY)
    scout.prune_recovery(tmp_path, IDENTITY)
    assert scout._entry(tmp_path, 50_000).is_file()
    assert not (linked / "replay.pkl.gz").exists()
    assert (tmp_path / "checkpoints/step-60000/replay.pkl.gz").is_file()
    assert (tmp_path / "checkpoints/step-70000/replay.pkl.gz").is_file()
    policy = tmp_path / "policies" / f"{50_000:012}"
    assert verified_checkpoint(policy, IDENTITY, model_only=True)["training_steps"] == 50_000
    with pytest.raises(ValueError, match="Missing"):
        verified_checkpoint(policy, IDENTITY)


def test_policy_archive_runs_explicit_validator_without_loading_replay(tmp_path, monkeypatch):
    config, contract, _ = _design()
    with run.deterministic_cpu(config.threads):
        _, identity, _, _ = run._reward_and_identity(config, None, reward_mode=REWARD_ABI,
                                                     scenario_contract=contract)
    write_json(tmp_path / "run.json", {"configuration": asdict(config), "identity": identity,
                                      "reward": REWARD_ABI, "scenario_contract": contract})
    _link(tmp_path, 50_000, identity)
    scout.index_checkpoint(tmp_path, identity)
    policy = tmp_path / "policies" / f"{50_000:012}"
    monkeypatch.setattr(run, "load_frozen_model", lambda path, expected: (
        verified_checkpoint(path, expected, model_only=True)
    ))
    monkeypatch.setattr(run, "evaluate", lambda *_args, **_kw: ([
        {"steps": 1, "success": False, "collision": False, "effective_seed": config.validation_seed + i}
        for i in range(20)
    ], .01))
    def evaluate(path, receipt, binding):
        run.validate_checkpoint(tmp_path, path, receipt_path=receipt, evaluation_binding=binding)
    result = scout.reconcile_evaluations(tmp_path, identity, 50_000, evaluate)
    assert len(result[0]["episodes"]) == 20 and not (policy / "state.pkl").exists()


@pytest.mark.parametrize("kind", ["wall", "scratch", "rss", "disk", "ram"])
def test_scout_resource_exhaustion_inside_attempt(tmp_path, monkeypatch, kind):
    elapsed = [0.0]
    monkeypatch.setattr(scout, "memory_bytes", lambda: (1 if kind == "ram" else 3 * scout.GIB, 1, 2))
    monkeypatch.setattr(scout, "process_tree_rss_bytes", lambda: 8 * scout.GIB if kind == "rss" else 1)
    monkeypatch.setattr(scout, "experiment_scratch_bytes", lambda _: 9 * scout.GIB if kind == "scratch" else 1)
    monkeypatch.setattr(scout.shutil, "disk_usage", lambda _: SimpleNamespace(
        free=9 * scout.GIB if kind == "disk" else 99 * scout.GIB,
    ))
    guard = scout.ScoutGuard(tmp_path, LIMITS, spent_wall=14_330 if kind == "wall" else 0,
                             clock=lambda: elapsed[0])
    with pytest.raises(BudgetExceeded):
        with BudgetJournal(tmp_path, {"train_probe": 100}).reserve(
            "limit", maxima={"train_probe": 100}, metadata={}, runtime_guard=guard,
        ):
            elapsed[0] += 11
            account_step("train_probe")


def test_fresh_experiment_scratch_ignores_large_unrelated_parent(tmp_path, monkeypatch):
    """Historical/repo siblings must not exhaust a fresh experiment scratch ceiling."""
    parent = tmp_path / "repo_root"
    historical = parent / "handover" / "phase_02" / "evidence"
    historical.mkdir(parents=True)
    # ~12 MiB unrelated payload under the parent (larger than a tiny experiment ceiling).
    (historical / "bulk.bin").write_bytes(b"\0" * (12 << 20))
    fresh = parent / "runs" / "rq2" / "fresh" / "attempt-one"
    assert not fresh.exists()
    assert scout.experiment_scratch_bytes(fresh) == 0
    assert scout.volume_path_for_free_space(fresh) == parent

    # Bypass ScoutLimits floor so the ceiling can stay experiment-tiny for the regression.
    tiny = SimpleNamespace(
        wall_seconds=14_400,
        settle_seconds=60,
        min_free_bytes=10 * scout.GIB,
        max_scratch_bytes=8 << 20,
        publication_reserve_bytes=1 << 20,
        min_available_ram_bytes=2 * scout.GIB,
        max_working_set_bytes=8 * scout.GIB,
    )
    monkeypatch.setattr(scout, "memory_bytes", lambda: (4 * scout.GIB, 1, 1))
    monkeypatch.setattr(scout, "process_tree_rss_bytes", lambda: 1)
    monkeypatch.setattr(scout.shutil, "disk_usage", lambda _: SimpleNamespace(free=99 * scout.GIB))
    # Initial probe on a not-yet-created experiment path must pass despite huge siblings.
    scout.ScoutGuard(fresh, tiny)(initial=True)

    fresh.mkdir(parents=True)
    (fresh / "marker.txt").write_text("ok\n", encoding="utf-8")
    assert 0 < scout.experiment_scratch_bytes(fresh) < (1 << 20)
    # Filling only the experiment tree beyond the ceiling still fails closed.
    (fresh / "fat.bin").write_bytes(b"\0" * (8 << 20))
    with pytest.raises(BudgetExceeded, match="scratch"):
        scout.ScoutGuard(fresh, tiny)(initial=True)


def test_wall_and_interaction_budgets_survive_reopening(tmp_path):
    journal = BudgetJournal(tmp_path, scout.LIMITS)
    with journal.reserve("failed", maxima={"train_probe": 2}, metadata={}, startup_wall=14_350):
        account_step("train_probe")
    receipt = BudgetJournal(tmp_path, scout.LIMITS, create=False).snapshot()
    assert receipt["attempted"]["train_probe"] == 1 and receipt["wall_seconds"] >= 14_350
    with pytest.raises(BudgetExceeded):
        scout.check_budget(receipt, LIMITS, step=0)


def test_incomplete_shared_pending_rolls_back_without_removing_evidence(tmp_path, monkeypatch):
    class Interrupted(Exception):
        pass

    cache = SimpleNamespace(spec=SimpleNamespace(reward_abi="numeric_flat_v1", reward_id="fixture"), reward_sha256="reward")
    adapter = SimpleNamespace(
        _bank_content_digest="donor", shared_ratio=.5, relabel_cache=cache,
        env_contract="fixture", consumer_replicate_id="own", allowed_replicate_ids=["donor"],
        adapter_state=lambda: {"reward": {"reward_sha256": "reward"}},
    )
    rows = {name: np.zeros(shape, dtype=dtype) for name, (dtype, shape) in SCHEMA.items()}
    monkeypatch.setattr(recording, "save_checkpoint", lambda model, path, identity: _bundle(
        path, model.num_timesteps, identity,
    ))
    monkeypatch.setattr(recording, "_shared_buffer", lambda _: adapter)
    with open_recorder(tmp_path / "transitions", IDENTITY, shard_size=1) as recorder:
        recorder.append(**{**rows, "training_step": 1})
        previous = recording.publish_checkpoint(SimpleNamespace(num_timesteps=1), tmp_path, IDENTITY, recorder)
        recorder.append(**{**rows, "training_step": 2})
        def partial(*_args, **_kw):
            raise Interrupted
        from cardx.experience import checkpoint_ext
        monkeypatch.setattr(checkpoint_ext, "publish_shared_sidecar", partial)
        with pytest.raises(Interrupted):
            recording.publish_checkpoint(SimpleNamespace(num_timesteps=2), tmp_path, IDENTITY, recorder)
    assert recording.recover_checkpoint_publication(tmp_path, IDENTITY).startswith("incomplete_shared")
    assert recording.checkpoint_link(tmp_path)[0] == previous
    assert len(list((tmp_path / "checkpoints").iterdir())) == 2
    assert len(list(tmp_path.glob("checkpoint_rollback_*.json"))) == 1
    assert recording.recover_checkpoint_publication(tmp_path, IDENTITY) is None
