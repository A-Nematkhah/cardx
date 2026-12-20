import json
from hashlib import sha256

import pytest

from cardx.environment_profile import H15
from cardx.evolution_memory import COMPACT_CONTRACT, build_memory, request_body as frozen_evolution_request
from cardx.evolution_v2 import COMPONENTS, schema_contract, validate
from cardx.h4.contracts import MAX_COMPONENTS, PARAM_BOUNDS, WEIGHT_MAX, parse_modular_spec
from cardx.h4.generation import admit_three_slot_generation
from cardx.integrated.evolution_campaign import evolutionary_request, provider_cleared
from cardx.integrated.xai_generation import MAX_INPUT, byte_token_upper_bound, encoded, prompt_text, request_body


def reward(index):
    names = sorted(COMPONENTS)
    names.pop(index % len(names))
    assert len(names) == MAX_COMPONENTS
    terms = [{"component": name,
              "weight": WEIGHT_MAX[name] * (0.7783223902371231 + index / 97),
              "params": {key: start + (end - start) * 0.8367992904390473
                         for key, (start, end) in PARAM_BOUNDS.get(name, {}).items()}}
             for name in names]
    return parse_modular_spec({"schema_version": "h4_modular_v1", "components": terms})


def production_records(through, mixed):
    proposals, looks = [], []
    for generation in range(1, through + 1):
        for slot, ages in enumerate(((50_000, 100_000, 300_000), (50_000, 100_000), (50_000,))):
            candidate = f"h15-gen{generation}_slot_{slot}"
            spec = reward((generation - 1) * 3 + slot)
            row = {"source_role": "development", "generation": generation, "candidate_id": candidate,
                   "lineage": "L_" + candidate, "status": "admitted", "reward_spec": spec.to_dict(),
                   "spec_digest": spec.content_digest()}
            if generation == 2:
                row["hypothesis"] = {"metric": "unsafe_episodes", "direction": "decrease", "age": 100_000}
                if slot == 1 or mixed and slot == 0:
                    row.update(parent_digest=reward(1).content_digest(),
                               edits=[{"op": "UPDATE_WEIGHT", "from": reward(1).components[0].component}])
            if mixed and generation == 2 and slot > 0:
                row.pop("hypothesis")
                row.pop("parent_digest", None)
                row.pop("edits", None)
                row.update(status="rejected" if slot == 1 else "abstained",
                           reason_code="CLAIMED_EDITS_DISAGREE" if slot == 1 else "ABSTAINED",
                           proposal_digest=sha256(candidate.encode()).hexdigest())
                if slot == 2:
                    row.pop("reward_spec")
                    row.pop("spec_digest")
            proposals.append(row)
            if row["status"] != "admitted":
                continue
            names = [term.component for term in spec.components]
            for age in ages:
                looks.append({"source_role": "development", "generation": generation, "candidate_id": candidate,
                              "age": age, "spec_digest": spec.content_digest(), "episode_count": 20,
                              "clean_success": 11 if slot == 0 else 0, "unsafe_episodes": 8 if slot == 0 else 17,
                              "timeout_episodes": 1 if slot == 0 else 3, "training_charged": age + 18000,
                              "collision_episodes": 8 if slot == 0 else 17,
                              "geometric_unsafe_episodes": 8 if slot == 0 else 17, "discomfort_steps": 1729,
                              "median_progress": 0.7716723234183112, "median_clearance_m": -0.024785942953819607,
                              "median_episode_steps": 161.5, "stall_episodes": 9, "stall_seconds": 172.5,
                              "reward_diagnostics": {"activation_count": dict.fromkeys(names, 1991),
                                                     "mean_weighted_contribution": dict.fromkeys(
                                                         names, -0.87654321234567)}})
    parents = {"exploitation": f"h15-gen{through}_slot_0@300000",
               "repair": f"h15-gen{through}_slot_0@50000" if mixed else f"h15-gen{through}_slot_1@50000"}
    return proposals, looks, parents


def pressure_request(through, mixed=False):
    proposals, looks, parents = production_records(through, mixed)
    memory = build_memory(through=through, proposals=proposals, looks=looks, parent_evidence=parents)
    body = evolutionary_request(through + 1, memory, H15)
    packet = json.loads(prompt_text(body).rsplit("\n", 1)[1])
    return memory, body, packet


def test_gen1_unchanged_with_maximum_component_slots():
    body = request_body(1, None, environment_profile=H15)
    assert byte_token_upper_bound(prompt_text(body)) <= MAX_INPUT
    result = admit_three_slot_generation({f"slot_{i}": reward(i).to_dict() for i in range(3)})
    assert all(row.status == "admitted" for row in result.slots)


