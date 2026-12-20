from copy import deepcopy
import json

import numpy as np
import pytest

from cardx.event_reward import events_from_archive_row
from cardx.evolution_memory import build_memory, request_body
from cardx.evolution_v2 import ROLES, schema_contract, semantic_diff, validate
from cardx.evolution_witness import diagnose
from cardx.h4.contracts import WEIGHT_MAX, parse_modular_spec


def spec(*terms):
    return {"schema_version": "h4_modular_v1", "components": [
        {"component": name, "weight": weight, "params": params} for name, weight, params in terms
    ]}


PARENT = spec(("clearance_quadratic@1", 4.2, {"margin_m": .15}), ("progress_delta@1", 2, {}))
CHILD = spec(("clearance_normalized@1", 2, {"margin_m": .15}), ("progress_delta@1", 2, {}))
CONTRACT = "crowdnav-h10-obs116-act2"
CONTEXT = {"profile": "H10", "contract": CONTRACT, "human_count": 10, "sensor_range_m": 5,
           "observation_width": 116, "action_width": 2}
DIGEST = parse_modular_spec(PARENT).content_digest()
REPLACE = {"op": "REPLACE", "from": "clearance_quadratic@1", "to": "clearance_normalized@1"}


def make_memory(**extras):
    identity = {"generation": 1, "candidate_id": "gen1_slot_1", "source_role": "development",
                "spec_digest": DIGEST}
    look = {**identity, "age": 50000, "episode_count": 20, "unsafe_episodes": 19,
            "clean_success": 1, "timeout_episodes": 0, "training_charged": 50000, **extras}
    proposal = {**identity, "lineage": "L_gen1_slot_1", "reward_spec": PARENT, "status": "admitted"}
    return build_memory(through=1, looks=[look], proposals=[proposal],
                        parent_evidence={"repair": "gen1_slot_1@50000", "exploitation": "gen1_slot_1@50000"})


def abstain():
    return {slot: {"action": "abstain", "role": role, "reason": "Insufficient evidence"} for slot, role in ROLES.items()}


def repair():
    return {"action": "propose", "role": "repair", "reward_spec": deepcopy(CHILD), "parent_digest": DIGEST,
            "evidence_ids": ["gen1_slot_1@50000"], "edits": [dict(REPLACE)],
            "hypothesis": {"metric": "unsafe_episodes", "direction": "decrease", "age": 50000},
            "observed": {"unsafe_episodes": 19, "episode_count": 20},
            "rationale": "Early unsafe outcomes were observed.", "expected_benefit": "May reduce unsafe episodes.",
            "tradeoff": "Progress could fall."}


def test_replacement_and_deterministic_canonical_h4_boundary():
    memory = make_memory()
    request = abstain() | {"slot_1": repair()}
    result = validate(memory, request)
    assert result == validate(memory, json.dumps(request, sort_keys=True))
    assert result["h4_input"] == {"slot_1": CHILD}
    assert result["slots"]["slot_1"]["analysis"]["operations"] == [REPLACE]
    assert len(result["slots"]["slot_1"]["analysis"]["term_changes"]) == 2
    assert result["slots"]["slot_1"]["functional_influence"] == "UNKNOWN"


def test_each_edit_and_multi_edit_without_count_cap():
    before = parse_modular_spec(PARENT)
    after = parse_modular_spec(spec(("clearance_quadratic@1", 3, {"margin_m": .2}),
                                   ("stall@1", .2, {"speed_m_s": .1, "goal_distance_m": 1})))
    claimed = [{"op": "REMOVE", "from": "progress_delta@1"}, {"op": "ADD", "to": "stall@1"},
               {"op": "UPDATE_WEIGHT", "from": "clearance_quadratic@1"},
               {"op": "UPDATE_PARAMS", "from": "clearance_quadratic@1"}]
    assert len(semantic_diff(before, after, claimed)["operations"]) == 4
    with pytest.raises(ValueError, match="CLAIMED_EDITS_DISAGREE"):
        semantic_diff(before, after, claimed[:-1])


