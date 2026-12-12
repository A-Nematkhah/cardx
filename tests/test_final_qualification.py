"""Focused engineering tests. Run serially with an independent budget."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import pytest

from cardx.resources import BudgetExceeded, BudgetJournal, account_step
from cardx.transitions import iter_shards, read_json, writer_lock


def direct_python(code, *args):
    # The Windows venv launcher PID may differ from the interpreter holding the lock.
    # Preserve the exact import path while targeting the owned interpreter directly.
    return [getattr(sys, "_base_executable", sys.executable), "-B", "-c",
            f"import sys; sys.path[:]={sys.path!r}\n" + code, *args]


def wait_file(proc, path):
    deadline = time.monotonic() + 55
    while not path.is_file():
        assert proc.poll() is None, (proc.returncode, path)
        assert time.monotonic() < deadline, path
        time.sleep(.05)


def test_independent_shared_workers(tmp_path):
    from qualification_worker import LIMITS
    from cardx.recording import checkpoint_link
    from cardx.experience.checkpoint_ext import verify_shared_checkpoint

    control, run = tmp_path / "c", tmp_path / "r"
    for root in (control, run):
        root.mkdir()
        (root / "fixture.only").touch()
    for mode in ("control", "cut", "bundle", "side", "restart"):
        root = control if mode == "control" else run
        script = str(Path(__file__).with_name("qualification_worker.py"))
        cmd = direct_python("import runpy; runpy.run_path(sys.argv.pop(1), run_name='__main__')",
                            script, str(root), mode)
        with subprocess.Popen(cmd) as proc:
            try:
                if mode in ("control", "restart"):
                    assert proc.wait(timeout=75) == 0
                    continue
                wait_file(proc, root / (mode + ".ready"))
                assert read_json(root / (mode + ".ready"))["pid"] == proc.pid
                with pytest.raises(OSError), writer_lock(root):
                    pytest.fail("live worker lock acquired")
                proc.kill()
                assert proc.wait(timeout=10) != 0
            finally:
                if proc.poll() is None:
                    proc.kill()
        journal = BudgetJournal(root / "budget", LIMITS, create=False)
        assert mode in journal.snapshot()["unknown_reserved"]
        report = journal.reconcile_interrupted(mode)
        bound = report["settlements"][mode]
        observed = read_json(root / (mode + ".ready"))
        assert bound["used"]["train_probe"] >= observed["steps"]["train_probe"]
        assert bound["updates_upper"] >= observed["updates"]
        with pytest.raises(ValueError):
            journal.reconcile_interrupted(mode)
        path, cursor = checkpoint_link(root)
        assert cursor["step"] == 12
        verify_shared_checkpoint(path)
        if mode in ("bundle", "side"):
            bad = root / read_json(root / "checkpoint_pending.json")["path"]
            if mode == "bundle":
                bad = next(bad.parent.glob(bad.name + ".*.partial"))
            with pytest.raises((OSError, ValueError)):
                verify_shared_checkpoint(bad)

    assert read_json(run / "side.recovery")["outcome"].startswith("unpublished")
    assert read_json(run / "restart.recovery")["outcome"].startswith("incomplete_shared")
    ref, end = [read_json(p / "result.json") for p in (control, run)]
    assert ref["identity"] == end["identity"]
    assert end["trace"] == ref["trace"][12:]
    for mode in ("cut", "bundle", "side"):
        fault = read_json(run / (mode + ".ready"))
        assert fault["identity"] == ref["identity"]
        assert fault["trace"] == ref["trace"][0 if mode == "cut" else 12:14 if mode == "cut" else 15]
    def columns(p):
        batches = [b for _, b in iter_shards(p / "transitions")]
        return {k: np.concatenate([b[k] for b in batches]) for k in batches[0]}
    actual, expected = columns(run), columns(control)
    assert len(actual["training_step"]) == 20
    for key in expected:
        np.testing.assert_array_equal(actual[key], expected[key])
    assert journal.snapshot()["attempted"]["train_probe"] == 104
    assert journal.snapshot()["committed"]["train_probe"] == 20
    path, _ = checkpoint_link(run)
    with (path / "shared_experience.pkl").open("ab") as f:
        f.write(b"fault")
    with pytest.raises(ValueError, match="digest"):
        verify_shared_checkpoint(path)


def test_concrete_step_and_two_instances(tmp_path, monkeypatch):
    from cardx.crowdnav import MeteredCrowdSim, CrowdSimVarNum
    calls = []
    monkeypatch.setattr(CrowdSimVarNum, "step", lambda self, action, update: calls.append(action))
    envs = [MeteredCrowdSim(), MeteredCrowdSim()]
    j = BudgetJournal(tmp_path, {"train_probe": 2})
    with pytest.raises(BudgetExceeded), j.reserve("two", maxima=j.limits, metadata={"purpose": "donor"},
                                                 durable_progress=True) as a:
        assert sum(a.used.values()) == 0
        for i, env in enumerate(envs):
            env.step(i, budget_role="train_probe")
        envs[0].step(3, budget_role="train_probe")
    assert calls == [0, 1]
    assert j.snapshot()["remaining"]["train_probe"] == 0


def test_progress_failure_and_keyboard(tmp_path, monkeypatch):
    from cardx import resources
    j = BudgetJournal(tmp_path, {"train_probe": 2})
    with pytest.raises(KeyboardInterrupt), j.reserve("interrupted", maxima=j.limits, metadata={},
                                                    durable_progress=True) as a:
        with monkeypatch.context() as m:
            def fault(*_):
                raise OSError("disk")
            m.setattr(resources, "write_json", fault)
            with pytest.raises(OSError):
                account_step("train_probe")
            assert not a.used["train_probe"]
        account_step("train_probe")
        a.begin_updates(1)
        with pytest.raises(BudgetExceeded):
            a.begin_updates(2)
        raise KeyboardInterrupt
    assert j.snapshot()["remaining"]["train_probe"] == 1
    with j.reserve("resume", maxima={"train_probe": 1}, metadata={}, durable_progress=True):
        account_step("train_probe")
    assert not j.snapshot()["remaining"]["train_probe"]
    with j.path.open("ab") as f:
        f.write(b'{"kind":')
    with pytest.raises(ValueError, match="Incomplete"):
        j.snapshot()


@pytest.mark.skipif(os.name != "nt", reason="Windows supervisor ownership")
def test_parent_death_orphan_keeps_exclusive_lock(tmp_path):
    from scripts.detached_launch import claim_owner, process_alive
    worker = """
