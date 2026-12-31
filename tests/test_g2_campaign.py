"""Disposable journals, no real authority, ROS or SAC training."""
from types import SimpleNamespace

import numpy as np
import pytest

from cardx import g2_campaign as campaign, g2_grant as g, g2_steps as steps
from cardx.resources import BudgetExceeded, account_step


def run(root, stop=None):
    return campaign.run_phases(root, "offline", True, lambda: None, lambda *args: None, stop)


def test_boundary_and_integrity(tmp_path):
    assert run(tmp_path, "independent") == "STOPPED"
    before = campaign.audit(tmp_path, "offline", True)
    assert before["interactions"] == 42
    assert run(tmp_path) == "COMPLETE"
    report = campaign.audit(tmp_path, "offline", True)
    assert report["completed"] == list(g.PHASES) and report["updates"] == 0
    assert report["interactions"] == sum(sum(x.values()) for x in report["buckets"].values())
    assert run(tmp_path) == "COMPLETE" and campaign.audit(tmp_path, "offline", True) == report
    result = g.load_json_strict(tmp_path/"two_generations/receipt.json")["result"]
    assert len(result["history"]) == 2
    assert result["proposals"][1]["parent_selection_sha256"] == g.canonical_digest(result["history"][0])
    (tmp_path/"independent/independent.ckpt").write_bytes(b"changed")
    with pytest.raises(RuntimeError, match="Artifact"):
        run(tmp_path)


def test_charge_failure(tmp_path, monkeypatch):
    def exceed(*args):
        for _ in range(2001):
            account_step("development")
    monkeypatch.setattr(steps, "execute", exceed)
    with pytest.raises(BudgetExceeded):
        run(tmp_path)
    snap = g.ledger(tmp_path/"contract", "contract", "offline").snapshot()
    assert snap["attempted"]["development"] == 2000 and not snap["unknown_reserved"]
    with pytest.raises(RuntimeError, match="Failed"):
        run(tmp_path)


def test_expired_and_gap(tmp_path):
    (tmp_path/"benchmark").mkdir()
    with pytest.raises(RuntimeError, match="Incomplete"):
        run(tmp_path)
    with pytest.raises(PermissionError):
        g.check_clock(dict(issued=0), "old", g.DURATION+1)


def test_scope(tmp_path, monkeypatch):
    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "offline")
    with pytest.raises(RuntimeError, match="scope"):
        campaign.supervise(SimpleNamespace(fixture=None), tmp_path)


def test_inference_roundtrip(tmp_path):
    from cardx.gazebo_fixture import environment
    env = environment()
    try:
        obs = env.reset(seed=42)[0]
        model = steps.policy(env, 42, False)
        path = tmp_path/"model.ckpt"
        steps.save(path, model, "fixture")
        new = steps.policy(env, 43, False)
        steps.load(path, new, "fixture")
        np.testing.assert_array_equal(steps.act(model, obs), steps.act(new, obs))
        assert not new._n_updates
        with pytest.raises(RuntimeError, match="identity"):
            steps.load(path, new, "changed")
    finally:
        env.close()