@pytest.mark.parametrize(("field", "value", "code"), [
    ("hypothesis", {"metric": "unsafe", "direction": "decrease", "age": 50000}, "INVALID_HYPOTHESIS"),
    ("hypothesis", {"metric": "unsafe_episodes", "direction": "lower", "age": 50000}, "INVALID_HYPOTHESIS"),
    ("hypothesis", {"metric": "unsafe_episodes", "direction": "decrease", "age": 100000}, "REPAIR_HYPOTHESIS_MISMATCH"),
    ("evidence_ids", ["gen2_slot_1@50000"], "INVALID_EVIDENCE"),
    ("parent_digest", "1" * 64, "INVALID_PARENT"),
    ("observed", {"unsafe_episodes": 17, "episode_count": 20}, "REPAIR_EVIDENCE_MISMATCH"),
    ("edits", [{"op": "REPLACE", "from": "progress_delta@1", "to": "clearance_normalized@1"}], "INVALID_REPLACEMENT"),
    ("edits", [{"op": "ADD", "to": "clearance_normalized@1"}], "CLAIMED_EDITS_DISAGREE"),
    ("reward_spec", CHILD | {"fixed_task_reward": 1}, "H4_REJECTED"),
    ("reward_spec", spec(("clearance_normalized@1", 2.001, {"margin_m": .15})), "H4_REJECTED"),
    ("reward_spec", PARENT, "HISTORICAL_OR_SIBLING_REPEAT"),
    ("reward_spec", PARENT | {"components": PARENT["components"][::-1]}, "HISTORICAL_OR_SIBLING_REPEAT"),
    ("expected_benefit", "This guarantees safety.", "INVALID_OR_OVERCLAIMED_RATIONALE"),
    ("changed_component", None, "INVALID_ROLE_FIELDS"),
])
def test_invalid_proposals(field, value, code):
    output = validate(make_memory(), abstain() | {"slot_1": repair() | {field: value}})
    assert output["slots"]["slot_1"]["reason"] == code
    assert output["h4_input"] == {} and output["disposition"] == "ABSTAIN_ALL"


def test_duplicate_sibling_and_valid_exploitation_and_exploration():
    child = repair()
    exploit = {k: v for k, v in child.items() if k != "observed"} | {"role": "exploitation"}
    explore = {k: v for k, v in child.items() if k not in ("observed", "parent_digest", "edits")}
    explore.update(role="exploration", reward_spec=spec(("progress_clip@1", 1, {"clip_m": .2})))
    result = validate(make_memory(), {"slot_0": exploit, "slot_1": child, "slot_2": explore})
    assert set(result["h4_input"]) == {"slot_0", "slot_2"}
    assert result["slots"]["slot_1"]["sibling_duplicate"]
    assert result["slots"]["slot_2"]["novelty"]["structural"]


def test_explicit_abstention_and_bad_envelope():
    result = validate(make_memory(), abstain())
    assert all(r["status"] == "ABSTAINED" for r in result["slots"].values())
    assert result["disposition"] == "ABSTAIN_ALL"
    with pytest.raises(ValueError, match="INVALID_ENVELOPE"):
        validate(make_memory(), {})
    assert validate(make_memory(), abstain() | {"slot_1": abstain()["slot_1"] | {"changed_component": None}})[
        "slots"]["slot_1"]["reason"] == "INVALID_ABSTENTION"


