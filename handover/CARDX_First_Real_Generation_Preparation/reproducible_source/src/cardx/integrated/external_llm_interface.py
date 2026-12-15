"""External LLM response interface — file-imported responses only (no provider calls).

Distinguishes:
  EXTERNAL_GENUINE — researcher-supplied immutable response files with provenance
  ARCHIVED — mapped historical CARD++ rewards (not LLM provenance)
  MOCK — deterministic offline fixtures (engineering only)
"""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping

from cardx.h4.composer import frozen_registry_manifest, registry_digest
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

PROVENANCE_KINDS = ("EXTERNAL_GENUINE", "ARCHIVED", "MOCK")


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
            "Propose exactly three distinct modular dense shaping rewards under h4_modular_v1. "
            "Do not invent components outside the active registry. "
            "Respect parameter units and bounds. "
            "Protected events must not be overridden by shaping."
        ),
        "exact_prompt": (
            "You are generating CARD-X H4 modular reward specifications.\n"
            f"Schema version: {SCHEMA_VERSION}\n"
            f"Allowed components: {sorted(set(WEIGHT_MAX) - set(ARCHIVE_ONLY))}\n"
            f"Weight maxima: { {k: WEIGHT_MAX[k] for k in WEIGHT_MAX if k not in ARCHIVE_ONLY} }\n"
            f"Param bounds: { {k: PARAM_BOUNDS[k] for k in PARAM_BOUNDS if k not in ARCHIVE_ONLY} }\n"
            "Return a three-slot envelope JSON with keys slot_0, slot_1, slot_2.\n"
            "Each slot value must be {schema_version, components:[{component, params, weight}]}.\n"
            "Slots must be mutually distinct by content digest.\n"
            "Do not include archive-only components.\n"
            "Do not call tools or APIs; emit the envelope only."
        ),
        "three_slot_response_envelope": {
            "slot_0": {"schema_version": SCHEMA_VERSION, "components": []},
            "slot_1": {"schema_version": SCHEMA_VERSION, "components": []},
            "slot_2": {"schema_version": SCHEMA_VERSION, "components": []},
        },
        "bounded_repair_contract": {
            "max_repairs_per_slot": 1,
            "allowed": "schema/bounds/registry fixes only",
            "forbidden": "new scientific mechanism, archive-only components, fourth slot",
        },
    }


def file_digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def load_external_response_envelope(
    path: Path,
    *,
    provenance_kind: str,
    expected_digest: str | None = None,
) -> dict[str, Any]:
    if provenance_kind not in PROVENANCE_KINDS:
        raise H5Error(f"unknown provenance_kind: {provenance_kind}")
    if provenance_kind == "EXTERNAL_GENUINE" and expected_digest is None:
        raise H5Error("EXTERNAL_GENUINE requires expected_digest (do not fabricate provenance)")
    path = Path(path)
    if not path.is_file():
        raise H5Error(f"response file missing: {path}")
    digest = file_digest(path)
    if expected_digest is not None and digest != expected_digest:
        raise H5Error("response file digest mismatch")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ModularSpecError("envelope must be object")
    # Optional wrapper with provenance metadata.
    if "envelope" in raw and "provenance" in raw:
        envelope = raw["envelope"]
        meta = raw["provenance"]
        if meta.get("kind") != provenance_kind:
            raise H5Error("provenance kind mismatch vs declared kind")
        if provenance_kind == "EXTERNAL_GENUINE" and not meta.get("provider_response_id"):
            raise H5Error("EXTERNAL_GENUINE requires provider_response_id in provenance")
        if provenance_kind == "EXTERNAL_GENUINE" and meta.get("fabricated") is True:
            raise H5Error("fabricated provenance rejected")
    else:
        envelope = raw
        meta = {"kind": provenance_kind, "inline": True}
    if provenance_kind != "ARCHIVED":
        # Reject archive-only components for genuine/mock external path.
        for slot, payload in envelope.items():
            if slot not in REQUIRED_SLOTS:
                continue
            parse_modular_spec(payload, allow_archive_only=False)
    return {
        "path": str(path.resolve()),
        "content_sha256": digest,
        "provenance": meta,
        "provenance_kind": provenance_kind,
        "envelope": envelope,
    }


def admit_external_generation(
    *,
    response_path: Path,
    provenance_kind: str,
    expected_digest: str | None = None,
    repairs_path: Path | None = None,
) -> dict[str, Any]:
    loaded = load_external_response_envelope(
        response_path, provenance_kind=provenance_kind, expected_digest=expected_digest
    )
    repairs = None
    if repairs_path is not None:
        repairs = json.loads(Path(repairs_path).read_text(encoding="utf-8"))
    receipt = admit_three_slot_generation(loaded["envelope"], repairs=repairs)
    return {
        "admission": receipt.to_dict(),
        "loaded": {
            "path": loaded["path"],
            "content_sha256": loaded["content_sha256"],
            "provenance_kind": loaded["provenance_kind"],
            "provenance": loaded["provenance"],
        },
        "provider_calls": 0,
        "import_commands": {
            "validate": (
                "python -m cardx.integrated.external_llm_interface "
                f"--validate {response_path} --kind {provenance_kind}"
                + (f" --expected-digest {expected_digest}" if expected_digest else "")
            ),
            "admit": (
                "python -m cardx.integrated.external_llm_interface "
                f"--admit {response_path} --kind {provenance_kind}"
                + (f" --expected-digest {expected_digest}" if expected_digest else "")
            ),
        },
    }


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
            "external_genuine_requires": [
                "immutable_response_file",
                "content_sha256",
                "provider_response_id",
                "model_id",
                "created_at_utc",
                "no_fabricated_flag",
            ],
            "archived_is_not_llm_provenance": True,
            "mock_is_engineering_only": True,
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
    parser.add_argument("--export-packet", type=Path, default=None)
    parser.add_argument("--validate", type=Path, default=None)
    parser.add_argument("--admit", type=Path, default=None)
    parser.add_argument("--kind", choices=PROVENANCE_KINDS, default="EXTERNAL_GENUINE")
    parser.add_argument("--expected-digest", default=None)
    parser.add_argument("--repairs", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.export_packet:
        digests = export_input_packet(args.export_packet)
        print(json.dumps({"exported": digests}, indent=2))
        return 0
    path = args.admit or args.validate
    if path is None:
        parser.error("specify --export-packet, --validate, or --admit")
    if args.admit:
        out = admit_external_generation(
            response_path=path,
            provenance_kind=args.kind,
            expected_digest=args.expected_digest,
            repairs_path=args.repairs,
        )
    else:
        out = load_external_response_envelope(
            path, provenance_kind=args.kind, expected_digest=args.expected_digest
        )
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
