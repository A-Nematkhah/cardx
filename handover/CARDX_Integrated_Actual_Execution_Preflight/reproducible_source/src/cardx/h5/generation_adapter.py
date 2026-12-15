"""Next-generation three-slot adapter: optional H5 child occupies one slot."""
from __future__ import annotations

from typing import Any, Mapping

from cardx.h4.contracts import ModularRewardSpec, ModularSpecError
from cardx.h4.generation import REQUIRED_SLOTS, admit_three_slot_generation
from cardx.h5.contracts import H5Error


def build_next_generation_envelope(
    *,
    independent_mock_a: Mapping[str, Any] | ModularRewardSpec,
    independent_mock_b: Mapping[str, Any] | ModularRewardSpec,
    refined_child: Mapping[str, Any] | ModularRewardSpec | None,
    child_slot: str = "slot_0",
) -> dict[str, Any]:
    """Place optional refined child in one of slot_0/1/2 plus two independent mocks.

    No fourth candidate. If refined_child is None, all three slots are independent mocks
    (caller must supply a third mock via refined_child=None and pass three via kwargs — 
    use build_ordinary_three_slot instead).
    """
    if child_slot not in REQUIRED_SLOTS:
        raise H5Error(f"child_slot must be one of {REQUIRED_SLOTS}")

    def _payload(x: Mapping[str, Any] | ModularRewardSpec) -> dict[str, Any]:
        if isinstance(x, ModularRewardSpec):
            return x.to_dict()
        return dict(x)

    if refined_child is None:
        raise H5Error("use build_ordinary_three_slot when no refined child")

    others = [s for s in REQUIRED_SLOTS if s != child_slot]
    envelope = {
        child_slot: _payload(refined_child),
        others[0]: _payload(independent_mock_a),
        others[1]: _payload(independent_mock_b),
    }
    if set(envelope) != set(REQUIRED_SLOTS):
        raise H5Error("envelope must contain exactly three slots")
    return envelope


def build_ordinary_three_slot(
    a: Mapping[str, Any] | ModularRewardSpec,
    b: Mapping[str, Any] | ModularRewardSpec,
    c: Mapping[str, Any] | ModularRewardSpec,
) -> dict[str, Any]:
    def _payload(x: Mapping[str, Any] | ModularRewardSpec) -> dict[str, Any]:
        if isinstance(x, ModularRewardSpec):
            return x.to_dict()
        return dict(x)

    return {"slot_0": _payload(a), "slot_1": _payload(b), "slot_2": _payload(c)}


def admit_with_optional_h5_child(
    envelope: Mapping[str, Any],
    *,
    repairs: Mapping[str, Any] | None = None,
    already_admitted_generation: bool = False,
) -> dict[str, Any]:
    """H4 validation; no mutation of already admitted generations; no live training."""
    if already_admitted_generation:
        raise H5Error("cannot mutate already admitted generation")
    try:
        receipt = admit_three_slot_generation(envelope, repairs=repairs)
    except ModularSpecError as exc:
        raise H5Error(str(exc)) from exc
    admitted = [s for s in receipt.slots if s.status in ("admitted", "repaired_admitted")]
    return {
        "receipt": receipt.to_dict(),
        "admitted_count": len(admitted),
        "complete": receipt.status == "complete",
        "provider_calls": receipt.provider_calls,
        "full_training_candidates_max": 1,
        "h5_authorizes_training": False,
        "h5_authorizes_generation": False,
        "h5_authorizes_release": False,
        "notes": "At most one distinct candidate may later receive full training under H2 authority",
    }


def reject_fourth_slot(envelope: Mapping[str, Any]) -> None:
    if any(k not in REQUIRED_SLOTS for k in envelope):
        raise H5Error("fourth or unknown slot rejected")
    if len(envelope) > 3:
        raise H5Error("fourth candidate rejected")