def test_allowlisted_memory_and_environment_configurable_prompt():
    memory = make_memory(verification_id="SECRET_MARKER", resource_consumption={"private": "SECRET_MARKER"},
                         reward_diagnostics={"activation_count": {"clearance_quadratic@1": 123},
                                             "other": "SECRET_MARKER"})
    assert "SECRET_MARKER" not in repr(memory)
    h10 = request_body(memory, environment=CONTEXT, generation=2)
    h15 = request_body(memory, environment=CONTEXT | {
        "profile": "H15_RANDOMIZED_V1", "contract": "crowdnav-h15-example", "human_count": 15,
    }, generation=2)
    packets = [json.loads(body["messages"][0]["content"].rsplit("\n", 1)[-1]) for body in (h10, h15)]
    assert [p["environment"]["human_count"] for p in packets] == [10, 15]
    assert packets[0]["memory"] == packets[1]["memory"]
    assert packets[0]["contract"]["h4"]["terms"]["clearance_normalized@1"]["max_weight"] == WEIGHT_MAX["clearance_normalized@1"]
    assert packets[0]["contract"]["hypothesis"]["metric_and_direction"]["unsafe_episodes"] == "decrease"
    assert len(schema_contract()["h4"]["terms"]) == 7


@pytest.mark.parametrize("stale", [{"generation": 2}, {"source_role": "verification"}, {"source_role": "held_out"}])
def test_memory_rejects_non_development_and_future(stale):
    with pytest.raises(ValueError, match="Non-development or future"):
        make_memory(**stale)


def test_deserialized_memory_must_preserve_exact_projection():
    memory = make_memory()
    memory["proposals"][0]["verification_id"] = "LEAK"
    with pytest.raises(ValueError, match="exact development projection"):
        request_body(memory, environment=CONTEXT, generation=2)
    with pytest.raises(ValueError, match="cutoff"):
        request_body(make_memory(), environment=CONTEXT, generation=3)


def test_prior_rejection_edits_and_hypotheses_stay_separate_from_factual_looks():
    m = make_memory()
    proposal = m["proposals"][0] | {"source_role": "development", "reward_spec": PARENT}
    rejection = {
        "source_role": "development", "generation": 2, "candidate_id": "gen2_slot_1", "lineage": "L_gen2_slot_1",
        "status": "rejected", "proposal_digest": "a" * 64, "reason_code": "INVALID_HYPOTHESIS",
        "parent_digest": DIGEST, "edits": [REPLACE | {"verification_count": 1}],
        "hypothesis": {"metric": "unsafe_episodes", "direction": "decrease", "age": 50000, "future": 31},
    }
    updated = build_memory(through=2, looks=m["observations"].values(), proposals=[proposal, rejection],
                           parent_evidence=m["parents"])
    row = updated["proposals"][1]
    assert row["reason_code"] == "INVALID_HYPOTHESIS" and row["edits"] == [REPLACE]
    assert row["hypothesis"] == {
        "metric": "unsafe_episodes", "direction": "decrease", "age": 50000,
    }
    assert "future" not in repr(updated) and "verification_count" not in repr(updated)
    assert "gen2_slot_1" not in {record["candidate_id"] for record in updated["observations"].values()}
    request_body(updated, environment=CONTEXT, generation=3)


def test_near_equivalent_and_unknown_witness_preserve_protected_semantics():
    before, after = parse_modular_spec(PARENT), parse_modular_spec(CHILD)
    x = np.zeros(116)
    action = np.zeros(2)
    safe = events_from_archive_row(success=False, native_collision=False, geometric_overlap=False,
                                   timeout=False, terminated=False, truncated=False, minimum_clearance=1)
    unsafe = events_from_archive_row(success=False, native_collision=True, geometric_overlap=True,
                                     timeout=False, terminated=True, truncated=False, minimum_clearance=-0.1)
    kwargs = {"expected_environment": CONTRACT, "source_environment": CONTRACT}
    scored = diagnose(before, after, [(x, action, x, safe)] * 25 + [(x, action, x, unsafe)], scope="training", **kwargs)
    assert scored["status"] == "NEAR_EQUIVALENT" and scored["protected_rows_invariant"] == 1
    assert scored["changed_rows"] == 0 and not scored["development_gate_passed"]
    assert diagnose(before, after, None, scope="development", **kwargs)["status"] == "UNKNOWN_FUNCTIONAL_INFLUENCE"
    with pytest.raises(ValueError, match="environment"):
        diagnose(before, after, [], scope="training", source_environment="other", expected_environment=CONTRACT)
