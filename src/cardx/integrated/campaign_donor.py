"""Campaign-owned H15 donor acquisition for a self-contained shared-replay start."""
from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter, time

from cardx.environment_profile import H15, environment_contract
from cardx.experience.bank import ExperienceBank, _reject_forbidden_path
from cardx.files import file_sha256
from cardx.h2.contracts import H
from cardx.h2.source import bind_campaign_donor
from cardx.h5.contracts import H5Error
from cardx.integrated.xai_generation import immutable_json
from cardx.resources import BudgetJournal
from cardx.scenarios import CASE_SIZES, Reservation, check_isolation
from cardx.transitions import load_manifest, read_json, write_json

BOOTSTRAP_CAMPAIGN_OWNED = "CAMPAIGN_OWNED_NATIVE_V1"
BOOTSTRAP_EXTERNAL_FROZEN = "EXTERNAL_FROZEN_MODE_A"
DONOR_STEPS = H
DONOR_SEED = 1_240_000_001
DONOR_VALIDATION_SEED = 1_241_000_000
DONOR_TRAINING_CEILING = 300_000
DONOR_EVALUATION_CEILING = 0
DONOR_RECONSTRUCTION_CEILING = 1_800
DONOR_LIMITS = {
    "train_probe": DONOR_TRAINING_CEILING,
    "development": DONOR_EVALUATION_CEILING,
    "reconstruction": DONOR_RECONSTRUCTION_CEILING,
}
SHARED_RATIO = 0.5
SMOKE_SCOPE = "H15_SELF_CONTAINED_QUALIFICATION_ONLY"
SMOKE_DONOR_STEPS = 800
SMOKE_DONOR_LIMITS = {"train_probe": SMOKE_DONOR_STEPS, "development": 0, "reconstruction": 200}
_FORBIDDEN_ROLE_MARKERS = (
    "/development/", "\\development\\", "/verification/", "\\verification\\",
    "/validation/", "\\validation\\", "/held_out/", "\\held_out\\",
)


def donor_configuration(*, smoke=False):
    """Native H15 acquisition settings. Validation fields satisfy Config; train() does not evaluate."""
    return {
        "checkpoint_every": 400 if smoke else 50_000,
        "environment_profile": H15,
        "sac_profile": "explicit-sb3-2.9",
        "seed": DONOR_SEED + 3_000_000 if smoke else DONOR_SEED,
        "shard_size": 500,
        "steps": SMOKE_DONOR_STEPS if smoke else DONOR_STEPS,
        "threads": 1,
        "validation_episodes": 20,
        "validation_seed": DONOR_VALIDATION_SEED,
        "validation_start_case": 0,
    }


def assert_donor_seeds_isolated(seed_registry):
    ranges = {
        "train": [Reservation("train", DONOR_SEED, 0, DONOR_STEPS + 1, CASE_SIZES["train"])],
        "development": [],
        "validation": [],
    }
    for row in seed_registry.values():
        ranges["train"].append(Reservation("train", row["train_env_seed"], 0, 300_001, CASE_SIZES["train"]))
        ranges["development"].append(Reservation("val", row["validation_seed"], 0, 20, CASE_SIZES["val"]))
        ranges["validation"].append(Reservation("val", row["verification_seed"], 0, 100, CASE_SIZES["val"]))
    try:
        check_isolation(ranges)
    except Exception as exc:
        raise H5Error("Campaign donor seeds overlap candidate or evaluation reservations") from exc
    donor_span = (DONOR_SEED + 2000, DONOR_SEED + 2000 + DONOR_STEPS)
    for row in seed_registry.values():
        for seed, width in (
            (row["train_env_seed"] + 2000, 300_001),
            (row["validation_seed"], 20),
            (row["verification_seed"], 100),
        ):
            if not (donor_span[1] < seed or seed + width < donor_span[0]):
                raise H5Error("Campaign donor seed reservation overlaps the sealed generation registry")
    if not (DONOR_VALIDATION_SEED + 20 < donor_span[0] or donor_span[1] < DONOR_VALIDATION_SEED):
        raise H5Error("Unused donor validation seed overlaps donor training")


