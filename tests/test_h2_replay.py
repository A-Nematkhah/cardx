"""Prefix-only replay leakage tests."""
from __future__ import annotations

from pathlib import Path

import pytest

from cardx.h2.replay import PrefixReplayer, load_a3

A3 = Path(__file__).resolve().parents[1] / "handover/CARDX_H2_Deep_Research_and_Architecture_Design/A3_SYNTHETIC_INPUTS.csv"


def test_future_observation_blocked():
    store = load_a3(A3)
    rep = PrefixReplayer(store, "fast")
    rep.authorize("a", 50_000)
    with pytest.raises(PermissionError, match="future leakage"):
        rep.reveal_if_authorized("a", 100_000)


def test_future_tamper_does_not_affect_authorized():
    store = load_a3(A3)
    rep = PrefixReplayer(store, "fast")
    obs50 = rep.authorize("a", 50_000)
    rep.future_suffix_tamper_check("a", 300_000, new_clean=0)
    assert rep.reveal_if_authorized("a", 50_000).clean == obs50.clean


def test_auditor_locked_until_close():
    store = load_a3(A3)
    rep = PrefixReplayer(store, "fast")
    with pytest.raises(PermissionError):
        rep.unlock_auditor()
    rep.close_for_audit()
    rep.unlock_auditor()
