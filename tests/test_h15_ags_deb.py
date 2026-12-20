import json

import numpy as np
import pytest

from cardx.auth_seal import seal_authorization
from cardx.environment_profile import H15, environment_contract
from cardx.evolution_v2 import VERSION
from cardx.files import file_sha256
from cardx.h5.contracts import H5Error
from cardx.integrated.adaptive_stopping import StoppingThresholds, decide
from cardx.integrated.campaign_donor import fixture_pin
from cardx.integrated.dynamic_bank import Composition, publish
from cardx.integrated.xai_campaign import run_campaign
from cardx.transitions import SCHEMA, iter_shards, load_manifest, open_recorder, shard_head, write_json
from test_h15_evolution_pipeline import EvidenceBackend, MockTransport
from test_h15_self_contained_donor import fixture_grant


def synthetic_archive(path, count, label, *, contract=environment_contract(H15)):
    identity = {"environment_contract": contract, "fixture_source": label}
    if not (path / "manifest.json").exists():
        with open_recorder(path, identity):
            pass
    manifest, head = load_manifest(path)
    assert manifest["identity"] == identity
    for first in range(head["step"] + 1, count + 1, 10_000):
        stop = min(first + 10_000, count + 1)
        n = stop - first
        data = {key: np.broadcast_to(np.zeros(shape, dtype=dtype), (n, *shape))
                for key, (dtype, shape) in SCHEMA.items()}
        steps = np.arange(first, stop, dtype=np.int64)
        data.update(training_step=steps, episode_step=(steps % 60).astype(np.int32),
                    success=steps % 11 == 0, sim_collision=steps % 7 == 0,
                    terminated=steps % 11 == 0, truncated=steps % 13 == 0,
                    sac_reward=np.full(n, 123, dtype=np.float32))
        filename = f"shard-{len(manifest['shards']) + 1:08d}.npz"
        np.savez_compressed(path / filename, **data)
        shard = {"file": filename, "first": first, "last": stop - 1, "parent": head["head"],
                 "sha256": file_sha256(path / filename), "active": True}
        shard["head"] = shard_head(shard)
        manifest["shards"].append(shard)
        head = {"step": stop - 1, "head": shard["head"]}
    write_json(path / "manifest.json", manifest)
    return identity, head


def native(root):
    pin = fixture_pin(root)
    from pathlib import Path

    path = Path(pin["path"])
    synthetic_archive(path, 120, "native")
    return {**pin, "manifest_sha256": file_sha256(path / "manifest.json")}


def candidate_checkpoint(candidate, rows, label, **kw):
    identity, head = synthetic_archive(candidate / "transitions", rows, label, **kw)
    record = candidate / "checkpoints" / "settled" / "checkpoint.json"
    record.parent.mkdir(parents=True, exist_ok=True)
    write_json(record, {"training_steps": rows, "identity": identity})
    write_json(candidate / "checkpoint_link.json",
               {"version": 1, "path": "checkpoints/settled", "cursor": head,
                "checkpoint_sha256": file_sha256(record)})


def looks(generation, counts=(19, 20), unsafe=0):
    return [{"source_role": "development", "generation": generation, "candidate_id": "candidate",
             "age": age, "episode_count": 20, "clean_success": clean, "unsafe_episodes": unsafe}
            for age, clean in zip((100_000, 300_000), counts)]


@pytest.mark.parametrize("evidence,candidates,resources,expected", [
    (looks(1), ["candidate"], True, "DEVELOPMENT_TARGET_ATTAINED"),
    (looks(1, (20, 15)), ["candidate"], True, "CONTINUE"),
    (looks(1, (19, 19), unsafe=1), ["candidate"], True, "CONTINUE"),
    (looks(1)[1:], ["candidate"], True, "CONTINUE"),
    ([], ["candidate"], True, "MISSING_DEVELOPMENT_EVIDENCE"),
    ([], [], True, "NO_ADMISSIBLE_PROPOSALS"),
    (looks(1, (14, 14)), ["candidate"], False, "RESOURCE_EXHAUSTED"),
])
def test_ags_generation_decision(evidence, candidates, resources, expected):
    decision = decide(1, evidence, candidates, {"can_dispatch": resources}, StoppingThresholds())
    assert decision["reason"] == expected
    assert decision == decide(1, evidence[::-1], candidates, {"can_dispatch": resources}, StoppingThresholds())


