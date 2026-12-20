"""Donor acquisition and frozen shared-bank binding contracts (offline)."""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict
from pathlib import Path
from typing import Optional, Sequence

from cardx.files import file_sha256
from cardx.environment_profile import H15, environment_contract
from cardx.h2.contracts import (
    EXPECTED_DONOR_DIGEST,
    EXPECTED_DONOR_PATH,
    H,
    DonorMode,
    DonorProvenance,
    DonorSelectionPolicy,
)


ROOT = Path(__file__).resolve().parents[3]
FROZEN_DONOR_MANIFEST_SHA256 = "9231f30033b4f2c47ca174ab807a66913367a7e729cafb1aed7efd43f2d1307a"


def pool_digest(candidate_ids: Sequence[str]) -> str:
    payload = json.dumps(list(candidate_ids), separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def select_donor(
    candidate_ids: Sequence[str],
    *,
    policy: DonorSelectionPolicy,
    explicit_id: Optional[str] = None,
    selection_seed: Optional[int] = None,
    ordinal_index: int = 0,
) -> DonorProvenance:
    """Select donor before outcome-dependent information is observed."""
    ids = list(candidate_ids)
    if not ids:
        raise ValueError("empty candidate pool")
    digest = pool_digest(ids)
    available = "candidate_ids_and_precommitted_ordering_only"
    if policy == DonorSelectionPolicy.EXPLICIT:
        if explicit_id is None or explicit_id not in ids:
            raise ValueError("explicit donor must be in the admitted pool")
        selected = explicit_id
    elif policy == DonorSelectionPolicy.PRECOMMITTED_ORDINAL:
        selected = ids[int(ordinal_index) % len(ids)]
    elif policy == DonorSelectionPolicy.SEEDED_RANDOM:
        if selection_seed is None:
            raise ValueError("selection_seed required for SEEDED_RANDOM")
        rng = random.Random(int(selection_seed))
        selected = rng.choice(ids)
    else:
        raise ValueError(f"unknown donor selection policy {policy}")
    return DonorProvenance(
        mode=DonorMode.IN_SEARCH,
        selection_policy=policy,
        selected_candidate_id=selected,
        selection_seed=selection_seed,
        pool_digest=digest,
        available_information=available,
        donor_digest=None,
        donor_path=None,
        donor_horizon=H,
        sealed=False,
        selection_notes="pre-outcome donor selection; no performance leakage",
    )


def bind_existing_frozen_donor(
    *,
    path: str = EXPECTED_DONOR_PATH,
    expected_digest: str = EXPECTED_DONOR_DIGEST,
    verify_filesystem: bool = False,
) -> DonorProvenance:
    """Mode A — existing frozen donor. Optional filesystem verify; never trains."""
    digest = expected_digest
    notes = "historical_donor_analytical_cost_not_recharged"
    if verify_filesystem:
        archive = ROOT / path
        if not archive.exists():
            raise FileNotFoundError(f"donor archive missing: {archive}")
        if expected_digest != EXPECTED_DONOR_DIGEST:
            raise ValueError("no content manifest pin for the requested frozen donor")
        manifest_path = archive / "manifest.json"
        if file_sha256(manifest_path) != FROZEN_DONOR_MANIFEST_SHA256:
            raise ValueError("frozen donor manifest digest mismatch")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for shard in manifest["shards"]:
            if shard["active"] and file_sha256(archive / shard["file"]) != shard["sha256"]:
                raise ValueError(f"frozen donor shard digest mismatch: {shard['file']}")
        sidecar = archive.parent / "DONOR_DIGEST.txt"
        if sidecar.is_file():
            digest = sidecar.read_text(encoding="utf-8").strip()
            if digest != expected_digest:
                raise ValueError(f"donor digest mismatch: {digest} != {expected_digest}")
        notes = "frozen_manifest_and_active_shards_verified"
    return DonorProvenance(
        mode=DonorMode.EXISTING_FROZEN,
        selection_policy=DonorSelectionPolicy.EXPLICIT,
        selected_candidate_id=None,
        selection_seed=None,
        pool_digest="",
        available_information="prequalified_archive_identity",
        donor_digest=digest,
        donor_path=path,
        donor_horizon=H,
        sealed=True,
        selection_notes=notes,
    )


def bind_campaign_donor(metadata, *, verify_filesystem, smoke_digest=None):
    """Keep the original H10 pin and admit explicitly pinned H15 training archives."""
    contract = metadata.get("environment_contract")
    if contract is None:
        return bind_existing_frozen_donor(
            path=str(metadata.get("path") or EXPECTED_DONOR_PATH),
            expected_digest=str(metadata.get("expected_digest") or EXPECTED_DONOR_DIGEST),
            verify_filesystem=verify_filesystem,
        )
    if contract != environment_contract(H15):
        raise ValueError("Unrecognized campaign donor environment")
    path = Path(metadata["path"])
    horizon = H
    if metadata.get("smoke_only") or smoke_digest is not None:
        from cardx.integrated.campaign_donor import SMOKE_DONOR_STEPS
        if (not smoke_digest or metadata.get("smoke_only") is not True
                or metadata.get("eligible_for_reuse") is not False
                or metadata.get("smoke_authorization_sha256") != smoke_digest):
            raise ValueError("Smoke donor cannot be selected by a production grant")
        horizon = SMOKE_DONOR_STEPS
        seal_path = path.resolve().parents[1] / "SMOKE_NAMESPACE.json"
        if metadata.get("experience_bank_version") == 2:
            publication = Path(metadata["bank_publication"]).resolve()
            if publication != path.resolve().parent / "BANK.json":
                raise ValueError("Invalid DEB smoke publication namespace")
            seal_path = publication.parents[2] / "donor" / "SMOKE_NAMESPACE.json"
        if verify_filesystem and json.loads(seal_path.read_text(encoding="utf-8")) != {
            "grant_sha256": smoke_digest, "production_eligible": False,
        }:
            raise ValueError("Smoke donor namespace seal mismatch")
    elif (path.resolve().parents[1] / "SMOKE_NAMESPACE.json").exists():
        raise ValueError("Smoke donor archive is outside the production donor namespace")
    from cardx.experience.bank import _reject_forbidden_path
    _reject_forbidden_path(path)
    lowered = path.resolve().as_posix().lower()
    if any(marker in lowered for marker in ("/development/", "/verification/", "/validation/", "/held_out/", "/held-out/")):
        raise ValueError("H15 donor archive cannot be a development, verification, or held-out path")
    if metadata.get("partition") not in (None, "training"):
        raise ValueError("H15 donor archive must be a training partition")
    digests = (metadata.get("expected_digest"), metadata.get("manifest_sha256"))
    if not path.is_absolute() or any(
        not isinstance(value, str) or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value) for value in digests
    ):
        raise ValueError("H15 requires an absolute archive and explicit content and manifest pins")
    if "experience_bank_version" in metadata:
        from cardx.integrated.dynamic_bank import verify_publication

        verify_publication(metadata, verify_filesystem=verify_filesystem)
    if verify_filesystem:
        from cardx.transitions import load_manifest

        manifest, head = load_manifest(path)
        if (file_sha256(path / "manifest.json") != metadata["manifest_sha256"]
                or manifest["identity"].get("environment_contract") != contract
                or head["step"] != horizon):
            raise ValueError("H15 donor archive has incompatible identity, horizon or manifest")
        for shard in manifest["shards"]:
            if shard["active"] and file_sha256(path / shard["file"]) != shard["sha256"]:
                raise ValueError(f"H15 donor shard digest mismatch: {shard['file']}")
    return DonorProvenance(
        mode=DonorMode.EXISTING_FROZEN, selection_policy=DonorSelectionPolicy.EXPLICIT,
        selected_candidate_id=None, selection_seed=None, pool_digest="",
        available_information="pinned_h15_training_archive", donor_digest=digests[0],
        donor_path=str(path), donor_horizon=horizon, sealed=True, selection_notes="explicit_h15_donor",
    )


