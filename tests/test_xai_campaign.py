import json
from time import time

import pytest

from cardx.auth_seal import seal_authorization
from cardx.files import file_sha256
from cardx.h5.contracts import H5Error
from cardx.integrated.live_driver import DeterministicTestBackend, verify_campaign_grant
from cardx.integrated.xai_campaign import run_campaign, seed_registry
from cardx.integrated.xai_generation import (
    GenerationProvider, MAX_INPUT, MAX_OUTPUT, RESERVE_TICKS, SCOPE, XaiTransport, encoded,
)
from cardx.transitions import write_json


def authorization(root, **changes):
    now = int(time())
    return seal_authorization({
        "scope": SCOPE, "researcher_approved": True, "fixture_only": True, "provider": "xai",
        "model": "grok-4.3", "reasoning_effort": "none", "automatic_retries": 0, "generations": 3,
        "max_requests": 3, "max_input_tokens": MAX_INPUT, "max_output_tokens": MAX_OUTPUT,
        "cost_ceiling_ticks": 1_000_000_000, "run_root": str(root.resolve()),
        "issued_epoch_seconds": now - 1, "expires_epoch_seconds": now + 900,
        "seed_registry": seed_registry(), "evidence_root": str(root.parent), **changes,
    })


def envelope(generation):
    return {f"slot_{i}": {"schema_version": "h4_modular_v1", "components": [
        {"component": "clearance_normalized@1", "params": {"margin_m": 0.3}, "weight": 0.2 * generation + 0.1 * i},
    ]} for i in range(3)}


class RecordedTransport:
    def __init__(self, *, failure=None, malformed=False, partial=False, bound=6000):
        self.failure = failure
        self.malformed = malformed
        self.partial = partial
        self.bound = bound
        self.requests = []

    def input_upper_bound(self, body):
        return self.bound

    def send(self, body, timeout):
        request = json.loads(body)
        self.requests.append(request)
        if self.failure:
            raise self.failure
        g = len(self.requests)
        proposals = envelope(g)
        if self.partial and g == 2:
            proposals["slot_2"] = {"not": "an admitted RewardSpec"}
        if self.malformed:
            proposals["unexpected_fourth_slot"] = {}
        return encoded({
            "model": "grok-4.3", "created": 1797500000, "id": f"fixture-{g}",
            "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(proposals)}}],
            "usage": {"prompt_tokens": 1040, "completion_tokens": 301, "total_tokens": 1341,
                      "cost_in_usd_ticks": 20_525_000},
        }), f"xai-fixture-{g}"


class ReplayableBackend(DeterministicTestBackend):
    def __init__(self, generation, root, arms):
        super().__init__()
        self.generation, self.root, self.arms = generation, root, arms
        self.receipts = {}

    def prepare_recovery(self):
        pass

    def recovery_receipt(self, attempt_id, expected):
        return self.receipts.get(attempt_id)

    def train_until(self, **kw):
        result = super().train_until(**kw)
        assert any(a.candidate_id == kw["candidate_id"] and a.shared_ratio == 0.5 for a in self.arms)
        if kw["target"] == 300000:
            candidate = self.root / "candidates" / kw["candidate_id"]
            checkpoint = candidate / "checkpoints" / "fixture"
            checkpoint.mkdir(parents=True)
            record = checkpoint / "checkpoint.json"
            write_json(record, {"fixture": True})
            write_json(candidate / "checkpoint_link.json", {"cursor": {"step": 300000},
                       "path": "checkpoints/fixture", "checkpoint_sha256": file_sha256(record)})
        self.receipts[kw["attempt_id"]] = result
        return result

    def evaluate_development(self, **kw):
        candidate = kw["candidate_id"]
        clean = (14 - int(candidate[-1])) if self.generation != 2 else 1
        self.eval_plan[(candidate, kw["train_age"])] = {
            "clean": clean, "unsafe": 0, "settlement_status": "complete",
            "physical_evaluation_steps": 280, "charged_evaluation_interactions": 4000,
            "rows": [{"timeout": j >= clean, "discomfort_steps": 2, "normalized_goal_progress": 0.75}
                     for j in range(20)],
        }
        result = super().evaluate_development(**kw)
        self.receipts[kw["attempt_id"]] = result
        return result

    def evaluate_verification(self, **kw):
        self.verify_plan[kw["candidate_id"]] = {
            "clean": 95, "unsafe": 1, "settlement_status": "complete", "scenario_count": 100,
            "verification_only_marker": "PRIVATE_PANEL_SENTINEL",
        }
        result = super().evaluate_verification(**kw)
        self.receipts[kw["attempt_id"]] = result
        return result


