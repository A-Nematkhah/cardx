"""Reference feasible-set recall must use retained@H / feasible@H, not selected feasibility."""
from __future__ import annotations

from cardx.h2.contracts import reference_feasible_set_recall


def test_reference_feasible_set_recall_uniform_vs_ppt():
    ref = ["R_A", "R_B", "R_C", "R_E"]
    assert reference_feasible_set_recall(
        reference_feasible_ids=ref,
        retained_and_evaluated_at_h=ref,
    ) == 1.0
    assert reference_feasible_set_recall(
        reference_feasible_ids=ref,
        retained_and_evaluated_at_h=["R_A", "R_B"],
    ) == 0.5
    assert reference_feasible_set_recall(
        reference_feasible_ids=ref,
        retained_and_evaluated_at_h=["R_A"],
    ) == 0.25


def test_reference_feasible_set_recall_ignores_selected_only_fallacy():
    # Selecting a feasible winner must not imply recall=1.0 when others were excluded.
    ref = ["R_A", "R_B", "R_C", "R_E"]
    assert reference_feasible_set_recall(
        reference_feasible_ids=ref,
        retained_and_evaluated_at_h=["R_B"],
    ) == 0.25
