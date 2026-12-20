import json
from time import time

import pytest

from cardx.auth_seal import seal_authorization
from cardx.environment_profile import H15, environment_contract
from cardx.experience.bank import BankIngestError, ExperienceBank
from cardx.h2.source import bind_campaign_donor
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_donor import (
    BOOTSTRAP_CAMPAIGN_OWNED, DONOR_SEED, assert_donor_seeds_isolated, fixture_pin,
    pin_completed_donor, resolve_campaign_donor,
)
from cardx.integrated.live_driver import DeterministicTestBackend
from cardx.integrated.xai_campaign import run_campaign, seed_registry
from cardx.integrated.xai_generation import MAX_INPUT, MAX_OUTPUT, SCOPE, encoded, seal_live_grant
from cardx.transitions import write_json


def fixture_grant(root):
    now = int(time())
    return seal_authorization({
        "scope": SCOPE, "researcher_approved": True, "fixture_only": True, "provider": "xai",
        "model": "grok-4.3", "reasoning_effort": "none", "automatic_retries": 0, "generations": 3,
        "max_requests": 3, "max_input_tokens": MAX_INPUT, "max_output_tokens": MAX_OUTPUT,
        "cost_ceiling_ticks": 1_000_000_000, "run_root": str(root.resolve()),
        "issued_epoch_seconds": now - 1, "expires_epoch_seconds": now + 900,
        "seed_registry": seed_registry(H15), "evidence_root": str(root.parent),
        "h5_selective_refinement": False, "vanilla_fallback": False, "held_out_access": False,
        "environment_profile": H15, "donor_bootstrap": BOOTSTRAP_CAMPAIGN_OWNED,
        "new_donor_training": 300_000, "donor_training_ceiling": 300_000,
        "donor_evaluation_ceiling": 0, "donor_reconstruction_ceiling": 1_800,
        "donor_inclusive_committed_training_ceiling": 1_650_000,
        "donor_inclusive_charged_training_ceiling": 1_830_000,
        "donor_inclusive_reconstruction_ceiling": 7_200,
    })


class RecordedTransport:
    def __init__(self):
        self.requests = []

    def input_upper_bound(self, body):
        return 8000

    def send(self, body, timeout):
        request = json.loads(body)
        self.requests.append(request)
        generation = len(self.requests)
        proposals = {f"slot_{i}": {"schema_version": "h4_modular_v1", "components": [
            {"component": "clearance_normalized@1", "params": {"margin_m": 0.3}, "weight": 0.2 + 0.1 * i},
        ]} for i in range(3)}
        return encoded({
            "model": "grok-4.3", "created": 1797500000, "id": f"fixture-{generation}",
            "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(proposals)}}],
            "usage": {"prompt_tokens": 1040, "completion_tokens": 301, "total_tokens": 1341,
                      "cost_in_usd_ticks": 20_525_000},
        }), f"xai-fixture-{generation}"


class Backend(DeterministicTestBackend):
    def __init__(self, generation, root, arms):
        super().__init__()
        self.generation, self.root, self.arms = generation, root, arms
        self.receipts = {}

    def prepare_recovery(self):
        pass

    def recovery_receipt(self, attempt_id, expected):
        return self.receipts.get(attempt_id)

    def train_until(self, **kw):
        assert any(arm.candidate_id == kw["candidate_id"] and arm.shared_ratio == 0.5 for arm in self.arms)
        assert all(not arm.candidate_id.startswith("donor") for arm in self.arms)
        result = super().train_until(**kw)
        if kw["target"] == 300000:
            candidate = self.root / "candidates" / kw["candidate_id"]
            checkpoint = candidate / "checkpoints" / "fixture"
            checkpoint.mkdir(parents=True)
            record = checkpoint / "checkpoint.json"
            write_json(record, {"fixture": True})
            from cardx.files import file_sha256
            write_json(candidate / "checkpoint_link.json", {"cursor": {"step": 300000},
                       "path": "checkpoints/fixture", "checkpoint_sha256": file_sha256(record)})
        self.receipts[kw["attempt_id"]] = result
        return result

    def evaluate_development(self, **kw):
        self.eval_plan[(kw["candidate_id"], kw["train_age"])] = {
            "clean": 14, "unsafe": 0, "settlement_status": "complete",
            "physical_evaluation_steps": 280, "charged_evaluation_interactions": 4000,
            "rows": [{"timeout": False, "discomfort_steps": 1, "normalized_goal_progress": 0.8} for _ in range(20)],
        }
        result = super().evaluate_development(**kw)
        self.receipts[kw["attempt_id"]] = result
        return result

    def evaluate_verification(self, **kw):
        self.verify_plan[kw["candidate_id"]] = {
            "clean": 95, "unsafe": 1, "settlement_status": "complete", "scenario_count": 100,
        }
        result = super().evaluate_verification(**kw)
        self.receipts[kw["attempt_id"]] = result
        return result


def test_fresh_h15_grant_does_not_require_a_preexisting_donor(tmp_path):
    grant = seal_live_grant(
        run_root=tmp_path / "run", evidence_root=tmp_path, runtime_binding={"ok": True},
        seed_registry=seed_registry(H15), issued_epoch_seconds=int(time()) - 1,
        expires_epoch_seconds=int(time()) + 60, environment_profile=H15,
    )
    assert grant["donor_bootstrap"] == BOOTSTRAP_CAMPAIGN_OWNED
    assert grant["new_donor_training"] == 300_000
    assert "h15_donor" not in grant
    assert_donor_seeds_isolated(grant["seed_registry"])
    assert DONOR_SEED not in {row["train_env_seed"] for row in grant["seed_registry"].values()}