def stage_root(campaign_root):
    return Path(campaign_root) / "donor"


def pin_path(campaign_root):
    return stage_root(campaign_root) / "H15_DONOR_PIN.json"


def training_archive(campaign_root):
    return stage_root(campaign_root) / "run" / "transitions"


def _reject_non_training_archive(path):
    path = Path(path)
    _reject_forbidden_path(path)
    text = path.resolve().as_posix().lower()
    for marker in _FORBIDDEN_ROLE_MARKERS:
        if marker.lower() in text:
            raise H5Error("Development, verification, or held-out transitions cannot enter the donor bank")


def pin_completed_donor(run_root, *, expected_archive=None, smoke_digest=None):
    """Seal a finished 300k H15 native training archive. Does not train or evaluate."""
    run_root = Path(run_root).resolve()
    archive = (run_root / "transitions").resolve()
    if expected_archive is not None and archive != Path(expected_archive).resolve():
        raise H5Error("Donor pin may seal only the campaign training archive")
    _reject_non_training_archive(archive)
    if not (run_root / "run.json").is_file():
        raise H5Error("Donor bank is eligible only after a complete native H15 training archive is sealed")
    run = read_json(run_root / "run.json")
    if smoke_digest is None and (run_root.parent / "SMOKE_NAMESPACE.json").exists():
        raise H5Error("Smoke acquisition cannot be pinned for production")
    steps = SMOKE_DONOR_STEPS if smoke_digest else H
    manifest, head = load_manifest(archive)
    contract = environment_contract(H15)
    if (run["identity"] != manifest["identity"] or run["identity"].get("environment_contract") != contract
            or run["configuration"].get("environment_profile") != H15
            or run["configuration"].get("steps") != steps or head["step"] != steps
            or run.get("reward") != "native"):
        raise H5Error("Donor bank is eligible only after a complete native H15 training archive is sealed")
    bank = materialize_bank(archive, steps, contract, run["identity"], smoke=bool(smoke_digest))
    pin = {
        "path": str(archive),
        "environment_contract": contract,
        "manifest_sha256": file_sha256(archive / "manifest.json"),
        "expected_digest": bank.identity.content_digest,
        "partition": "training",
        "bootstrap": BOOTSTRAP_CAMPAIGN_OWNED,
        "shared_ratio": SHARED_RATIO,
        "reward_mode": "native",
        "donor_seed": run["configuration"]["seed"],
        "eligible_for_reuse": smoke_digest is None,
        "fourth_reward_candidate": False,
    }
    if smoke_digest:
        pin.update(smoke_only=True, smoke_authorization_sha256=smoke_digest)
    bind_campaign_donor(pin, verify_filesystem=True, smoke_digest=smoke_digest)
    return pin


def materialize_bank(archive, steps, contract, identity, *, smoke=False):
    suffix = "-qualification-only" if smoke else ""
    return ExperienceBank.from_transition_archive(
        archive, bank_id="h15-randomized-v1-frozen-donor" + suffix, replicate_id="h15-donor" + suffix,
        capacity=steps, env_contract=contract, experiment_id="h15-randomized-v1-donor" + suffix,
        partition="training", ingestion_policy="complete", expected_source_identity=identity,
    )


def donor_resource_summary(campaign_root, *, smoke=False):
    journal_path = stage_root(campaign_root) / "budget" / "attempts.jsonl"
    if not journal_path.is_file():
        return {"charged_training": 0, "charged_evaluation": 0, "reconstruction": 0, "committed_training": 0}
    limits = SMOKE_DONOR_LIMITS if smoke else DONOR_LIMITS
    snapshot = BudgetJournal(stage_root(campaign_root) / "budget", limits, create=False).snapshot()
    charged = snapshot.get("attempted") or {}
    committed = snapshot.get("committed") or {}
    return {
        "charged_training": int(charged.get("train_probe") or 0),
        "charged_evaluation": int(charged.get("development") or 0),
        "reconstruction": int(charged.get("reconstruction") or 0),
        "committed_training": int(committed.get("train_probe") or 0),
        "wall_seconds": snapshot.get("wall_seconds"),
        "checkpoint_seconds": sum(row["checkpoint_seconds"] for row in snapshot["settlements"].values()),
        "updates_completed": sum(row.get("updates_completed", 0) for row in snapshot["settlements"].values()),
    }