import os,sys,time
from pathlib import Path
from cardx.transitions import writer_lock
p=Path(sys.argv[1])
with writer_lock(p/'workers'):
    (p/'child').write_text(str(os.getpid()))
    end=time.monotonic()+40
    while not (p/'release').exists() and time.monotonic()<end:
        time.sleep(.05)
(p/'done').touch()
"""
    parent = """
import subprocess,sys,time
from pathlib import Path
from scripts.detached_launch import claim_owner
p=Path(sys.argv[1])
claim_owner(p/'owner')
subprocess.Popen([sys.executable,'-B','-c',sys.argv[2],str(p)],stdin=subprocess.DEVNULL,
                 stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
time.sleep(90)
"""
    workers = tmp_path / "workers"
    workers.mkdir()
    worker = f"import sys; sys.path[:]={sys.path!r}\n" + worker
    with subprocess.Popen(direct_python(parent, str(tmp_path), worker)) as proc:
        try:
            wait_file(proc, tmp_path / "child")
            assert read_json(tmp_path / "owner")["pid"] == proc.pid
            proc.kill()
            proc.wait(timeout=10)
            assert not process_alive(proc.pid)
            claim_owner(tmp_path / "owner")
            assert read_json(tmp_path / "owner")["pid"] == os.getpid()
            assert process_alive(int((tmp_path / "child").read_text()))
            with pytest.raises(OSError), writer_lock(workers):
                pytest.fail("replacement collided with live orphan")
        finally:
            (tmp_path / "release").touch()
            if proc.poll() is None:
                proc.kill()
    end = time.monotonic() + 15
    while not (tmp_path / "done").exists():
        assert time.monotonic() < end
        time.sleep(.05)
    with writer_lock(workers):
        pass


def test_kill_during_settlement_publish(tmp_path):
    code = """
import sys,time
from pathlib import Path
from cardx import files
from cardx.resources import BudgetJournal,account_step
p=Path(sys.argv[1])
j=BudgetJournal(p,{"train_probe":64})
orig=files.publish_path
def stop(source,target,**kwargs):
    if Path(target)==j.path:
        (p/'ready').touch()
        time.sleep(60)
    orig(source,target,**kwargs)
with j.reserve('die',maxima=j.limits,metadata={},durable_progress=True):
    account_step('train_probe')
    files.publish_path=stop
"""
    with subprocess.Popen(direct_python(code, str(tmp_path))) as proc:
        try:
            wait_file(proc, tmp_path / "ready")
        finally:
            proc.kill()
            proc.wait(timeout=10)
    j = BudgetJournal(tmp_path, {"train_probe": 64}, create=False)
    assert j.snapshot()["remaining"]["train_probe"] == 0
    snap = j.reconcile_interrupted("die")
    assert snap["attempted"]["train_probe"] == 32
    assert snap["settlements"]["die"]["measured_lower"]["train_probe"] == 1
    with pytest.raises(BudgetExceeded), j.reserve("overflow", maxima={"train_probe": 33}, metadata={}):
        pytest.fail("overrun")
    with j.reserve("resume", maxima={"train_probe": 32}, metadata={}, durable_progress=True):
        account_step("train_probe")
    assert j.snapshot()["attempted"]["train_probe"] == 33
    rows = [json.loads(row) for row in j.path.read_text().splitlines()]
    rows[1]["used"]["train_probe"] = 0
    j.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(ValueError, match="durable progress"):
        j.snapshot()


def test_no_missing_journal_reset_and_bounded_cost_profile(tmp_path):
    from scripts.run_h1_matched_arm import physical_cost_fields
    from cardx.resources import Attempt
    with pytest.raises(ValueError):
        BudgetJournal(tmp_path, {"train_probe": 10}, create=False).snapshot()
    a = Attempt({"train_probe": 3}, None)
    a.update_iterations_completed = 2
    state = {"settlements": {"cut": {"updates_upper": 32, "status": "interrupted_upper_bound"}}}
    report = physical_cost_fields(state, a)
    assert report["physical_gradient_updates"] == 34
    assert report["active_cpu_seconds"] is None
    assert report["accounting_basis"] == "upper_bound"


def test_h1_bound_admission_without_execution(tmp_path):
    from datetime import datetime
    from cardx import scout
    from cardx.config import Config
    from cardx.event_reward import REWARD_ABI
    from cardx.files import file_sha256
    from cardx.run import deterministic_cpu, _reward_and_identity
    from cardx.transitions import write_json

    source = Path("handover/phase_h1_execution_v2")
    approval = read_json(source / "AUTHORIZATION_TREATMENT.json")
    evidence = tmp_path / source
    evidence.mkdir(parents=True)
    for key in ("configuration", "scenario_registry"):
        path = Path(approval[key])
        (tmp_path / path).write_bytes(path.read_bytes())
    config = Config(**read_json(tmp_path / approval["configuration"]))
    runner = Path("scripts/run_h1_matched_arm.py")
    approval["runner_sha256"] = file_sha256(runner)
    scenario = {**approval["scenario"], "registry_sha256": approval["scenario_registry_sha256"]}
    with deterministic_cpu(1):
        _, approval["identity"], _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=approval["reward_id"], scenario_contract=scenario)
    auth = evidence / "fixture.json"
    write_json(auth, approval)
    arm = {k: approval[k] for k in ("attempt_id", "experiment_id")}
    arm["authorization_sha256"] = file_sha256(auth)
    block = dict(status="approved", experimental_block_id=approval["experimental_block_id"],
                 arms={"treatment": arm}, current_arm="control", evidence=source.as_posix())
    state = tmp_path / "research/master_plan/PROJECT_STATE.json"
    state.parent.mkdir(parents=True)
    write_json(state, {"active_h1_execution": block})
    now = datetime.fromisoformat(approval["not_before"])

    def admit(when=now):
        return scout.admit_h1(tmp_path, auth, runner, resume=False, now=when)

    with pytest.raises(PermissionError, match="current"):
        admit()
    block["current_arm"] = "treatment"
    write_json(state, {"active_h1_execution": block})
    with pytest.raises(PermissionError, match="validity"):
        admit(datetime.fromisoformat(approval["expires"]))
    write_json(auth, {**approval, "donor": None})
    with pytest.raises(PermissionError, match="donor"):
        admit()
    write_json(auth, approval)
    admitted = admit()
    assert admitted.evidence == evidence.resolve()
    assert not admitted.root.exists()
    with pytest.raises(PermissionError, match="sealed"):
        admit()

    # Admission only. A pending transaction is verified by the worker before use.
    admitted.root.mkdir(parents=True)
    write_json(admitted.root / "run.json", {
        "identity": admitted.identity, "scenario_contract": scenario,
        "attempt_id": admitted.attempt_id, "authorization_sha256": admitted.authorization_sha256,
        "shared_ratio": admitted.shared_ratio,
    })
    write_json(admitted.root / "checkpoint_pending.json", {"synthetic": True})

    def resume():
        return scout.admit_h1(tmp_path, auth, runner, resume=True, now=now)

    with pytest.raises(ValueError, match="resume journal"):
        resume()
    journal = BudgetJournal(admitted.root / "budget", admitted.interaction_limits)
    with journal.reserve("synthetic", maxima=journal.limits, metadata={}, durable_progress=True):
        with pytest.raises(BudgetExceeded, match="Unsettled"):
            resume()
    assert resume().authorization_sha256 == admitted.authorization_sha256
    ledger = scout.authorization_ledger(tmp_path, family="h1")
    seal = read_json(ledger.path)
    seal["interactions"]["train_probe"] += 1
    ledger.path.write_text(json.dumps(seal) + "\n", encoding="utf-8")
    with pytest.raises(PermissionError, match="matching sealed"):
        resume()


def test_purpose_and_failure_subsets_are_not_double_charged(tmp_path):
    limits = {"train_probe": 4, "development": 1, "reconstruction": 1}
    journal = BudgetJournal(tmp_path, limits)
    for purpose in ("donor", "recipient", "smoke"):
        with journal.reserve(purpose, maxima=journal.snapshot()["remaining"],
                             metadata={"purpose": purpose}, durable_progress=True) as a:
            account_step("train_probe")
            a.mark_committed(train_probe=1)
            if purpose == "recipient":
                account_step("development")
                account_step("reconstruction")
                a.mark_committed(development=1, reconstruction=1)
    with pytest.raises(RuntimeError, match="abort"), journal.reserve(
            "failed", maxima={"train_probe": 1}, metadata={"purpose": "recipient"}, durable_progress=True):
        account_step("train_probe")
        raise RuntimeError("abort")
    state = journal.snapshot()
    assert state["attempted"] == limits
    assert state["charged_by_purpose"]["recipient"] == dict(limits, train_probe=2)
    assert state["charged_by_purpose"]["donor"]["train_probe"] == 1
    assert state["charged_by_purpose"]["smoke"]["train_probe"] == 1
    assert state["failed_subset"] == state["uncommitted_upper"] == dict.fromkeys(limits, 0) | {"train_probe": 1}
    assert not any(state["remaining"].values())
