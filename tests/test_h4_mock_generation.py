"""Three-slot mock generation admission (no provider calls)."""
from __future__ import annotations

import pytest

from cardx.h4.composer import archived_modular_specs
from cardx.h4.generation import admit_three_slot_generation, mock_three_valid_from_archive


def test_three_valid_complete():
    maps = archived_modular_specs()
    env = mock_three_valid_from_archive(maps)
    receipt = admit_three_slot_generation(env)
    assert receipt.status == "complete"
    assert receipt.provider_calls == 0
    assert len(receipt.digests) == 3
    assert len(set(receipt.digests)) == 3


def test_duplicate_incomplete():
    maps = archived_modular_specs()
    d = maps["A"].to_dict()
    env = {"slot_0": d, "slot_1": d, "slot_2": maps["B"].to_dict()}
    receipt = admit_three_slot_generation(env)
    assert receipt.status == "incomplete"
    assert any(s.reason == "duplicate_identity" for s in receipt.slots)


def test_invalid_then_repair():
    maps = archived_modular_specs()
    bad = {"schema_version": "h4_modular_v1", "components": []}
    env = {
        "slot_0": bad,
        "slot_1": maps["B"].to_dict(),
        "slot_2": maps["C"].to_dict(),
    }
    repairs = {"slot_0": maps["A"].to_dict()}
    receipt = admit_three_slot_generation(env, repairs=repairs)
    assert receipt.status == "complete"
    assert receipt.slots[0].status == "repaired_admitted"
    assert receipt.provider_calls == 0


def test_reject_unexpected_fourth_slot():
    maps = archived_modular_specs()
    env = mock_three_valid_from_archive(maps)
    env["slot_3"] = maps["E"].to_dict()
    with pytest.raises(Exception):
        admit_three_slot_generation(env)


def test_admission_rejects_proposed_or_repaired_parent_metadata():
    maps = archived_modular_specs()
    envelope = mock_three_valid_from_archive(maps)
    original = envelope["slot_0"]
    envelope["slot_0"] = {**original, "parent_metadata": {"parent": "untrusted"}}
    receipt = admit_three_slot_generation(envelope, repairs={"slot_0": envelope["slot_0"]})
    assert receipt.slots[0].status == "rejected"
    assert "parent_metadata not allowed" in receipt.slots[0].reason
    repaired = admit_three_slot_generation(envelope, repairs={"slot_0": original})
    assert repaired.slots[0].status == "repaired_admitted"