def _next_attempt_id(journal):
    snapshot = journal.snapshot()
    if snapshot.get("unknown_reserved"):
        raise H5Error("Donor acquisition has an unresolved reservation; automatic retry is refused")
    settled = snapshot.get("settlements") or {}
    return f"h15-donor-acquire-{len(settled) + 1}"


def acquire_live_donor(campaign_root, grant, *, stop_at=None):
    """Train or resume the campaign donor, then seal it. Completed seals are not retrained."""
    from cardx.run import train
    from cardx.auth_seal import seal_authorization, verify_authorization_digest
    from cardx.recording import checkpoint_link
    from scripts._integrated_live_segment_worker import WallGuard

    campaign_root = Path(campaign_root).resolve()
    smoke = grant.get("scope") == SMOKE_SCOPE
    digest = verify_authorization_digest(grant)
    if (grant.get("environment_profile") != H15 or grant.get("donor_bootstrap") != BOOTSTRAP_CAMPAIGN_OWNED
            or grant.get("run_root") != str(campaign_root) or grant.get("researcher_approved") is not True
            or not grant["issued_epoch_seconds"] <= time() < grant["expires_epoch_seconds"]):
        raise H5Error("Donor acquisition is outside its sealed campaign scope")
    if smoke:
        from cardx.integrated.h15_qualification_contract import verify_smoke_authorization
        verify_smoke_authorization(grant, campaign_root)
    assert_donor_seeds_isolated(grant["seed_registry"])
    limits = SMOKE_DONOR_LIMITS if smoke else DONOR_LIMITS
    config = donor_configuration(smoke=smoke)
    if stop_at is not None and (not smoke or stop_at != config["checkpoint_every"]):
        raise H5Error("A planned acquisition interruption requires the smoke checkpoint")
    sealed = pin_path(campaign_root)
    if sealed.is_file():
        pin = json.loads(sealed.read_text(encoding="utf-8"))
        bind_campaign_donor(pin, verify_filesystem=True, smoke_digest=digest if smoke else None)
        if pin.get("environment_contract") != environment_contract(H15):
            raise H5Error("Sealed campaign donor does not match the H15 environment fingerprint")
        return pin, True
    stage = stage_root(campaign_root)
    stage.mkdir(parents=True, exist_ok=True)
    if smoke:
        immutable_json(stage / "SMOKE_NAMESPACE.json", {"grant_sha256": digest, "production_eligible": False})
    config_path = stage / "DONOR_CONFIG.json"
    if not config_path.exists():
        write_json(config_path, config)
    elif json.loads(config_path.read_text(encoding="utf-8")) != config:
        raise H5Error("Existing donor configuration differs from the sealed acquisition contract")
    run_root = stage / "run"
    duration = grant["expires_epoch_seconds"] - grant["issued_epoch_seconds"]
    worker_auth = seal_authorization({
        **grant, "interaction_limits": limits, "wall_ceiling_seconds": duration, "cpu_ceiling_seconds": duration,
        "min_available_ram_bytes": 4 << 30, "peak_process_tree_ram_bytes": 8 << 30,
        "min_free_disk_bytes": 70 << 30, "max_additional_disk_bytes": (5 if smoke else 20) << 30,
    })
    journal = BudgetJournal(stage / "budget", limits, create=True, sealed_authorization=worker_auth)
    attempt_id = _next_attempt_id(journal)
    resume = (run_root / "run.json").is_file()
    start = int(checkpoint_link(run_root)[1]["step"]) if (run_root / "checkpoint_link.json").is_file() else 0
    snapshot = journal.snapshot()
    if start != snapshot["committed"]["train_probe"]:
        raise H5Error("Durable donor checkpoint and committed resource accounting disagree")
    target = stop_at if stop_at is not None else config["steps"]
    guard = WallGuard(perf_counter(), worker_auth, stage)
    if start < target:
        with journal.reserve(
            attempt_id, maxima={"train_probe": target - start, "development": 0,
                               "reconstruction": min(200, snapshot["remaining"]["reconstruction"]) if start else 0},
            metadata={"purpose": "h15_campaign_donor_acquisition", "resume": resume, "target": target},
            scratch=stage, durable_progress=True, runtime_guard=guard,
        ) as attempt:
            if resume:
                train(run_root, resume=True, until=target)
            else:
                train(run_root, config_file=config_path, reward_mode="native", until=target)
            attempt.mark_committed(reconstruction=attempt.used["reconstruction"])
    if stop_at is not None:
        return None, False
    guard()
    pin = pin_completed_donor(run_root, expected_archive=training_archive(campaign_root),
                              smoke_digest=digest if smoke else None)
    immutable_json(sealed, pin)
    summary = donor_resource_summary(campaign_root, smoke=smoke)
    if (summary["committed_training"] > limits["train_probe"]
            or summary["charged_evaluation"] > limits["development"]
            or summary["reconstruction"] > limits["reconstruction"]):
        raise H5Error("Campaign donor acquisition exceeded its sealed resource ceiling")
    write_json(stage / "DONOR_RESOURCES.json", summary)
    return pin, False


