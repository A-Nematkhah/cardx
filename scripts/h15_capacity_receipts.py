"""Verify release-pinned, versioned capacity evidence without opening replay payloads."""
from pathlib import Path

from cardx.environment_profile import H15, environment_contract
from cardx.files import file_sha256
from cardx.integrated.external_llm_interface import load_json_strict
from cardx.scenarios import canonical_digest

GIB = 1 << 30
REPLAY_BYTES = 948_000_000
BANK_ROWS = 300_000
REPLAY_ROWS = 1_000_000
PROJECTION = 2 * REPLAY_BYTES + 280_800_000
EVIDENCE = Path(__file__).resolve().parents[1] / "handover/CARDX_V1_1_STORAGE_AND_PREFLIGHT_HARDENING/capacity_evidence"
# A new capacity qualification must be reviewed and pinned before live use.
TRUSTED = {
    "19911156f483f18ec54f279c9246af697f66577dbc5383355cfa6f1e45992764":
        "cdf547c66376071b6668cfbb0ed504468b5d303f",
}
LEGACY_V11 = {
    "4b5d80eed78f5dcedc09e92613e3ad8269ae21c825886e9ade36f1a243b08af5":
        "RECEIPT_V1_1.json",
}
V1_PHASES = {"allocation", "publication", "restoration"}
V11_PHASES = {
    "admitted", "synthetic_source_archives", "native_bank_load", "dynamic_compile_and_publish",
    "dynamic_bank_load", "shared_replay_allocation", "replay_checkpoint_publication",
    "replay_checkpoint_restoration", "completed",
}


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


def _check(condition, reason):
    if not condition:
        raise ValueError(reason)


def _artifacts(root, sealed, expected):
    _check(set(sealed) == expected, "Unexpected capacity artifact inventory")
    for role, record in sealed.items():
        name = record["path"]
        rel = Path(name)
        _check(rel.name == name and not rel.is_absolute() and rel.drive == "",
               "Capacity artifact path must be a sibling file")
        path = (root / rel).resolve(strict=True)
        _check(path.parent == root and path.is_file(), "Capacity artifact escaped receipt directory")
        _check(file_sha256(path) == record["sha256"], f"Capacity artifact digest mismatch: {role}")
        yield role, load_json_strict(path)


def v1_measurement_shape(receipt):
    """Legacy shape predicate. It does not authenticate a qualification receipt."""
    phases = receipt.get("phase_memory")
    return (receipt.get("scope") == "synthetic_production_capacity_no_simulator_no_sac_training"
            and receipt.get("completed") is True
            and receipt.get("online_replay_capacity") == 1_000_000
            and receipt.get("online_replay_bytes") == 948_000_000
            and receipt.get("synthetic_donor_rows") == 300_000
            and receipt.get("synthetic_donor_observation_action_bytes") == 280_800_000
            and isinstance(phases, dict) and set(phases) == {"allocation", "publication", "restoration"}
            and receipt.get("minimum_available_host_bytes", 0) >= 4 << 30
            and 0 < receipt.get("peak_working_set_bytes", 0) < 8 << 30
            and receipt.get("disk_free_bytes_after", 0) >= 70 << 30)


def _check_v1(measurement):
    _check(v1_measurement_shape(measurement), "V1 capacity shape or resource floor failed")
    phases = measurement["phase_memory"]
    _check(set(phases) == V1_PHASES, "Incomplete V1 capacity phases")
    for row in phases.values():
        _check(_integer(row["samples"], 1)
               and _integer(row["minimum_available_host_bytes"], 4 * GIB)
               and _integer(row["minimum_commit_headroom_bytes"], 1)
               and _integer(row["peak_private_commit_bytes"], 1)
               and _integer(row["peak_sampled_working_set_bytes"], 1)
               and row["peak_sampled_working_set_bytes"] <= measurement["peak_working_set_bytes"],
               "Invalid V1 phase measurements")