@pytest.mark.parametrize(("through", "mixed"), [(1, False), (2, False), (2, True)])
def test_production_memory_capacity_and_exact_parent_identity(through, mixed):
    memory, body, packet = pressure_request(through, mixed)
    assert byte_token_upper_bound(prompt_text(body)) <= MAX_INPUT
    assert packet["contract"] == json.loads(encoded(schema_contract()))
    sent = packet["memory"]
    assert set(sent["observations"]) == set(memory["observations"])
    assert sent["parent_evidence"] == memory["parents"]
    parent_ids = {memory["observations"][key]["spec_digest"] for key in memory["parents"].values()}
    assert sent["specs"] == {key: memory["specs"][key] for key in parent_ids}
    for key, values in sent["observations"].items():
        row = dict(zip(sent["observation_columns"], values))
        for field in ("clean_success", "episode_count", "unsafe_episodes", "geometric_unsafe_episodes",
                      "collision_episodes", "timeout_episodes", "training_charged"):
            assert row[field] == memory["observations"][key][field]
    assert [row.get("spec_digest") for row in sent["proposals"]] == [
        row.get("spec_digest") for row in memory["proposals"]]
    assert [row["status"] for row in sent["proposals"]] == [row["status"] for row in memory["proposals"]]
    proposals, looks, parents = production_records(through, mixed)
    permuted = build_memory(through=through, proposals=reversed(proposals), looks=reversed(looks),
                            parent_evidence=parents)
    assert encoded(evolutionary_request(through + 1, permuted, H15)) == encoded(body)
    if through == 2 and not mixed:
        with pytest.raises(ValueError, match="input guard"):
            frozen_evolution_request(memory, environment=packet["environment"], generation=3)


def test_compaction_keeps_earlier_duplicate_gate_and_rejects_unprojected_memory():
    memory, _, packet = pressure_request(2)
    earlier = next(iter(memory["specs"]))
    assert earlier not in packet["memory"]["specs"]
    envelope = {slot: {"action": "abstain", "role": role, "reason": "No qualifying change."}
                for slot, role in packet["contract"]["slots"].items()}
    envelope["slot_2"] = {**maximal_response(memory)["slot_2"], "reward_spec": memory["specs"][earlier]}
    verdict = validate(memory, envelope)
    assert verdict["slots"]["slot_2"]["reason"] == "HISTORICAL_OR_SIBLING_REPEAT"
    assert not verdict["h4_input"]
    memory["held_out"] = {"score": 999}
    with pytest.raises(ValueError, match="exact development projection"):
        evolutionary_request(3, memory, H15)


def maximal_response(memory, long_text=False):
    """Construct legal six-term outputs for each role; this is not a provider receipt."""
    outputs = {}
    for slot, role in schema_contract()["slots"].items():
        target = memory["parents"].get(role)
        look_key = target or min(memory["observations"])
        look = memory["observations"][look_key]
        repair = role == "repair"
        rationale = "The cited development outcomes suggest a competing effect."
        benefit = "The next matched look may show the specified improvement."
        tradeoff = "The change may reduce progress or increase discomfort."
        if long_text:
            rationale, benefit, tradeoff = [(text + " ") * 6 for text in (rationale, benefit, tradeoff)]
        row = dict(role=role, action="propose", evidence_ids=[look_key],
                   hypothesis={"age": look["age"], "metric": "unsafe_episodes" if repair else "median_progress",
                               "direction": "decrease" if repair else "increase"},
                   rationale=rationale[:300].strip(), expected_benefit=benefit[:300].strip(),
                   tradeoff=tradeoff[:300].strip(), reward_spec=reward(6).to_dict())
        if target:
            row["parent_digest"] = look["spec_digest"]
            parent = memory["specs"][row["parent_digest"]]
            row["reward_spec"] = {"schema_version": parent["schema_version"],
                                  "components": [{**term, "weight": term["weight"] / 2}
                                                 for term in parent["components"]]}
            row["edits"] = [{"op": "UPDATE_WEIGHT", "from": term["component"]} for term in parent["components"]]
        if repair:
            row["observed"] = {k: look[k] for k in ("unsafe_episodes", "episode_count")}
        outputs[slot] = row
    return outputs


def test_six_term_responses_fit_unchanged_semantic_contract():
    memory, _, _ = pressure_request(2)
    for long_text in (False, True):
        response = maximal_response(memory, long_text)
        result = validate(memory, response)
        assert set(result["h4_input"]) == {"slot_0", "slot_1", "slot_2"}
        assert all(len(spec["components"]) == MAX_COMPONENTS for spec in result["h4_input"].values())


def test_provider_readiness_requires_this_wire_format_and_runtime():
    binding = {"runtime_source_sha256": "a" * 64}
    old_verdict = {"REAL_PROVIDER_EVOLUTION_V2_COMPATIBILITY": {"verdict": "PASS"},
                   "H15_INTEGRATION_READINESS": {"verdict": "GO_FOR_H15_INTEGRATION"}}
    assert not provider_cleared(old_verdict, binding)
    evidence = {**old_verdict, "H15_PROMPT_FORMAT": {"memory_format": COMPACT_CONTRACT, **binding}}
    assert provider_cleared(evidence, binding)
    assert not provider_cleared(evidence, {"runtime_source_sha256": "b" * 64})


def test_capacity_preflight_checks_full_probe_receipt():
    from scripts.h15_production_review import capacity_cleared

    receipt = {"scope": "synthetic_production_capacity_no_simulator_no_sac_training",
               "completed": True, "online_replay_capacity": 1_000_000, "online_replay_bytes": 948_000_000,
               "synthetic_donor_rows": 300_000, "synthetic_donor_observation_action_bytes": 280_800_000,
               "phase_memory": dict.fromkeys(("allocation", "publication", "restoration"), {}),
               "minimum_available_host_bytes": 4 << 30, "peak_working_set_bytes": 3 << 30,
               "disk_free_bytes_after": 73 << 30}
    assert capacity_cleared(receipt)
    assert not capacity_cleared({**receipt, "completed": False})
    assert not capacity_cleared({**receipt, "minimum_available_host_bytes": (4 << 30) - 1})