def test_independent_look_is_rejected():
    with pytest.raises(H5Error, match="incompatible development"):
        decide(1, [{**looks(1)[0], "source_role": "verification"}], ["candidate"],
               {"can_dispatch": True}, StoppingThresholds())


def test_bank_publication_resume_and_corruption(tmp_path, monkeypatch):
    donor = native(tmp_path)
    rule = Composition()
    initial = publish(tmp_path, 1, donor, rule, campaign_digest="test", fixture=True)
    assert initial["path"] == donor["path"]
    ages = {f"h15-gen1_slot_{i}": 120 for i in range(3)}
    for cid in ages:
        candidate_checkpoint(tmp_path / "g1" / "candidates" / cid, ages[cid], cid)
    second = publish(tmp_path, 2, donor, rule, campaign_digest="test", ages=ages, fixture=True)
    assert initial["expected_digest"] != second["expected_digest"]
    assert second == publish(tmp_path, 2, donor, rule, campaign_digest="test", ages=ages, fixture=True)
    doc = json.loads((tmp_path / "banks/v2/BANK.json").read_text(encoding="utf-8"))
    assert [r["selected"] for r in doc["counts"]] == [60, 20, 20, 20]
    assert all(sum(source["strata"][:3]) > 0 for source in doc["counts"])
    batches = [batch for _, batch in iter_shards(second["path"])]
    assert np.array_equal(np.concatenate([batch["training_step"] for batch in batches]), np.arange(1, 121))
    assert not any(batch["sac_reward"].any() for batch in batches)
    from cardx.h2 import source
    from cardx.h2.live_train import load_h15_campaign_bank
    from cardx.experience.relabel import RelabelCache, h4_modular_reward_spec

    monkeypatch.setattr(source, "H", 120)
    receiving_bank = load_h15_campaign_bank(second)
    assert receiving_bank.identity.content_digest == second["bank_version_digest"]
    reward = h4_modular_reward_spec(json.dumps({
        "schema_version": "h4_modular_v1", "components": [
            {"component": "clearance_normalized@1", "params": {"margin_m": .3}, "weight": .2},
        ],
    }), reward_id="h15_fixture")
    ids = np.arange(len(receiving_bank))
    labels = RelabelCache(reward).label_batch(receiving_bank, ids)
    assert np.isfinite(labels).all() and (labels != receiving_bank.original_sac_reward).any()
    assert receiving_bank.sim_collision.any()
    (tmp_path / "banks/v2/transitions/shard-00000001.npz").write_bytes(b"partial")
    with pytest.raises(ValueError, match="SHA-256"):
        publish(tmp_path, 2, donor, rule, campaign_digest="test", ages=ages, fixture=True)


def test_bank_rejects_non_campaign_or_incompatible_archives(tmp_path):
    donor = native(tmp_path)
    (tmp_path / "banks/v2").mkdir(parents=True)
    with pytest.raises(FileNotFoundError):
        publish(tmp_path, 2, donor, Composition(), campaign_digest="test", fixture=True)
    with pytest.raises(H5Error, match="outside"):
        publish(tmp_path, 2, donor, Composition(), campaign_digest="test",
                ages={"verification": 120}, fixture=True)
    cid = "h15-gen1_slot_0"
    candidate_checkpoint(tmp_path / "g1/candidates" / cid, 120, cid, contract="H10")
    with pytest.raises(H5Error, match="incompatible environment"):
        publish(tmp_path, 2, donor, Composition(), campaign_digest="test", ages={cid: 120}, fixture=True)


class RuntimeBackend(EvidenceBackend):
    def train_until(self, **kw):
        result = super().train_until(**kw)
        if self.dynamic:
            cid = kw["candidate_id"]
            candidate_checkpoint(self.root / "candidates" / cid, kw["target"], cid)
        return result

    def evaluate_development(self, **kw):
        result = super().evaluate_development(**kw)
        if self.generation == self.target and not kw["candidate_id"].endswith("slot_1"):
            for row in result["rows"]:
                row["clean_success"] = True
            result["clean"] = 20
        return result

    def evaluate_verification(self, **kw):
        result = super().evaluate_verification(**kw)
        if self.generation == self.target:
            result["clean"] = 10
        return result