def test_three_generations_route_canonical_h4_h1_h2_and_recover(tmp_path):
    root = tmp_path / "campaign"
    grant = authorization(root)
    transport = RecordedTransport(partial=True)
    backends = {}

    def factory(g, stage, child, arms):
        assert child["provider_calls"] == 0 and not child["h5_ingest_development"]
        with pytest.raises(H5Error, match="fixture"):
            verify_campaign_grant(json.loads((stage / "LEARNER_AUTH.json").read_text()), stage)
        if g not in backends:
            backends[g] = ReplayableBackend(g, stage, arms)
        return backends[g]

    outcome = run_campaign(root, grant, transport, backend_factory=factory)
    assert outcome["generations"] == ["VERIFIED", "ABSTAINED", "VERIFIED"]
    assert outcome["provider_request_reservations"] == 3
    assert len(transport.requests) == 3
    assert all(r["reasoning_effort"] == "none" and "tools" not in r for r in transport.requests)
    assert len(backends[1].arms) == len(backends[3].arms) == 3
    assert len(backends[2].arms) == 2
    for generation in (1, 2):
        packet = json.loads((root / f"g{generation}" / "DEVELOPMENT_FEEDBACK.json").read_text())
        prompt = transport.requests[generation]["messages"][0]["content"]
        assert json.loads(prompt.rsplit("\n", 1)[-1])["prior_development_feedback"] == packet
        assert "PRIVATE_PANEL_SENTINEL" not in prompt and '"clean":95' not in prompt
    first = json.loads((root / "g1" / "provider_receipt.json").read_text())
    assert first["fixture_only"] and not first["authenticated_transport"]
    counts = [len(b.calls) for b in backends.values()]
    assert run_campaign(root, grant, transport, backend_factory=factory, resume=True) == outcome
    assert [len(b.calls) for b in backends.values()] == counts
    assert len(transport.requests) == 3
    with pytest.raises(H5Error, match="already sealed"):
        run_campaign(root, grant, transport, backend_factory=factory)


@pytest.mark.parametrize(("transport", "changes", "message", "sent"), [
    (RecordedTransport(failure=TimeoutError()), {}, "unresolved", 1),
    (RecordedTransport(malformed=True), {}, "violates", 1),
    (RecordedTransport(bound=MAX_INPUT + 1), {}, "token limit", 0),
    (RecordedTransport(), {"cost_ceiling_ticks": RESERVE_TICKS - 1}, "remaining authorization", 0),
])
def test_fail_closed_before_learning_and_no_paid_retry(tmp_path, transport, changes, message, sent):
    root = tmp_path / "campaign"
    stage = root / "g1"
    stage.mkdir(parents=True)
    provider = GenerationProvider(root, authorization(root, **changes), transport)
    if isinstance(transport.failure, TimeoutError):
        with pytest.raises(TimeoutError):
            provider.get(stage, 1, None)
    with pytest.raises(H5Error, match=message):
        provider.get(stage, 1, None)
    if transport.malformed:
        with pytest.raises(H5Error, match=message):
            provider.get(stage, 1, None)
    assert len(transport.requests) == sent


def test_real_transport_cannot_reserve_without_full_input_bound(tmp_path):
    root = tmp_path / "campaign"
    stage = root / "g1"
    stage.mkdir(parents=True)
    grant = authorization(root, fixture_only=False)
    provider = GenerationProvider(root, grant, XaiTransport(tmp_path))
    with pytest.raises(H5Error, match="full billed chat input"):
        provider.get(stage, 1, None)
    assert not provider.reservations()


def test_request_count_exhaustion_and_no_fourth(tmp_path):
    root = tmp_path / "campaign"
    stage = root / "g1"
    stage.mkdir(parents=True)
    transport = RecordedTransport()
    provider = GenerationProvider(root, authorization(root, max_requests=1), transport)
    provider.get(stage, 1, None)
    with pytest.raises(H5Error, match="count exhausted"):
        provider.get(root / "g2", 2, {"generation": 1})
    with pytest.raises(H5Error, match="fixed generation schedule"):
        provider.get(root / "g4", 4, {"generation": 3})
    assert len(transport.requests) == 1
