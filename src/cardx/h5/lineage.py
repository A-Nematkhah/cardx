"""Separate sealed parent→child lineage (not part of H4 content digest)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping

from cardx.h5.contracts import H5Error, LINEAGE_SCHEMA_VERSION
from cardx.h5.patch import PatchResult


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


@dataclass(frozen=True)
class LineageReceipt:
    schema_version: str
    review_id: str
    parent_spec_sha256: str
    parent_executable_sha256: str
    child_spec_sha256: str
    child_executable_sha256: str
    patch_digest: str
    evidence_digest: str
    registry_sha256: str
    authorization_reference: str | None
    status: str
    cost_accounting_note: str
    lineage_digest: str
    complete: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "review_id": self.review_id,
            "parent_spec_sha256": self.parent_spec_sha256,
            "parent_executable_sha256": self.parent_executable_sha256,
            "child_spec_sha256": self.child_spec_sha256,
            "child_executable_sha256": self.child_executable_sha256,
            "patch_digest": self.patch_digest,
            "evidence_digest": self.evidence_digest,
            "registry_sha256": self.registry_sha256,
            "authorization_reference": self.authorization_reference,
            "status": self.status,
            "cost_accounting_note": self.cost_accounting_note,
            "lineage_digest": self.lineage_digest,
            "complete": self.complete,
            "scientific_notes": {
                "operational_rollback": "to independently verified frozen parent policy only",
                "scientific_comparator": "equal-budget continued-parent branch required",
                "child_fresh_learner": True,
                "no_weight_transfer": True,
                "heuristic_gate_not_causal": True,
            },
        }


def seal_lineage(
    *,
    review_id: str,
    patch_result: PatchResult,
    evidence_digest: str,
    authorization_reference: str | None = None,
    status: str = "PROPOSED_OFFLINE_ONLY",
) -> LineageReceipt:
    if not evidence_digest:
        raise H5Error("evidence_digest required for lineage")
    if not review_id:
        raise H5Error("review_id required")
    body = {
        "schema_version": LINEAGE_SCHEMA_VERSION,
        "review_id": review_id,
        "parent_spec_sha256": patch_result.parent_spec_sha256,
        "parent_executable_sha256": patch_result.parent_executable_sha256,
        "child_spec_sha256": patch_result.child_spec.content_digest(),
        "child_executable_sha256": patch_result.child_identity["composer_sha256"],
        "patch_digest": patch_result.patch_digest,
        "evidence_digest": evidence_digest,
        "registry_sha256": patch_result.registry_sha256,
        "authorization_reference": authorization_reference,
        "status": status,
        "cost_accounting_note": (
            "future experiments must charge diagnostics, failed edits, generation, "
            "relabel, train, eval, reconstruction; logical vs physical shared-prefix "
            "costs reported separately"
        ),
    }
    digest = sha256(_canonical_json(body).encode("utf-8")).hexdigest()
    return LineageReceipt(
        schema_version=LINEAGE_SCHEMA_VERSION,
        review_id=review_id,
        parent_spec_sha256=body["parent_spec_sha256"],
        parent_executable_sha256=body["parent_executable_sha256"],
        child_spec_sha256=body["child_spec_sha256"],
        child_executable_sha256=body["child_executable_sha256"],
        patch_digest=body["patch_digest"],
        evidence_digest=evidence_digest,
        registry_sha256=body["registry_sha256"],
        authorization_reference=authorization_reference,
        status=status,
        cost_accounting_note=body["cost_accounting_note"],
        lineage_digest=digest,
        complete=True,
    )


def publish_lineage_atomic(receipt: LineageReceipt, directory: Path) -> Path:
    """Atomic publish with .complete marker; idempotent overwrite refused if digest differs."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "LINEAGE.json"
    complete = directory / "LINEAGE.json.complete"
    payload = _canonical_json(receipt.to_dict()) + "\n"
    if path.is_file() and complete.is_file():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing.get("lineage_digest") != receipt.lineage_digest:
            raise H5Error("lineage publish conflict: different digest already sealed")
        return path
    tmp = directory / "LINEAGE.json.tmp"
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(path)
    complete.write_text(receipt.lineage_digest + "\n", encoding="utf-8")
    return path


def verify_lineage_sealed(directory: Path, *, expected_digest: str | None = None) -> Mapping[str, Any]:
    path = directory / "LINEAGE.json"
    complete = directory / "LINEAGE.json.complete"
    if not path.is_file() or not complete.is_file():
        raise H5Error("lineage incomplete: missing file or .complete marker")
    data = json.loads(path.read_text(encoding="utf-8"))
    marker = complete.read_text(encoding="utf-8").strip()
    if data.get("lineage_digest") != marker:
        raise H5Error("tampered lineage: digest != complete marker")
    recomputed = sha256(
        _canonical_json({k: v for k, v in data.items() if k != "lineage_digest" and k != "scientific_notes" and k != "complete"}).encode(
            "utf-8"
        )
    )
    # Recompute from seal_lineage body fields only
    body = {
        "schema_version": data["schema_version"],
        "review_id": data["review_id"],
        "parent_spec_sha256": data["parent_spec_sha256"],
        "parent_executable_sha256": data["parent_executable_sha256"],
        "child_spec_sha256": data["child_spec_sha256"],
        "child_executable_sha256": data["child_executable_sha256"],
        "patch_digest": data["patch_digest"],
        "evidence_digest": data["evidence_digest"],
        "registry_sha256": data["registry_sha256"],
        "authorization_reference": data.get("authorization_reference"),
        "status": data["status"],
        "cost_accounting_note": data["cost_accounting_note"],
    }
    expect = sha256(_canonical_json(body).encode("utf-8")).hexdigest()
    if data.get("lineage_digest") != expect:
        raise H5Error("tampered lineage: content digest mismatch")
    if expected_digest is not None and expect != expected_digest:
        raise H5Error("lineage digest mismatch vs expected")
    return data