@pytest.mark.parametrize("ags,deb,target,expected", [
    (False, False, None, 3),
    (True, False, 1, 1),
    (False, True, None, 3),
    (True, True, 2, 2),
    (True, False, None, 3),
])
def test_runtime_four_configurations(tmp_path, ags, deb, target, expected):
    root = tmp_path / "campaign"
    config = {**fixture_grant(root), "evolution_contract": VERSION}
    if ags:
        config["adaptive_stopping"] = {"version": "AGS_V1", "parameters": {}}
    if deb:
        config["dynamic_bank"] = {"version": "DEB_V1", "parameters": {}}
    grant = seal_authorization(config)
    provider = MockTransport("default")
    backends, acquired, pins = {}, [], {}

    def acquire(path, _):
        acquired.append(path)
        return native(path) if deb else fixture_pin(path)

    def factory(gen, stage, auth, arms):
        pin = auth["donor"]["expected_digest"]
        assert {a.donor_digest for a in arms} == {pin}
        assert pins.setdefault(gen, pin) == pin
        if gen not in backends:
            backend = backends[gen] = RuntimeBackend(gen, stage, arms)
            backend.target, backend.dynamic = target, deb and gen < expected
        return backends[gen]

    result = run_campaign(root, grant, provider, backend_factory=factory, donor_acquirer=acquire)
    assert len(provider.requests) == expected
    if ags:
        assert result["stop_reason"] == ("DEVELOPMENT_TARGET_ATTAINED" if target else "GENERATION_LIMIT")
        assert "verification" not in (root / f"g{expected}/AGS_DECISION.json").read_text().lower()
        if target:
            assert result["terminal_generation_verification_status"] == "VERIFICATION_FAILED"
    if deb:
        assert result["experience_bank"]["version"] == expected
        assert len(set(pins.values())) == expected
        assert not (root / f"banks/v{expected + 1}").exists()
    assert run_campaign(root, grant, provider, backend_factory=factory, donor_acquirer=acquire, resume=True) == result
    assert len(acquired) == 1 and len(provider.requests) == expected


@pytest.mark.parametrize("path,budget,expected,requests", [
    ("empty", 1_000_000_000, "NO_ADMISSIBLE_PROPOSALS", 2),
    ("default", 200_000_000, "RESOURCE_EXHAUSTED", 1),
])
def test_runtime_ags_no_additional_dispatch(tmp_path, path, budget, expected, requests):
    root = tmp_path / "campaign"
    grant = seal_authorization({**fixture_grant(root), "evolution_contract": VERSION,
                                "adaptive_stopping": {"version": "AGS_V1", "parameters": {}},
                                "cost_ceiling_ticks": budget})
    transport = MockTransport(path)
    backend = lambda generation, stage, auth, arms: EvidenceBackend(generation, stage, arms)
    result = run_campaign(root, grant, transport, backend_factory=backend,
                          donor_acquirer=lambda path, _: fixture_pin(path))
    assert result["stop_reason"] == expected
    assert len(transport.requests) == requests


def test_stagnation_uses_adjacent_safe_full_looks():
    threshold = StoppingThresholds(min_clean_lower=.99)
    evidence = looks(1, (20, 20)) + looks(2, (19, 19))
    result = decide(2, evidence, ["candidate"], {"can_dispatch": True}, threshold)
    assert result["reason"] == "STAGNATION"


def test_failed_atomic_publication_can_be_rebuilt(tmp_path, monkeypatch):
    from pathlib import Path

    donor = native(tmp_path)
    rename = Path.rename
    with monkeypatch.context() as patch:
        def interrupt(path, target):
            assert not target.exists()
            raise OSError("fixture interruption before commit")

        patch.setattr(Path, "rename", interrupt)
        with pytest.raises(OSError, match="fixture interruption"):
            publish(tmp_path, 1, donor, Composition(), campaign_digest="test", fixture=True)
    assert not (tmp_path / "banks/v1").exists()
    assert Path.rename is rename
    assert publish(tmp_path, 1, donor, Composition(), campaign_digest="test", fixture=True)["experience_bank_version"] == 1
