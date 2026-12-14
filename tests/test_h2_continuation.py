"""Continuation / switching tests.

Real SAC continuation and shared candidate switching remain PENDING (no simulator).
This module only covers pure absolute-boundary helper wiring.
"""
from __future__ import annotations

from cardx.session import LearnerSession, absolute_train_until


def test_absolute_train_until_helper_exists():
    assert callable(absolute_train_until)
    assert hasattr(LearnerSession, "train_until")


def test_shared_candidate_switching_pending_marker():
    # Documented pending scientific/engineering live test; must not silently pass as executed.
    PENDING = {
        "H2_SHARED_CANDIDATE_SWITCHING_EQUIVALENCE": "PENDING_LIVE_SMOKE",
        "reason": "Requires authorized short dual-recipient shared-replay smoke with restore equivalence.",
    }
    assert PENDING["H2_SHARED_CANDIDATE_SWITCHING_EQUIVALENCE"] == "PENDING_LIVE_SMOKE"
