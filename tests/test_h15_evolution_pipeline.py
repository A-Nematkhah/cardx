import json

import pytest

from cardx.auth_seal import seal_authorization
from cardx.evolution_v2 import VERSION
from cardx.integrated.campaign_donor import fixture_pin
from cardx.integrated.xai_campaign import run_campaign
from cardx.integrated.xai_generation import encoded
from scripts.h15_evolution_mock import mock_envelope
from test_h15_self_contained_donor import Backend, RecordedTransport, fixture_grant


class MockTransport(RecordedTransport):
    def __init__(self, path):
        super().__init__()
        self.path = path

    def send(self, body, timeout):
        request = json.loads(body)
        self.requests.append(request)
        content = mock_envelope(request, path=self.path)
        return encoded({"model": "grok-4.3", "created": 1797500000, "id": f"fixture-{len(self.requests)}",
                        "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(content)}}],
                        "usage": {"prompt_tokens": 1040, "completion_tokens": 400, "total_tokens": 1440,
                                  "cost_in_usd_ticks": 22_000_000}}), "local-fixture"


class EvidenceBackend(Backend):
    def evaluate_development(self, **kw):
        result = super().evaluate_development(**kw)
        rows = result["rows"]
        unsafe = kw["candidate_id"].endswith("slot_1")
        for i, row in enumerate(rows):
            row.update(clean_success=i < 14 and not unsafe, unsafe_episode=i < 17 and unsafe,
                       native_collision=i < 17 and unsafe, geometric_unsafe=i < 17 and unsafe,
                       minimum_clearance_m=-0.1 if unsafe else 0.3, steps=14)
        result.update(clean=0 if unsafe else 14, unsafe=17 if unsafe else 0)
        self.receipts[kw["attempt_id"]] = result
        return result


@pytest.mark.parametrize("path", ["default", "invalid", "empty"])
def test_three_generation_fixture_and_fail_closed_paths(tmp_path, path):
    root = tmp_path / "campaign"
    grant = seal_authorization({**fixture_grant(root), "evolution_contract": VERSION})
    provider = MockTransport(path)
    acquired, backends = [], {}

    def acquire(campaign_root, _grant):
        assert not (campaign_root / "donor").exists()
        acquired.append(campaign_root)
        return fixture_pin(campaign_root)

    def factory(generation, stage, auth, arms):
        if generation not in backends:
            backends[generation] = EvidenceBackend(generation, stage, arms)
        return backends[generation]

    outcome = run_campaign(root, grant, provider, backend_factory=factory, donor_acquirer=acquire)
    assert len(acquired) == 1
    expected = 2 if path == "empty" else 3
    assert len(provider.requests) == expected
    if path == "empty":
        assert outcome["status"] == "TERMINAL" and outcome["generations"][-1] == "ABSTAINED_NO_ADMITTED_SLOTS"
    else:
        assert outcome["status"] == "COMPLETE"
        packet = json.loads(provider.requests[2]["messages"][0]["content"].rsplit("\n", 1)[1])
        assert packet["environment"]["profile"] == "H15_RANDOMIZED_V1"
        assert {r["generation"] for r in packet["memory"]["proposals"]} == {1, 2}
        assert "verification" not in json.dumps(packet)
        assert "resource_consumption" not in json.dumps(packet)
        second = json.loads((root / "g2/EVOLUTION_ADMISSION.json").read_text(encoding="utf-8"))
        assert set(second["h4_input"]) == {"slot_0", "slot_1", "slot_2"}
        if path == "invalid":
            third = json.loads((root / "g3/EVOLUTION_ADMISSION.json").read_text(encoding="utf-8"))
            assert third["slots"]["slot_1"]["reason"] == "CLAIMED_EDITS_DISAGREE"
            assert third["slots"]["slot_2"]["reason"] == "HISTORICAL_OR_SIBLING_REPEAT"
    assert run_campaign(root, grant, provider, backend_factory=factory, donor_acquirer=acquire, resume=True) == outcome
    assert len(acquired) == 1 and len(provider.requests) == expected