def test_external_mode_a_pin_remains_available_for_controlled_comparison(tmp_path):
    pin = {
        "path": str((tmp_path / "external" / "transitions").resolve()),
        "environment_contract": environment_contract(H15),
        "manifest_sha256": "a" * 64,
        "expected_digest": "b" * 64,
    }
    grant = seal_live_grant(
        run_root=tmp_path / "run", evidence_root=tmp_path, runtime_binding={"ok": True},
        seed_registry=seed_registry(H15), issued_epoch_seconds=int(time()) - 1,
        expires_epoch_seconds=int(time()) + 60, environment_profile=H15, h15_donor=pin,
    )
    assert grant["donor_bootstrap"] == "EXTERNAL_FROZEN_MODE_A"
    assert grant["new_donor_training"] == 0
    assert grant["h15_donor"]["expected_digest"] == "b" * 64


def test_incomplete_or_nontraining_archives_are_not_eligible(tmp_path):
    with pytest.raises(H5Error, match="complete native H15"):
        pin_completed_donor(tmp_path / "missing")
    held = tmp_path / "held_out" / "transitions"
    held.mkdir(parents=True)
    with pytest.raises((H5Error, ValueError, BankIngestError)):
        bind_campaign_donor({
            "path": str(held.resolve()), "environment_contract": environment_contract(H15),
            "manifest_sha256": "c" * 64, "expected_digest": "d" * 64, "partition": "training",
        }, verify_filesystem=False)
    with pytest.raises(BankIngestError, match="Evaluation"):
        ExperienceBank.from_transition_archive(
            tmp_path / "unused", bank_id="x", replicate_id="x", capacity=1, partition="development",
        )


def test_fresh_fixture_campaign_acquires_once_then_runs_three_generations(tmp_path):
    root = tmp_path / "campaign"
    grant = fixture_grant(root)
    transport = RecordedTransport()
    acquisitions = []

    def acquire(campaign_root, sealed_grant):
        assert not (campaign_root / "donor" / "H15_DONOR_PIN.json").exists()
        assert sealed_grant["donor_bootstrap"] == BOOTSTRAP_CAMPAIGN_OWNED
        acquisitions.append(campaign_root)
        return fixture_pin(campaign_root)

    backends = {}

    def factory(generation, stage, child, arms):
        pin = json.loads((root / "donor" / "H15_DONOR_PIN.json").read_text(encoding="utf-8"))
        assert child["donor"]["expected_digest"] == pin["expected_digest"]
        assert child["donor"]["shared_ratio"] == 0.5
        assert child["donor"]["environment_contract"] == environment_contract(H15)
        assert len(arms) == 3
        assert all(arm.donor_digest == pin["expected_digest"] and arm.shared_ratio == 0.5 for arm in arms)
        assert all(arm.candidate_id in child["candidate_configs"] for arm in arms)
        assert all(arm.candidate_id.startswith(f"h15-gen{generation}_") for arm in arms)
        assert len({arm.candidate_id for arm in arms}) == 3
        assert child["donor"]["mode"] == "EXISTING_FROZEN"
        assert child["provider_calls"] == 0
        if generation not in backends:
            backends[generation] = Backend(generation, stage, arms)
        return backends[generation]

    assert not (root / "donor").exists()
    outcome = run_campaign(root, grant, transport, backend_factory=factory, donor_acquirer=acquire)
    assert outcome["generations"] == ["VERIFIED", "VERIFIED", "VERIFIED"]
    assert outcome["donor_bootstrap"] == BOOTSTRAP_CAMPAIGN_OWNED
    assert len(acquisitions) == 1 and len(transport.requests) == 3
    first = json.loads(transport.requests[0]["messages"][0]["content"].rsplit("\n", 1)[-1])
    assert first["prior_development_feedback"] is None
    assert first["environment"]["contract"] == environment_contract(H15)
    for generation in (1, 2):
        packet = json.loads((root / f"g{generation}" / "DEVELOPMENT_FEEDBACK.json").read_text(encoding="utf-8"))
        later = json.loads(transport.requests[generation]["messages"][0]["content"].rsplit("\n", 1)[-1])
        assert later["prior_development_feedback"] == packet
        assert packet["held_out_or_verification_excluded"] is True
        assert packet["candidate_slots"][0]["candidate_id"].startswith(f"h15-gen{generation}_")
        assert packet["candidate_slots"][0]["development_looks"]
    resumed = run_campaign(root, grant, transport, backend_factory=factory, donor_acquirer=acquire, resume=True)
    assert resumed == outcome
    assert len(acquisitions) == 1
    assert len(transport.requests) == 3


def test_sealed_donor_is_reused_without_a_second_acquisition(tmp_path):
    root = tmp_path / "campaign"
    root.mkdir()
    grant = fixture_grant(root)
    calls = []

    def acquire(campaign_root, sealed_grant):
        calls.append(1)
        return fixture_pin(campaign_root)

    first = resolve_campaign_donor(root, grant, fixture=True, acquirer=acquire)
    second = resolve_campaign_donor(root, grant, fixture=True, acquirer=acquire)
    assert first == second and calls == [1]
