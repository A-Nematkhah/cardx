"""Strict three-slot mock/archived modular generation (no LLM / no API)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Mapping

from cardx.h4.composer import modular_reward_identity
from cardx.h4.contracts import ModularSpecError, parse_modular_spec  # noqa: F401 — re-export path

REQUIRED_SLOTS = ("slot_0", "slot_1", "slot_2")


@dataclass(frozen=True)
class SlotResult:
    slot: str
    status: str  # admitted | rejected | repaired_admitted | abstain
    reason: str
    spec_digest: str | None
    identity: Mapping[str, str] | None
    repair_used: bool


@dataclass(frozen=True)
class GenerationReceipt:
    status: str  # complete | incomplete
    provider_calls: int
    slots: tuple[SlotResult, ...]
    digests: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "provider_calls": self.provider_calls,
            "slots": [
                {
                    "slot": s.slot,
                    "status": s.status,
                    "reason": s.reason,
                    "spec_digest": s.spec_digest,
                    "identity": dict(s.identity) if s.identity else None,
                    "repair_used": s.repair_used,
                }
                for s in self.slots
            ],
            "digests": list(self.digests),
            "receipt_sha256": sha256(
                json.dumps(
                    {
                        "status": self.status,
                        "provider_calls": self.provider_calls,
                        "digests": list(self.digests),
                        "slot_status": [s.status for s in self.slots],
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest(),
        }


def _try_parse(payload: Any) -> tuple[Any, str | None]:
    try:
        if isinstance(payload, (str, bytes, bytearray)):
            spec = parse_modular_spec(payload, allow_archive_only=False)
        else:
            spec = parse_modular_spec(payload, allow_archive_only=False)
        return spec, None
    except ModularSpecError as exc:
        return None, str(exc)
    except Exception as exc:  # noqa: BLE001 — strict admission surface
        return None, f"parse_error:{type(exc).__name__}:{exc}"


def admit_three_slot_generation(
    envelope: Mapping[str, Any],
    *,
    repairs: Mapping[str, Any] | None = None,
) -> GenerationReceipt:
    """Admit exactly three distinct modular slots. No fourth candidate. provider_calls=0.

    repairs: optional one repair payload per slot name (simulated, not LLM).
    Unexpected envelope or repair keys are rejected (not silently ignored).
    """
    repairs = repairs or {}
    unexpected_env = set(envelope.keys()) - set(REQUIRED_SLOTS)
    if unexpected_env:
        raise ModularSpecError(f"unexpected generation slots: {sorted(unexpected_env)}")
    unexpected_rep = set(repairs.keys()) - set(REQUIRED_SLOTS)
    if unexpected_rep:
        raise ModularSpecError(f"unexpected repair keys: {sorted(unexpected_rep)}")
    results: list[SlotResult] = []
    digests: list[str] = []
    seen: set[str] = set()

    for slot in REQUIRED_SLOTS:
        if slot not in envelope:
            results.append(
                SlotResult(slot, "abstain", "missing_slot", None, None, False)
            )
            continue
        spec, err = _try_parse(envelope[slot])
        repair_used = False
        if err is not None:
            if slot in repairs:
                spec, err2 = _try_parse(repairs[slot])
                repair_used = True
                if err2 is not None:
                    results.append(
                        SlotResult(
                            slot,
                            "rejected",
                            f"invalid_after_repair:{err2}",
                            None,
                            None,
                            True,
                        )
                    )
                    continue
            else:
                results.append(
                    SlotResult(slot, "rejected", f"invalid:{err}", None, None, False)
                )
                continue
        assert spec is not None
        digest = spec.content_digest()
        if digest in seen:
            # Duplicate: allow one in-slot repair if provided and distinct
            if slot in repairs and not repair_used:
                alt, err3 = _try_parse(repairs[slot])
                repair_used = True
                if err3 is None and alt is not None and alt.content_digest() not in seen:
                    spec = alt
                    digest = spec.content_digest()
                else:
                    results.append(
                        SlotResult(
                            slot,
                            "rejected",
                            "duplicate_identity",
                            digest,
                            None,
                            repair_used,
                        )
                    )
                    continue
            else:
                results.append(
                    SlotResult(
                        slot,
                        "rejected",
                        "duplicate_identity",
                        digest,
                        None,
                        repair_used,
                    )
                )
                continue
        seen.add(digest)
        digests.append(digest)
        identity = modular_reward_identity(spec)
        status = "repaired_admitted" if repair_used else "admitted"
        results.append(
            SlotResult(slot, status, "ok", digest, identity, repair_used)
        )

    admitted = [r for r in results if r.status in ("admitted", "repaired_admitted")]
    status = "complete" if len(admitted) == 3 and len(set(digests)) == 3 else "incomplete"
    return GenerationReceipt(
        status=status,
        provider_calls=0,
        slots=tuple(results),
        digests=tuple(digests),
    )


def mock_three_valid_from_archive(mappings: Mapping[str, Any]) -> dict[str, Any]:
    """Build a mock envelope from three archived slots (A,B,C by default)."""
    keys = [k for k in ("A", "B", "C") if k in mappings]
    if len(keys) < 3:
        raise ValueError("need three archived mappings")
    return {
        "slot_0": mappings[keys[0]].to_dict(),
        "slot_1": mappings[keys[1]].to_dict(),
        "slot_2": mappings[keys[2]].to_dict(),
    }
