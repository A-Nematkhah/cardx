"""Donor selection / binding offline tests."""
from __future__ import annotations

import pytest

from cardx.h2.contracts import EXPECTED_DONOR_DIGEST, DonorSelectionPolicy
from cardx.h2.source import (
    bind_existing_frozen_donor,
    donor_inclusive_cost_report,
    seal_in_search_donor,
    select_donor,
)


def test_precommitted_ordinal_donor():
    prov = select_donor(["c0", "c1", "c2"], policy=DonorSelectionPolicy.PRECOMMITTED_ORDINAL, ordinal_index=0)
    assert prov.selected_candidate_id == "c0"
    assert prov.sealed is False
    assert "performance" not in prov.available_information


def test_seeded_random_donor_deterministic():
    a = select_donor(["c0", "c1", "c2"], policy=DonorSelectionPolicy.SEEDED_RANDOM, selection_seed=7)
    b = select_donor(["c0", "c1", "c2"], policy=DonorSelectionPolicy.SEEDED_RANDOM, selection_seed=7)
    assert a.selected_candidate_id == b.selected_candidate_id


def test_existing_frozen_donor_digest():
    prov = bind_existing_frozen_donor(verify_filesystem=False)
    assert prov.sealed is True
    assert prov.donor_digest == EXPECTED_DONOR_DIGEST


def test_frozen_donor_preflight_rejects_replaced_manifest(tmp_path):
    (tmp_path / "manifest.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="frozen donor manifest digest mismatch"):
        bind_existing_frozen_donor(path=str(tmp_path), verify_filesystem=True)


def test_seal_in_search():
    prov = select_donor(["c0", "c1"], policy=DonorSelectionPolicy.EXPLICIT, explicit_id="c1")
    sealed = seal_in_search_donor(prov, published_digest="ab" * 32, path="runs/fake/transitions")
    assert sealed.sealed and sealed.donor_digest == "ab" * 32
    with pytest.raises(ValueError):
        seal_in_search_donor(sealed, published_digest="cd" * 32, path="x")


def test_donor_inclusive_report_does_not_recharge_history():
    rep = donor_inclusive_cost_report(incremental_recipient_train=800_000, incremental_eval=0)
    assert rep["incremental_execution"]["in_search_donor_train_charged_now"] == 0
    assert rep["analytical_donor_inclusive"]["historical_donor_train"] == 300_000
