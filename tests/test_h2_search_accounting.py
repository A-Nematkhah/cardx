"""Regression: search-level cost must reconcile to authoritative smoke journal settlements."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.h2.accounting import (
    candidate_cost_breakdown,
    ledger_from_journal_snapshot,
    reconcile_smoke_resource_report,
)
from cardx.h2.contracts import gradients_for_committed

EV = Path("handover/phase_h1_h2_live_engineering_qualification")
ORIG = EV / "RESOURCE_RECONCILIATION.json"
SEARCH = EV / "SEARCH_STATE.json"


@pytest.mark.skipif(not ORIG.is_file(), reason="smoke evidence not present")
def test_smoke_journal_is_authoritative_10000_9700_7():
    original = json.loads(ORIG.read_text(encoding="utf-8"))
    search = json.loads(SEARCH.read_text(encoding="utf-8")) if SEARCH.is_file() else None
    journal = original["journal"]
    assert journal["committed"]["train_probe"] == 10_000
    assert journal["committed"]["reconstruction"] == 7
    assert journal["committed"]["development"] == 0
    updates = sum(int(s["updates_completed"]) for s in journal["settlements"].values())
    assert updates == 9_700
    planned = gradients_for_committed(4000) + gradients_for_committed(4000) + gradients_for_committed(2000)
    assert updates == planned

    ledger = ledger_from_journal_snapshot(journal, restore_ops=2, checkpoint_persist_ops=10)
    assert ledger.recipient_train == 10_000
    assert ledger.gradient_updates == 9_700
    assert ledger.reconstruction_interactions == 7
    assert ledger.peak_ram_bytes > 0
    assert ledger.peak_ram_bytes == max(
        int(s.get("peak_working_set_bytes") or 0) for s in journal["settlements"].values()
    )

    # Stale embedded search_cost must not be treated as complete.
    stale = original["search_cost"]["cost"]
    assert stale["recipient_train"] == 2_000
    assert stale["gradient_updates"] == 0
    assert stale["reconstruction_interactions"] == 0

    corrected = reconcile_smoke_resource_report(original, search_state=search)
    cost = corrected["search_cost"]["cost"]
    assert cost["recipient_train"] == 10_000
    assert cost["gradient_updates"] == 9_700
    assert cost["reconstruction_interactions"] == 7
    assert corrected["peak_rss_bytes"] > 0
    assert corrected["accounting_diagnosis"]["classification"] == "STALE_IN_MEMORY_SEARCHSTATE_SNAPSHOT"

    # Per-candidate breakdown sums to search total without double-counting worker rows.
    parts = candidate_cost_breakdown(journal)
    assert sum(p["train_probe_committed"] for p in parts.values()) == 10_000
    assert sum(p["updates_completed"] for p in parts.values()) == 9_700


@pytest.mark.skipif(not ORIG.is_file(), reason="smoke evidence not present")
def test_corrected_report_does_not_mutate_original_file(tmp_path):
    original = json.loads(ORIG.read_text(encoding="utf-8"))
    before = json.dumps(original, sort_keys=True)
    _ = reconcile_smoke_resource_report(original)
    after = ORIG.read_text(encoding="utf-8")
    assert json.dumps(json.loads(after), sort_keys=True) == before
