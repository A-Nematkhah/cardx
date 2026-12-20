import json
from pathlib import Path
import shutil

import pytest

from cardx.environment_profile import H15, environment_contract
from cardx.files import file_sha256
from scripts import h15_capacity_receipts as receipts


V11 = receipts.EVIDENCE / "RECEIPT_V1_1.json"
BINDING = {"runtime_source_sha256": "555f2b6f87c66184752b174cb827701fb4761b59fdbc686bff33c6c0377b1f45"}


def write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")


def pin(tmp_path, doc, monkeypatch):
    path = tmp_path / "receipt.json"
    write(path, doc)
    monkeypatch.setitem(receipts.TRUSTED, file_sha256(path), doc["source_commit"])
    return path


def test_v11_pinned_receipt_and_original_measurement():
    assert receipts.verify_capacity_receipt(V11, BINDING)["schema_version"] == 2
    assert receipts.verify_capacity_receipt(V11.parent / "MEASUREMENTS.json", BINDING)["pass"] is True


def test_v1_requires_pinned_provenance_and_complete_measured_phases(tmp_path, monkeypatch):
    mem = {"samples": 1, "minimum_available_host_bytes": 4 << 30,
           "minimum_commit_headroom_bytes": 1 << 30, "peak_private_commit_bytes": 3 << 30,
           "peak_sampled_working_set_bytes": 3 << 30}
    measurement = {"scope": "synthetic_production_capacity_no_simulator_no_sac_training",
                   "completed": True, "online_replay_capacity": 1_000_000, "online_replay_bytes": 948_000_000,
                   "synthetic_donor_rows": 300_000, "synthetic_donor_observation_action_bytes": 280_800_000,
                   "phase_memory": dict.fromkeys(receipts.V1_PHASES, mem),
                   "minimum_available_host_bytes": 4 << 30, "peak_working_set_bytes": 3 << 30,
                   "disk_free_bytes_after": 73 << 30}
    raw = tmp_path / "v1.json"
    write(raw, measurement)
    assert not receipts.verify_capacity_receipt(raw, BINDING)["pass"]
    doc = {"schema_version": 1, "scope": "cardx_h15_production_capacity",
           "source_commit": "a" * 40, **BINDING, "environment_contract": environment_contract(H15),
           "online_replay_capacity": 1_000_000, "bank_capacity": 300_000,
           "provenance": {"verified_replay_snapshot": True},
           "artifacts": {"measurements": {"path": "v1.json", "sha256": file_sha256(raw)}}}
    assert receipts.verify_capacity_receipt(pin(tmp_path, doc, monkeypatch), BINDING)["schema_version"] == 1
    measurement["phase_memory"]["allocation"] = {}
    write(raw, measurement)
    doc["artifacts"]["measurements"]["sha256"] = file_sha256(raw)
    assert not receipts.verify_capacity_receipt(pin(tmp_path, doc, monkeypatch), BINDING)["pass"]


@pytest.mark.parametrize(("field", "value", "reason"), [
    ("schema_version", 17, "Unknown"),
    ("schema_version", True, "Unknown"),
    ("environment_contract", "H10", "environment mismatch"),
    ("runtime_source_sha256", "0" * 64, "stale"),
    ("bank_capacity", 300000.0, "dimensions"),
    ("online_replay_capacity", 999999, "dimensions"),
])
def test_bad_version_provenance_or_shapes(tmp_path, monkeypatch, field, value, reason):
    doc = json.loads(V11.read_bytes())
    doc[field] = value
    result = receipts.verify_capacity_receipt(pin(tmp_path, doc, monkeypatch), BINDING)
    assert not result["pass"] and reason in result["reason"]


def test_changed_artifact_with_existing_release_pin(tmp_path):
    copy = tmp_path / "receipt"
    shutil.copytree(V11.parent, copy)
    (copy / "CHECKPOINT.json").write_text("{}", encoding="utf-8")
    result = receipts.verify_capacity_receipt(copy / V11.name, BINDING)
    assert not result["pass"] and "digest mismatch" in result["reason"]


@pytest.mark.parametrize(("artifact", "key", "value"), [
    ("measurements", "preflight_projection_bytes", 0),
    ("measurements", "phase_memory", {}),
    ("measurements", "simulator", 1),
    ("checkpoint", "bank_content_digest", "0" * 64),
])
def test_corrupt_qualification_fields_even_if_hashes_are_reissued(tmp_path, monkeypatch, artifact, key, value):
    copy = tmp_path / "receipt"
    shutil.copytree(V11.parent, copy)
    doc = json.loads(V11.read_bytes())
    record = doc["artifacts"][artifact]
    obj = json.loads((copy / record["path"]).read_bytes())
    obj[key] = value
    write(copy / record["path"], obj)
    record["sha256"] = file_sha256(copy / record["path"])
    assert not receipts.verify_capacity_receipt(pin(copy, doc, monkeypatch), BINDING)["pass"]


def test_untrusted_and_malformed(tmp_path):
    path = tmp_path / "fake.json"
    obj = json.loads(V11.read_bytes())
    obj["source_commit"] = "b" * 40
    write(path, obj)
    assert "not release-pinned" in receipts.verify_capacity_receipt(path, BINDING)["reason"]
    path.write_text('{"schema_version": 1, "schema_version": 2}', encoding="utf-8")
    assert not receipts.verify_capacity_receipt(path, BINDING)["pass"]
