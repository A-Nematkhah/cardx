"""External LLM response interface — file-imported responses only (no provider calls).

Provenance kinds:
  EXTERNAL_GENUINE_API — API-verified (provider_response_id + created_at_utc required)
  EXTERNAL_GENUINE_MANUAL_CHAT — manually exported chat with researcher attestation
  ARCHIVED — historical CARD++ mappings (not LLM provenance)
  MOCK — deterministic offline fixtures (engineering only)
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping

from cardx.h4.composer import frozen_registry_manifest, modular_reward_identity, registry_digest
from cardx.h4.contracts import (
    ARCHIVE_ONLY,
    MAX_COMPONENTS,
    PARAM_BOUNDS,
    SCHEMA_VERSION,
    WEIGHT_MAX,
    ModularSpecError,
    parse_modular_spec,
)
from cardx.h4.generation import REQUIRED_SLOTS, admit_three_slot_generation
from cardx.h4.integration import seal_modular_artifact
from cardx.h5.contracts import H5Error
from cardx.transitions import write_json

PROVENANCE_KINDS = (
    "EXTERNAL_GENUINE_API",
    "EXTERNAL_GENUINE_MANUAL_CHAT",
    "ARCHIVED",
    "MOCK",
)

# Backward-compat alias rejected for unwrapped bypass; must choose API or MANUAL_CHAT.
LEGACY_EXTERNAL_GENUINE = "EXTERNAL_GENUINE"


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ModularSpecError(f"duplicate JSON key rejected: {key}")
        out[key] = value
    return out


def load_json_strict(path: Path) -> Any:
    """Parse JSON rejecting duplicate object keys before dict conversion."""
    return parse_json_strict(Path(path).read_text(encoding="utf-8"))


def parse_json_strict(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_reject_duplicate_keys)


def admit_recorded_completion(
    response: Path, *, response_sha256: str, prompt: Path, prompt_sha256: str,
    model: str, request_id: str, max_input_tokens: int, max_output_tokens: int,
) -> dict[str, Any]:
    """Validate a captured Chat Completions body locally without claiming authenticated transport."""
    raw_bytes = Path(response).read_bytes()
    if len(raw_bytes) > 1_048_576 or sha256(raw_bytes).hexdigest() != response_sha256:
        raise H5Error("recorded provider response size or digest mismatch")
    if file_digest(prompt) != prompt_sha256:
        raise H5Error("recorded provider prompt digest mismatch")
    try:
        raw = json.loads(raw_bytes.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)
        choice, = raw["choices"]
        message = choice["message"]
        usage = raw["usage"]
        input_count, output_count = usage["prompt_tokens"], usage["completion_tokens"]
        if (
            raw["model"] != model or not isinstance(raw["id"], str) or not raw["id"].strip()
            or not isinstance(request_id, str) or not request_id.strip()
            or type(raw["created"]) is not int or raw["created"] <= 0
            or choice["finish_reason"] != "stop" or message["role"] != "assistant"
            or message.get("refusal") or message.get("tool_calls")
            or type(input_count) is not int or not 1 <= input_count <= max_input_tokens
            or type(output_count) is not int or not 1 <= output_count <= max_output_tokens
            or usage["total_tokens"] != input_count + output_count
        ):
            raise ValueError("provider identities, completion status or token bounds disagree")
        created = datetime.fromtimestamp(raw["created"], timezone.utc).isoformat()
        envelope = json.loads(message["content"], object_pairs_hook=_reject_duplicate_keys)
        if not isinstance(envelope, dict) or set(envelope) != set(REQUIRED_SLOTS):
            raise ValueError("recorded completion requires exactly three slots")
    except (TypeError, ValueError, KeyError, OverflowError, OSError) as exc:
        raise H5Error("invalid recorded provider completion") from exc
    receipt = admit_three_slot_generation(envelope)
    return {
        "provenance_kind": "RECORDED_COMPLETION_LOCAL_ONLY",
        "live_verified": False, "provider_calls": 0, "authorizes_execution": False,
        "request_id": request_id, "response_id": raw["id"], "resolved_model": model,
        "created_at_utc": created, "response_sha256": response_sha256, "prompt_sha256": prompt_sha256,
        "input_tokens": input_count, "output_tokens": output_count,
        "admission": receipt.to_dict(),
    }


def h4_json_schema() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "type": "object",
        "required": ["schema_version", "components"],
        "additionalProperties": False,
        "properties": {
            "schema_version": {"const": SCHEMA_VERSION},
            "components": {
                "type": "array",
                "minItems": 1,
                "maxItems": MAX_COMPONENTS,
                "items": {
                    "type": "object",
                    "required": ["component", "params", "weight"],
                    "additionalProperties": False,
                    "properties": {
                        "component": {"type": "string", "enum": sorted(WEIGHT_MAX)},
                        "params": {"type": "object"},
                        "weight": {"type": "number"},
                    },
                },
            },
        },
        "archive_only_forbidden_for_external": sorted(ARCHIVE_ONLY),
    }


def active_component_registry() -> dict[str, Any]:
    man = frozen_registry_manifest()
    return {
        "registry": man,
        "registry_sha256": registry_digest(),
        "weight_max": dict(WEIGHT_MAX),
        "param_bounds": {k: {p: list(b) for p, b in v.items()} for k, v in PARAM_BOUNDS.items()},
        "units": {
            "margin_m": "meters",
            "floor_m": "meters",
            "clip_m": "meters",
            "speed_m_s": "meters_per_second",
            "goal_distance_m": "meters",
            "weight": "dimensionless_positive",
        },
    }


def protected_event_contract() -> dict[str, Any]:
    return {
        "rule": "unsafe_-20_precedes_success_+10; shaping suppressed on protected events",
        "implementation": "cardx.h4.composer.compose_modular_reward / fixed_task_reward",
        "invariants": [
            "unsafe_event yields fixed -20 and suppresses shaping",
            "success (when not unsafe) yields fixed +10 and suppresses shaping",
            "ordinary steps apply modular dense shaping only",
        ],
    }


def generation_prompt_packet() -> dict[str, Any]:
    return {
        "task": "circle-crossing-v0 CrowdNav continuous navigation",
        "factual_observation_spec": {
            "robot_pose_and_goal": "relative goal vector in observation",
            "human_clearance": "minimum geometric clearance meters",
            "speed": "robot speed m/s",
            "episode_bound_steps": 200,
            "success": "reach goal without collision/timeout",
            "unsafe": "collision or geometric overlap",
        },
        "objective": (
            "Propose exactly three distinct modular dense shaping rewards under h4_modular_v1."
        ),
        "exact_prompt": (
            "You are generating CARD-X H4 modular reward specifications.\n"
            f"Schema version: {SCHEMA_VERSION}\n"
            f"Allowed components: {sorted(set(WEIGHT_MAX) - set(ARCHIVE_ONLY))}\n"
            "Return a three-slot envelope JSON with keys slot_0, slot_1, slot_2."
        ),
        "bounded_repair_contract": {
            "max_repairs_per_slot": 1,
            "allowed": "schema/bounds/registry fixes only",
            "forbidden": "new scientific mechanism, archive-only components, fourth slot",
        },
    }


def file_digest(path: Path) -> str:
    return sha256(Path(path).read_bytes()).hexdigest()


def _normalize_kind(kind: str) -> str:
    if kind == LEGACY_EXTERNAL_GENUINE:
        raise H5Error(
            "EXTERNAL_GENUINE is ambiguous; use EXTERNAL_GENUINE_API or EXTERNAL_GENUINE_MANUAL_CHAT"
        )
    if kind not in PROVENANCE_KINDS:
        raise H5Error(f"unknown provenance_kind: {kind}")
    return kind


def validate_manual_chat_attestation(
    attestation: Mapping[str, Any],
    *,
    expected_response_digest: str,
) -> dict[str, Any]:
    required = (
        "attestation_kind",
        "researcher_attested",
        "attested_at_utc",
        "raw_response_sha256",
        "statement",
        "fabricated",
        "provider_response_id",
        "created_at_utc",
    )
    missing = [k for k in required if k not in attestation]
    if missing:
        raise H5Error(f"manual-chat attestation missing fields: {missing}")
    if attestation.get("attestation_kind") != "MANUAL_CHAT_RESEARCHER_ATTESTATION":
        raise H5Error("attestation_kind must be MANUAL_CHAT_RESEARCHER_ATTESTATION")
    if attestation.get("researcher_attested") is not True:
        raise H5Error("researcher_attested must be true")
    if attestation.get("fabricated") is True:
        raise H5Error("fabricated attestation rejected")
    if attestation.get("provider_response_id") is not None:
        raise H5Error("manual-chat must not fabricate provider_response_id; use null")
    if attestation.get("created_at_utc") is not None:
        raise H5Error("manual-chat must not fabricate created_at_utc; use null")
    if attestation.get("raw_response_sha256") != expected_response_digest:
        raise H5Error("attestation raw_response_sha256 mismatch vs immutable response file")
    if "API" in str(attestation.get("statement") or "") and "not" not in str(attestation.get("statement") or "").lower():
        # Soft check only via explicit flag:
        pass
    if attestation.get("claims_api_verified") is True:
        raise H5Error("manual-chat cannot claim API verification")
    return dict(attestation)


def load_external_response_envelope(
    path: Path,
    *,
    provenance_kind: str,
    expected_digest: str | None = None,
    provenance_path: Path | None = None,
    attestation_path: Path | None = None,
) -> dict[str, Any]:
    kind = _normalize_kind(provenance_kind)
    path = Path(path)
    if not path.is_file():
        raise H5Error(f"response file missing: {path}")
    digest = file_digest(path)
    if expected_digest is None:
        raise H5Error(f"{kind} requires expected_digest bound to immutable raw response")
    if digest != expected_digest:
        raise H5Error("response file digest mismatch")

    raw = load_json_strict(path)
    if not isinstance(raw, dict):
        raise ModularSpecError("envelope must be object")

    # Unwrapped slot envelope is allowed only for MOCK/ARCHIVED, never as silent EXTERNAL_GENUINE.
    if kind in ("EXTERNAL_GENUINE_API", "EXTERNAL_GENUINE_MANUAL_CHAT"):
        if set(raw.keys()) <= set(REQUIRED_SLOTS) or "provenance" not in raw:
            # Raw three-slot file must be paired with external provenance + attestation.
            if provenance_path is None:
                raise H5Error(
                    f"{kind} rejects unwrapped response without separate provenance file"
                )
            envelope = raw
            meta = load_json_strict(provenance_path)
        else:
            envelope = raw.get("envelope")
            meta = raw.get("provenance")
            if not isinstance(envelope, dict) or not isinstance(meta, dict):
                raise H5Error(f"{kind} wrapper requires envelope and provenance objects")
    elif "envelope" in raw and "provenance" in raw:
        envelope = raw["envelope"]
        meta = raw["provenance"]
    else:
        envelope = raw
        meta = {"kind": kind, "inline": True}

    if kind == "EXTERNAL_GENUINE_API":
        if meta.get("kind") not in ("EXTERNAL_GENUINE_API", "EXTERNAL_GENUINE"):
            raise H5Error("API provenance kind mismatch")
        if not meta.get("provider_response_id"):
            raise H5Error("EXTERNAL_GENUINE_API requires provider_response_id")
        if not meta.get("created_at_utc"):
            raise H5Error("EXTERNAL_GENUINE_API requires created_at_utc")
        if meta.get("fabricated") is True:
            raise H5Error("fabricated provenance rejected")
        attestation = None
    elif kind == "EXTERNAL_GENUINE_MANUAL_CHAT":
        if attestation_path is None:
            raise H5Error("EXTERNAL_GENUINE_MANUAL_CHAT requires attestation_path")
        attestation = validate_manual_chat_attestation(
            load_json_strict(attestation_path),
            expected_response_digest=digest,
        )
        if meta.get("fabricated") is True:
            raise H5Error("fabricated provenance rejected")
        if meta.get("provider_api_metadata_available") is True:
            raise H5Error("manual-chat provenance cannot claim API metadata available")
        # Bind provenance content digest claim when present.
        if meta.get("content_sha256") and meta["content_sha256"] != digest:
            raise H5Error("provenance content_sha256 mismatch vs response file")
    else:
        attestation = None
        if meta.get("kind") not in (None, kind) and meta.get("kind") != kind:
            if not meta.get("inline"):
                raise H5Error("provenance kind mismatch vs declared kind")

    if kind != "ARCHIVED":
        for slot, payload in envelope.items():
            if slot not in REQUIRED_SLOTS:
                continue
            parse_modular_spec(payload, allow_archive_only=False, allow_parent_metadata=False)

    return {
        "path": str(path.resolve()),
        "content_sha256": digest,
        "provenance": meta,
        "provenance_kind": kind,
        "attestation": attestation,
        "envelope": envelope,
        "provider_calls": 0,
    }


def admit_external_generation(
    *,
    response_path: Path,
    provenance_kind: str,
    expected_digest: str | None = None,
    provenance_path: Path | None = None,
    attestation_path: Path | None = None,
    repairs_path: Path | None = None,
    expected_spec_digests: Mapping[str, str] | None = None,
    expected_registry_sha256: str | None = None,
) -> dict[str, Any]:
    if expected_registry_sha256 is not None and registry_digest() != expected_registry_sha256:
        raise H5Error("runtime registry digest mismatch vs expected")
    loaded = load_external_response_envelope(
        response_path,
        provenance_kind=provenance_kind,
        expected_digest=expected_digest,
        provenance_path=provenance_path,
        attestation_path=attestation_path,
    )
    repairs = None
    if repairs_path is not None:
        repairs = load_json_strict(repairs_path)
    receipt = admit_three_slot_generation(loaded["envelope"], repairs=repairs)
    identities: dict[str, Any] = {}
    for result in receipt.slots:
        slot = result.slot
        digest = result.spec_digest
        if result.status not in ("admitted", "repaired_admitted"):
            if expected_spec_digests and slot in expected_spec_digests:
                raise H5Error(f"expected spec not admitted for {slot}")
            continue
        if expected_spec_digests and expected_spec_digests.get(slot) not in (None, digest):
            raise H5Error(f"spec digest mismatch for {slot}")
        identities[slot] = dict(result.identity)
    return {
        "admission": receipt.to_dict(),
        "identities": identities,
        "loaded": {
            "path": loaded["path"],
            "content_sha256": loaded["content_sha256"],
            "provenance_kind": loaded["provenance_kind"],
            "provenance": loaded["provenance"],
            "attestation": loaded.get("attestation"),
        },
        "registry_sha256": registry_digest(),
        "provider_calls": 0,
    }


def check_historical_duplicates(envelope: Mapping[str, Any]) -> dict[str, Any]:
    """Report exact content-digest collisions vs archived mappings (no ranking)."""
    from cardx.h4.composer import archived_modular_specs

    archived = archived_modular_specs()
    arch_by_digest = {spec.content_digest(): name for name, spec in archived.items()}
    hits = {}
    for slot, payload in envelope.items():
        if slot not in REQUIRED_SLOTS:
            continue
        digest = parse_modular_spec(payload, allow_archive_only=False).content_digest()
        if digest in arch_by_digest:
            hits[slot] = {"spec_sha256": digest, "archived_name": arch_by_digest[digest]}
    return {"exact_archived_duplicates": hits, "duplicate_count": len(hits)}


def seal_admitted_slots(
    *,
    root: Path,
    generation_id: str,
    envelope: Mapping[str, Any],
    admitted_slots: list[str],
) -> dict[str, Any]:
    sealed = {}
    for slot in admitted_slots:
        spec = parse_modular_spec(envelope[slot], allow_archive_only=False)
        path = Path(root) / "artifacts" / generation_id / f"{slot}.reward.json"
        identity = seal_modular_artifact(spec, path, overwrite=False, allow_archive_only=False)
        sealed[slot] = {"path": str(path), "identity": identity}
    return sealed


def export_input_packet(out_dir: Path) -> dict[str, str]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "H4_JSON_SCHEMA.json": h4_json_schema(),
        "ACTIVE_COMPONENT_REGISTRY.json": active_component_registry(),
        "PROTECTED_EVENT_CONTRACT.json": protected_event_contract(),
        "GENERATION_PROMPT_PACKET.json": generation_prompt_packet(),
        "PROVENANCE_REQUIREMENTS.json": {
            "kinds": list(PROVENANCE_KINDS),
            "manual_chat_requires": [
                "immutable_response_file",
                "content_sha256",
                "separate_provenance_file",
                "researcher_attestation_file",
                "raw_response_sha256_binding",
                "provider_response_id_null",
                "created_at_utc_null",
            ],
            "api_requires": [
                "provider_response_id",
                "created_at_utc",
                "model_id",
                "content_sha256",
            ],
            "archived_is_not_llm_provenance": True,
            "mock_is_engineering_only": True,
            "unwrapped_external_genuine_rejected": True,
            "provider_calls_in_cardx": 0,
        },
    }
    written = {}
    for name, payload in files.items():
        path = out_dir / name
        write_json(path, payload)
        written[name] = file_digest(path)
    return written


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--export-packet", type=Path)
    action.add_argument("--validate", type=Path)
    action.add_argument("--admit", type=Path)
    action.add_argument("--recorded", type=Path)
    parser.add_argument("--recorded-contract", type=Path)
    parser.add_argument("--kind", default="EXTERNAL_GENUINE_MANUAL_CHAT")
    parser.add_argument("--expected-digest", default=None)
    parser.add_argument("--provenance", type=Path, default=None)
    parser.add_argument("--attestation", type=Path, default=None)
    parser.add_argument("--repairs", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.recorded:
        if args.recorded_contract is None:
            parser.error("--recorded requires --recorded-contract")
        contract = load_json_strict(args.recorded_contract)
        out = admit_recorded_completion(args.recorded, **contract)
        print(json.dumps(out, indent=2))
        return 0 if out["admission"]["status"] == "complete" else 2
    if args.export_packet:
        digests = export_input_packet(args.export_packet)
        print(json.dumps({"exported": digests}, indent=2))
        return 0
    path = args.admit or args.validate
    if args.admit:
        out = admit_external_generation(
            response_path=path,
            provenance_kind=args.kind,
            expected_digest=args.expected_digest,
            provenance_path=args.provenance,
            attestation_path=args.attestation,
            repairs_path=args.repairs,
        )
    else:
        out = load_external_response_envelope(
            path,
            provenance_kind=args.kind,
            expected_digest=args.expected_digest,
            provenance_path=args.provenance,
            attestation_path=args.attestation,
        )
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
