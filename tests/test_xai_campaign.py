import json
from time import time

import pytest

from cardx.auth_seal import seal_authorization
from cardx.files import file_sha256
from cardx.h2.contracts import ArmSpec, ReplayRegime, TaskMode
from cardx.h2.policy import OfflineScheduler
from cardx.h2.registry import admit_search
from cardx.h2.source import bind_existing_frozen_donor
from cardx.h5.contracts import H5Error
from cardx.integrated.live_driver import DeterministicTestBackend, verify_campaign_grant
from cardx.integrated.xai_campaign import development_feedback, run_campaign, seed_registry
from cardx.integrated.xai_generation import (
    CHAT_FRAMING_TOKENS, GenerationProvider, MAX_INPUT, MAX_OUTPUT, RESERVE_TICKS, SCOPE,
    XaiTransport, byte_token_upper_bound, encoded, request_body, seal_live_grant,
)
from cardx.transitions import write_json


def authorization(root, **changes):
    now = int(time())
    body = {
        "scope": SCOPE, "researcher_approved": True, "fixture_only": True, "provider": "xai",
        "model": "grok-4.3", "reasoning_effort": "none", "automatic_retries": 0, "generations": 3,
        "max_requests": 3, "max_input_tokens": MAX_INPUT, "max_output_tokens": MAX_OUTPUT,
        "cost_ceiling_ticks": 1_000_000_000, "run_root": str(root.resolve()),
        "issued_epoch_seconds": now - 1, "expires_epoch_seconds": now + 900,
        "seed_registry": seed_registry(), "evidence_root": str(root.parent),
        "h5_selective_refinement": False, "vanilla_fallback": False, "held_out_access": False,
    }
    body.update(changes)
    return seal_authorization(body)


def envelope(generation):
    return {f"slot_{i}": {"schema_version": "h4_modular_v1", "components": [
        {"component": "clearance_normalized@1", "params": {"margin_m": 0.3}, "weight": 0.2 * generation + 0.1 * i},
    ]} for i in range(3)}


