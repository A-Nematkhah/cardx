"""H2 registry / admission offline tests."""
from __future__ import annotations

import pytest

from cardx.h2.contracts import ArmSpec, ReplayRegime, TaskMode
from cardx.h2.registry import AdmissionError, admit_search, get_candidate_state, pause_candidate, resume_candidate
from cardx.h2.source import bind_existing_frozen_donor


def test_live_execution_denied():
    arms = [
        ArmSpec("a", "r", "a" * 8, "L1", 0, 1, 2, 3),
        ArmSpec("b", "r2", "b" * 8, "L2", 1, 1, 2, 3),
    ]
    with pytest.raises(AdmissionError, match="LIVE_EXECUTION"):
        admit_search(
            search_id="x",
            task=TaskMode.A_BEST_FEASIBLE_AT_H,
            policy="A",
            arms=arms,
            live_execution_enabled=True,
        )


def test_duplicate_lineage_rejected():
    arms = [
        ArmSpec("a", "r", "a" * 8, "SAME", 0, 1, 2, 3),
        ArmSpec("b", "r2", "b" * 8, "SAME", 1, 1, 2, 3),
    ]
    with pytest.raises(AdmissionError, match="lineage"):
        admit_search(search_id="x", task=TaskMode.A_BEST_FEASIBLE_AT_H, policy="A", arms=arms)


def test_shared_requires_sealed_donor():
    arms = [
        ArmSpec("a", "r", "a" * 8, "L1", 0, 1, 2, 3, regime=ReplayRegime.FROZEN_SHARED_REPLAY, shared_ratio=0.5),
    ]
    with pytest.raises(AdmissionError, match="sealed donor"):
        admit_search(search_id="x", task=TaskMode.A_BEST_FEASIBLE_AT_H, policy="SHARED_UNIFORM_FULL", arms=arms)


def test_pause_resume_preserves_donor_binding():
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    arms = [
        ArmSpec(
            "r1",
            "rew",
            "c" * 8,
            "L1",
            0,
            1,
            2,
            3,
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=0.5,
            donor_digest=donor.donor_digest,
        )
    ]
    state = admit_search(
        search_id="x",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=arms,
        donor=donor,
    )
    pause_candidate(state, "r1", "test")
    resume_candidate(state, "r1", "test")
    st = get_candidate_state(state, "r1")
    assert st["donor_digest"] == donor.donor_digest
    assert st["regime"] == ReplayRegime.FROZEN_SHARED_REPLAY.value
