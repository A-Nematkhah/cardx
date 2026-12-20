import itertools
from statistics import NormalDist

import pytest

from cardx.integrated.adaptive_stopping import StoppingThresholds, bounds, decide, decide_qualification_smoke
from cardx.h5.contracts import H5Error


def test_offline_scope_blocks_legacy_entry_points_and_physical_dispatch(tmp_path, monkeypatch):
    from cardx.checkpoint import advance
    from cardx.crowdnav import MeteredCrowdSim, RandomizedH15CrowdSim
    from cardx.evaluation import evaluate
    from cardx.integrated.live_smoke import SubprocessLiveBackend
    from cardx.run import train

    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "offline")
    backend = SubprocessLiveBackend(authorization_path=tmp_path / "nonexistent.json",
                                    run_root=tmp_path / "campaign", search_id="offline")
    for simulator in (MeteredCrowdSim, RandomizedH15CrowdSim):
        with pytest.raises(PermissionError, match="simulator initialization"):
            simulator()
    with pytest.raises(PermissionError, match="learner execution"):
        train(tmp_path / "native", config_file=tmp_path / "nonexistent.json")
    with pytest.raises(PermissionError, match="learner execution"):
        advance(None, 1, horizon=1)
    with pytest.raises(PermissionError, match="evaluation dispatch"):
        evaluate(None, 0, 1)
    with pytest.raises(PermissionError, match="learner dispatch"):
        backend.train_until()
    with pytest.raises(PermissionError, match="evaluation dispatch"):
        backend.evaluate_development()
    assert not list(tmp_path.iterdir())


def test_reserved_scope_requires_reservation_and_matching_role(tmp_path, monkeypatch):
    from cardx.resources import BudgetJournal, require_physical_execution

    monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "reserved")
    with pytest.raises(PermissionError, match="active resource reservation"):
        require_physical_execution("simulator initialization")
    journal = BudgetJournal(tmp_path, {"development": 1})
    with journal.reserve("synthetic", maxima={"development": 1}, metadata={}):
        require_physical_execution("evaluation", bucket="development")
        with pytest.raises(PermissionError, match="active resource reservation"):
            require_physical_execution("learner", bucket="train_probe")
        monkeypatch.setenv("CARDX_EXECUTION_SCOPE", "offline")
        with pytest.raises(PermissionError, match="Offline authorization"):
            require_physical_execution("evaluation", bucket="development")


def test_wilson_endpoints_invert_one_sided_score_test_at_all_panel_counts():
    n = 20
    z = NormalDist().inv_cdf(.95)
    assert bounds(0, n)[0] == 0
    assert bounds(n, n)[1] == 1
    for successes in range(n + 1):
        for endpoint in bounds(successes, n):
            if 0 < endpoint < 1:
                score = (successes / n - endpoint) / ((endpoint * (1 - endpoint) / n) ** .5)
                assert abs(score) == pytest.approx(z, abs=1e-12)


def test_frozen_ags_target_is_reachable_and_exact_over_all_safe_count_pairs():
    policy = StoppingThresholds()
    got = []
    for a, b in itertools.product(range(21), repeat=2):
        looks = _looks((100_000, 300_000), 20, (a, b))
        outcome = decide(1, looks, ["a"], {"can_dispatch": True}, policy)
        if outcome["reason"] == "DEVELOPMENT_TARGET_ATTAINED":
            got.append((a, b))
    assert got == [(19, 19), (19, 20), (20, 19), (20, 20)]


def _looks(ages, n, counts):
    return [{"source_role": "development", "generation": 1, "candidate_id": "a", "age": age,
             "episode_count": n, "clean_success": clean, "unsafe_episodes": 0}
            for age, clean in zip(ages, counts)]


def test_smoke_ags_cannot_report_success_even_with_perfect_small_panels():
    looks = _looks((1000, 2000), 1, (1, 1))
    outcome = decide_qualification_smoke(1, looks, ["a"], {"can_dispatch": True}, StoppingThresholds())
    assert outcome["reason"] == "CONTINUE" and outcome["qualification_only"] is True
    with pytest.raises(H5Error, match="incompatible development evidence"):
        decide(1, looks, ["a"], {"can_dispatch": True}, StoppingThresholds())
