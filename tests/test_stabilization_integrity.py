import pytest

from cardx.auth_seal import seal_authorization
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_ledger import check_campaign_headroom, load_campaign_ledger, record_campaign_event
from cardx.integrated.live_driver import claim_worker_dispatch, verify_campaign_grant
from cardx.integrated.live_smoke import SubprocessLiveBackend
from cardx.resources import BudgetExceeded
from scripts._integrated_live_eval_worker import canonical_episode_rows
from test_integrated_integrity_corrections import _full_auth


def test_headroom_projects_physical_total_and_preserves_measured_overrun(tmp_path):
    auth = dict(_full_auth(), total_physical_interaction_ceiling=10)
    with pytest.raises(BudgetExceeded, match="total_physical_interactions"):
        check_campaign_headroom(load_campaign_ledger(tmp_path), auth, delta={"physical_evaluation_steps": 11})
    with pytest.raises(BudgetExceeded, match="total_physical_interactions"):
        record_campaign_event(tmp_path, auth, event="eval", attempt_id="eval", delta={"physical_evaluation_steps": 11})
    assert load_campaign_ledger(tmp_path)["totals"]["total_physical_interactions"] == 11


def test_worker_claim_matches_operation_and_is_single_use(tmp_path):
    expected = {"candidate_id": "c1", "step": 500}
    backend = SubprocessLiveBackend(authorization_path=tmp_path / "auth.json", run_root=tmp_path, search_id="fixture")
    backend._claim_dispatch("a1", expected)
    with pytest.raises(H5Error, match="matching dispatcher claim"):
        claim_worker_dispatch(tmp_path, "a1", dict(expected, step=600))
    claim_worker_dispatch(tmp_path, "a1", expected)
    with pytest.raises(PermissionError, match="already sealed"):
        claim_worker_dispatch(tmp_path, "a1", expected)


def test_campaign_grant_has_a_short_explicit_validity_window(tmp_path, monkeypatch):
    monkeypatch.setattr("time.time", lambda: 100.0)
    body = dict(_full_auth(), run_root=str(tmp_path), researcher_approved=True,
                issued_epoch_seconds=90, expires_epoch_seconds=110)
    auth = seal_authorization(body)
    assert verify_campaign_grant(auth, tmp_path) == auth["authorization_sha256"]
    with pytest.raises(H5Error, match="outside its authorized time window"):
        verify_campaign_grant(seal_authorization(dict(body, expires_epoch_seconds=99)), tmp_path)


def test_evaluation_preserves_actual_wrapped_case_seed_and_unsafe_union():
    common = {
        "initial_state_sha256": "a" * 64, "initial_observation_sha256": "b" * 64,
        "success": True, "collision": False, "geometric_overlap_steps": 0, "unsafe_episode": False,
    }
    episodes = canonical_episode_rows([
        dict(common, scenario_case=10000, effective_seed=8200000, geometric_overlap_steps=1),
        dict(common, scenario_case=1, effective_seed=8190001),
    ], ["nominal-0", "nominal-1"])
    assert [row["scenario_case"] for row in episodes] == [10000, 1]
    assert [row["effective_seed"] for row in episodes] == [8200000, 8190001]
    assert episodes[0]["native_success"] and episodes[0]["unsafe_episode"] and not episodes[0]["clean_success"]
    assert episodes[1]["clean_success"]