def resolve_campaign_donor(campaign_root, grant, *, fixture, acquirer=None):
    """Return the donor pin consumed by H1. Acquisition happens once, before candidate training."""
    profile = grant.get("environment_profile", "H10")
    if profile == "H10":
        if grant.get("donor_bootstrap") or grant.get("h15_donor"):
            raise H5Error("H10 campaigns keep the historical frozen donor and do not acquire an H15 bank")
        return None
    if profile != H15:
        raise H5Error("Unknown campaign environment")
    assert_donor_seeds_isolated(grant["seed_registry"])
    bootstrap = grant.get("donor_bootstrap")
    if bootstrap == BOOTSTRAP_EXTERNAL_FROZEN:
        pin = grant.get("h15_donor") or {}
        if fixture:
            return pin
        bind_campaign_donor(pin, verify_filesystem=True)
        return pin
    if bootstrap != BOOTSTRAP_CAMPAIGN_OWNED or grant.get("h15_donor"):
        raise H5Error("H15 campaign must use either a sealed external donor or campaign-owned acquisition")
    sealed = pin_path(campaign_root)
    if sealed.is_file():
        pin = json.loads(sealed.read_text(encoding="utf-8"))
        if fixture:
            if pin.get("fixture_only") is not True or pin.get("environment_contract") != environment_contract(H15):
                raise H5Error("Fixture donor pin is not a sealed H15 campaign bank")
            return pin
        bind_campaign_donor(pin, verify_filesystem=True)
        return pin
    if fixture:
        if acquirer is None:
            raise H5Error("A fresh fixture campaign requires an offline donor acquirer")
        pin = acquirer(Path(campaign_root), grant)
        if (pin.get("fixture_only") is not True or pin.get("environment_contract") != environment_contract(H15)
                or pin.get("eligible_for_reuse") is not True or pin.get("fourth_reward_candidate") is not False):
            raise H5Error("Offline donor acquirer did not publish an eligible fixture bank")
        stage_root(campaign_root).mkdir(parents=True, exist_ok=True)
        immutable_json(sealed, pin)
        return pin
    pin, _reused = acquire_live_donor(campaign_root, grant)
    return pin


def fixture_pin(campaign_root):
    """Offline stand-in used only by fixture campaigns. It performs no simulator work."""
    contract = environment_contract(H15)
    archive = training_archive(campaign_root)
    return {
        "path": str(archive.resolve()),
        "environment_contract": contract,
        "manifest_sha256": "0" * 64,
        "expected_digest": "1" * 64,
        "partition": "training",
        "bootstrap": BOOTSTRAP_CAMPAIGN_OWNED,
        "shared_ratio": SHARED_RATIO,
        "reward_mode": "native",
        "donor_seed": DONOR_SEED,
        "eligible_for_reuse": True,
        "fourth_reward_candidate": False,
        "fixture_only": True,
    }