class RecordedTransport:
    def __init__(self, *, failure=None, malformed=False, partial=False, vanilla=False, bound=6000):
        self.failure = failure
        self.malformed = malformed
        self.partial = partial
        self.vanilla = vanilla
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
        content = json.dumps(proposals)
        if self.malformed:
            proposals["unexpected_fourth_slot"] = {}
            content = json.dumps(proposals)
        if self.vanilla:
            content = "def compute_dense_reward(self, action, obs):\n    return 0.0\n"
        return encoded({
            "model": "grok-4.3", "created": 1797500000, "id": f"fixture-{g}",
            "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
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
        assert child["h5_child_generation"] is False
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
    assert [r["model"] for r in transport.requests] == ["grok-4.3"] * 3
    assert len(backends[1].arms) == len(backends[3].arms) == 3
    assert len(backends[2].arms) == 2
    identities = [json.loads((root / f"g{g}" / "LEARNER_AUTH.json").read_text())["authorization_id"]
                  for g in (1, 2, 3)]
    assert len(set(identities)) == 3
    first_prompt = transport.requests[0]["messages"][0]["content"]
    assert "h4_modular_v1" in first_prompt and "prior_development_feedback" in first_prompt
    assert json.loads(first_prompt.rsplit("\n", 1)[-1])["prior_development_feedback"] is None
    for generation in (1, 2):
        packet = json.loads((root / f"g{generation}" / "DEVELOPMENT_FEEDBACK.json").read_text())
        prompt = transport.requests[generation]["messages"][0]["content"]
        decoded = json.loads(prompt.rsplit("\n", 1)[-1])
        assert decoded["prior_development_feedback"] == packet
        assert decoded["generation"] == generation + 1
        assert "PRIVATE_PANEL_SENTINEL" not in prompt and '"clean":95' not in prompt
        assert packet["held_out_or_verification_excluded"] is True
        assert packet["candidate_slots"][0]["development_looks"]
        look = packet["candidate_slots"][0]["development_looks"][0]
        for key in ("clean_success", "unsafe_episodes", "timeout_episodes", "discomfort_steps",
                    "median_normalized_progress", "reward_component_diagnostics", "training_charged"):
            assert key in look
        assert "reward_spec" in packet["candidate_slots"][0]
        assert packet["h2_decision"]["action"] in ("LOCK", "ABSTAIN")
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
    (RecordedTransport(vanilla=True), {}, "violates", 1),
    (RecordedTransport(bound=MAX_INPUT + 1), {}, "token limit", 0),
    (RecordedTransport(), {"cost_ceiling_ticks": RESERVE_TICKS - 1}, "remaining", 0),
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
    if transport.malformed or transport.vanilla:
        with pytest.raises(H5Error, match=message):
            provider.get(stage, 1, None)
    assert len(transport.requests) == sent


def test_real_transport_bounds_generation_one_without_tokenize(tmp_path):
    body = request_body(1, None)
    prompt = body["messages"][0]["content"]
    bound = XaiTransport(tmp_path).input_upper_bound(body)
    assert bound == byte_token_upper_bound(prompt)
    assert 1 <= bound <= MAX_INPUT
    assert bound == len(prompt.encode("utf-8")) + CHAT_FRAMING_TOKENS


def test_real_transport_refuses_oversize_input_when_tokenize_unavailable(tmp_path):
    body = {"messages": [{"role": "user", "content": "x" * MAX_INPUT}]}
    assert byte_token_upper_bound(body["messages"][0]["content"]) > MAX_INPUT
    with pytest.raises(H5Error, match="credential unavailable"):
        XaiTransport(tmp_path).input_upper_bound(body)


def test_tokenize_bound_is_used_only_when_bytes_exceed_cap(monkeypatch, tmp_path):
    transport = XaiTransport(tmp_path)
    monkeypatch.setattr(XaiTransport, "tokenize_count", lambda self, prompt: 1200)
    prompt = "n" * (MAX_INPUT)
    body = {"messages": [{"role": "user", "content": prompt}]}
    assert byte_token_upper_bound(prompt) > MAX_INPUT
    assert transport.input_upper_bound(body) == 1200 + CHAT_FRAMING_TOKENS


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


def test_default_thin3_still_requires_exactly_three_candidates():
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    arms = [
        ArmSpec(candidate_id=f"c{i}", reward_id=f"r{i}", reward_sha256=f"{i}" * 8, lineage=f"L{i}",
                ordinal=i, network_seed=10 + i, learner_seed=20 + i, train_env_seed=30 + i,
                regime=ReplayRegime.FROZEN_SHARED_REPLAY, shared_ratio=0.5, donor_digest=donor.donor_digest)
        for i in range(2)
    ]
    state = admit_search(search_id="partial", task=TaskMode.A_BEST_FEASIBLE_AT_H,
                         policy="SHARED_THIN_3_V1", arms=arms, donor=donor)
    with pytest.raises(ValueError, match="exactly 3"):
        OfflineScheduler("SHARED_THIN_3_V1").next_intent(state, lambda *_: None)
    OfflineScheduler("SHARED_THIN_3_V1", allow_partial_thin=True).next_intent(state, lambda *_: None)


def test_live_grant_cannot_enable_h5_or_vanilla(tmp_path):
    grant = seal_live_grant(
        run_root=tmp_path / "run", evidence_root=tmp_path, runtime_binding={"ok": True},
        seed_registry=seed_registry(), issued_epoch_seconds=int(time()) - 1,
        expires_epoch_seconds=int(time()) + 60,
    )
    assert grant["generations"] == 3 and grant["max_requests"] == 3
    assert grant["h5_selective_refinement"] is False and grant["vanilla_fallback"] is False
    assert grant["held_out_access"] is False and grant["cost_ceiling_ticks"] == 1_000_000_000
    with pytest.raises(H5Error, match="Invalid xAI campaign grant"):
        from cardx.integrated.xai_generation import verify_grant
        verify_grant(authorization(tmp_path / "run", vanilla_fallback=True), tmp_path / "run")


def test_worker_guard_ignores_windows_venv_launcher_pair():
    from cardx.integrated.xai_campaign import active_foreign_workers
    found = active_foreign_workers()
    assert all("xai_campaign" not in (row.get("command") or "") or row["pid"] not in
               {__import__("os").getpid(), __import__("os").getppid()} for row in found)


def test_feedback_builder_omits_verification_and_requires_development_rows():
    admission = {"admission": {"slots": [
        {"slot": "slot_0", "status": "admitted", "reason": "ok"},
        {"slot": "slot_1", "status": "rejected", "reason": "invalid"},
        {"slot": "slot_2", "status": "admitted", "reason": "ok"},
    ]}, "sealed": {"slot_0": {"spec_digest": "a" * 64}, "slot_2": {"spec_digest": "b" * 64}}}
    traces = [{
        "event": "train_eval", "candidate_id": "gen1_slot_0", "target": 50000, "clean": 10, "unsafe": 1,
        "development_rows": [{"timeout": False, "discomfort_steps": 1, "normalized_goal_progress": 0.9}] * 20,
        "training_charged": 50000, "training_committed": 50000, "training_wall_seconds": 1.0,
        "physical_evaluation_steps": 200, "charged_evaluation_interactions": 4000,
        "reconstruction_charged": 0, "reward_component_diagnostics": None,
    }]
    packet = development_feedback(
        1, admission, {"slot_0": {"schema_version": "h4_modular_v1"}, "slot_2": {"schema_version": "h4_modular_v1"}},
        {"decisions": [{"action": "ABSTAIN", "candidate_id": None, "reason": "THIN3_NO_ELIGIBLE_FINALIST"}]},
        traces, {"input_tokens": 10, "output_tokens": 4, "cost_in_usd_ticks": 1},
    )
    encoded_packet = json.dumps(packet)
    assert "PRIVATE_PANEL" not in encoded_packet and packet["h2_decision"]["action"] == "ABSTAIN"
    assert packet["held_out_or_verification_excluded"] is True
    assert packet["candidate_slots"][1]["admission"] == "rejected"