def _check_v11(receipt, proof):
    m, bank, archive, checkpoint, base = (
        proof[key] for key in ("measurements", "bank", "bank_archive", "checkpoint", "checkpoint_base")
    )
    _check(m["completed"] is True
           and all(type(m[k]) is int and m[k] == 0 for k in ("simulator", "optimizer_updates", "provider_requests"))
           and m["bank_rows"] == BANK_ROWS and m["online_replay_bytes"] == REPLAY_BYTES
           and m["bank_version"] == 2 and m["shared_ratio"] == .5
           and m["preflight_projection_bytes"] == PROJECTION
           and _integer(m["checkpoint_bytes"], 1) and _integer(m["disk_bytes"], m["checkpoint_bytes"]),
           "V1.1 capacity shape or interaction contract mismatch")
    initial = m["initial_bytes"]
    _check(_integer(initial["host_available"], 4 * GIB + PROJECTION)
           and _integer(initial["host_commit_headroom"], PROJECTION)
           and _integer(initial["working_set"], 1)
           and initial["working_set"] + PROJECTION < 8 * GIB, "V1.1 preflight resource floor failed")
    phases = m["phase_memory"]
    _check(set(phases) == V11_PHASES, "Incomplete V1.1 capacity phases")
    for row in phases.values():
        _check(_integer(row["samples"], 1)
               and _integer(row["peak_working_set_bytes"], 1)
               and row["peak_working_set_bytes"] < 8 * GIB
               and _integer(row["peak_private_commit_bytes"], 1)
               and _integer(row["minimum_available_ram_bytes"], 4 * GIB)
               and _integer(row["minimum_system_commit_headroom_bytes"], 1),
               "Invalid V1.1 phase measurements")
    contract = receipt["environment_contract"]
    digest = m["bank_digest"]
    active = [shard for shard in archive["shards"] if shard["active"] is True]
    _check(bank["contract"] == "DEB_V1" and bank["version"] == m["bank_version"] and bank["capacity"] == BANK_ROWS
           and sum(row["selected"] for row in bank["counts"]) == BANK_ROWS
           and bank["environment_contract"] == archive["identity"]["environment_contract"] == contract
           and digest == bank["bank_version_digest"] == canonical_digest(
               {k: v for k, v in bank.items() if k != "bank_version_digest"})
           and bank["archive_manifest_sha256"] == receipt["artifacts"]["bank_archive"]["sha256"]
           and len(active) == receipt["provenance"]["verified_bank_shards"]
           and sum(shard["last"] - shard["first"] + 1 for shard in active) == BANK_ROWS,
           "V1.1 bank publication or archive identity mismatch")
    _check(receipt["provenance"]["verified_checkpoint_bundle"] is True and checkpoint["version"] == 2
           and checkpoint["bank_content_digest"] == digest and checkpoint["env_contract"] == contract
           and checkpoint["shared_ratio"] == m["shared_ratio"] and base["updates"] == 0
           and base["training_steps"] == REPLAY_ROWS and base["identity"]["scope"] == "NO_MODEL_SYNTHETIC_CAPACITY"
           and checkpoint["files"]["checkpoint.json"] == receipt["artifacts"]["checkpoint_base"]["sha256"]
           and all(checkpoint["files"][name] == base["files"][name] for name in
                   ("replay.pkl.gz", "model.zip", "state.pkl")),
           "V1.1 checkpoint evidence disagrees with the bank or base bundle")


def verify_capacity_receipt(path, binding):
    """Return a structured verdict; unsupported, stale and damaged evidence fails closed."""
    if path is None:
        return {"pass": False, "reason": "No capacity receipt supplied"}
    try:
        path = Path(path).resolve(strict=True)
        supplied_sha = file_sha256(path)
        # Reuse the original raw file only when it matches the previously attested bytes.
        envelope = LEGACY_V11.get(supplied_sha)
        if envelope:
            path = EVIDENCE / envelope
        digest = file_sha256(path)
        receipt = load_json_strict(path)
        schema = receipt.get("schema_version")
        _check(type(schema) is int and schema in (1, 2), "Unknown or unversioned capacity receipt")
        _check(TRUSTED.get(digest) == receipt["source_commit"] and digest in TRUSTED,
               "Capacity receipt is not release-pinned")
        _check(receipt["runtime_source_sha256"] == binding["runtime_source_sha256"],
               "Capacity receipt is stale for this runtime source")
        _check(receipt["environment_contract"] == environment_contract(H15),
               "Capacity receipt environment mismatch")
        _check(receipt["scope"] == "cardx_h15_production_capacity"
               and type(receipt["bank_capacity"]) is int and receipt["bank_capacity"] == BANK_ROWS
               and type(receipt["online_replay_capacity"]) is int and receipt["online_replay_capacity"] == REPLAY_ROWS,
               "Invalid capacity qualification scope or dimensions")
        fields = {"measurements"} if schema == 1 else {
            "measurements", "bank", "bank_archive", "checkpoint", "checkpoint_base",
        }
        proof = dict(_artifacts(path.parent.resolve(), receipt["artifacts"], fields))
        if envelope:
            _check(receipt["artifacts"]["measurements"]["sha256"] == supplied_sha, "Unbound legacy measurement")
        if schema == 1:
            _check(receipt["provenance"]["verified_replay_snapshot"] is True, "Missing V1 snapshot provenance")
            _check_v1(proof["measurements"])
        else:
            _check_v11(receipt, proof)
        return {"pass": True, "schema_version": schema, "receipt_sha256": digest,
                "source_commit": receipt["source_commit"], "historical_measurements": True}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return {"pass": False, "reason": str(exc)}