def seal_in_search_donor(prov: DonorProvenance, *, published_digest: str, path: str) -> DonorProvenance:
    if prov.mode != DonorMode.IN_SEARCH:
        raise ValueError("only in-search donors can be sealed via seal_in_search_donor")
    if prov.sealed:
        raise ValueError("donor already sealed")
    if not published_digest or len(published_digest) != 64:
        raise ValueError("published_digest must be sha256 hex")
    return DonorProvenance(
        mode=prov.mode,
        selection_policy=prov.selection_policy,
        selected_candidate_id=prov.selected_candidate_id,
        selection_seed=prov.selection_seed,
        pool_digest=prov.pool_digest,
        available_information=prov.available_information,
        donor_digest=published_digest,
        donor_path=path,
        donor_horizon=prov.donor_horizon,
        sealed=True,
        selection_notes=prov.selection_notes + ";sealed_after_acquisition",
    )


def assert_donor_immutable(prov: DonorProvenance) -> None:
    if not prov.sealed:
        raise PermissionError("donor not sealed")
    if not prov.donor_digest:
        raise PermissionError("sealed donor missing digest")


def donor_inclusive_cost_report(
    *,
    incremental_recipient_train: int,
    incremental_eval: int,
    historical_donor_train: int = H,
    historical_donor_eval: int = 15_883,
    historical_donor_wall_s: float = 5775.746,
    in_search_donor_train: int = 0,
) -> dict:
    return {
        "incremental_execution": {
            "recipient_train": incremental_recipient_train,
            "evaluation_interactions_or_proxy": incremental_eval,
            "in_search_donor_train_charged_now": in_search_donor_train,
        },
        "analytical_donor_inclusive": {
            "historical_donor_train": historical_donor_train,
            "historical_donor_eval": historical_donor_eval,
            "historical_donor_wall_s": historical_donor_wall_s,
            "note": "Historical acquisition is not recharged as new execution; include analytically for end-to-end claims.",
        },
        "claim_status": "DONOR_INCLUSIVE_SAVINGS_NOT_VERIFIED_BY_OFFLINE_IMPL",
    }


def provenance_dict(prov: DonorProvenance) -> dict:
    return asdict(prov)
