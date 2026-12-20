"""Deterministic local mock responses for offline and physical engineering tests."""
import json

from cardx.evolution_v2 import ROLES
from cardx.h4.contracts import WEIGHT_MAX


def term(name, weight, **params):
    return {"component": name, "params": params, "weight": weight}


def spec(*terms):
    return {"schema_version": "h4_modular_v1", "components": list(terms)}


def mock_envelope(body, *, path="default"):
    packet = json.loads(body["messages"][0]["content"].rsplit("\n", 1)[1])
    generation = packet["generation"]
    if generation == 1:
        return {
            "slot_0": spec(term("clearance_normalized@1", 0.2, margin_m=0.3), term("progress_delta@1", 0.8)),
            "slot_1": spec(term("clearance_normalized@1", 0.5, margin_m=0.3), term("progress_delta@1", 0.5)),
            "slot_2": spec(term("clearance_quadratic@1", 0.4, margin_m=0.3), term("progress_delta@1", 0.6)),
        }
    memory = packet["memory"]
    known = list(memory["specs"].values())
    context = {key: dict(zip(memory["observation_columns"], row)) for key, row in memory["observations"].items()}
    result = {slot: {"role": role, "action": "abstain", "reason": "No assigned qualifying evidence in this fixture."}
              for slot, role in ROLES.items()}
    if path == "empty":
        return result
    for slot, role in ROLES.items():
        target = memory["parent_evidence"].get(role)
        if target is None and role != "exploration":
            continue
        if not context:
            continue
        look = context[target] if target else context[sorted(context)[0]]
        current = {"role": role, "action": "propose", "evidence_ids": [target or sorted(context)[0]],
                   "rationale": "The cited development outcomes motivate a diagnostic alternative.",
                   "tradeoff": "The change may reduce progress.",
                   "expected_benefit": "The next matched developmental look may show improvement.",
                   "hypothesis": {"metric": "unsafe_episodes" if role == "repair" else "median_progress",
                                  "direction": "decrease" if role == "repair" else "increase", "age": look["age"]}}
        if role == "exploration":
            reward = spec(term("stall@1", 0.4, speed_m_s=0.05, goal_distance_m=1.0))
            if generation == 3:
                reward = spec(term("clearance_linear@1", 0.7, margin_m=0.3, floor_m=-0.3))
            current["reward_spec"] = known[0] if path == "invalid" and generation == 3 else reward
        else:
            parent_id = next(r["spec_digest"] for r in memory["proposals"]
                             if r["candidate_id"] == look["candidate_id"] and r["generation"] == look["generation"])
            parent = memory["specs"][parent_id]
            component = parent["components"][0]["component"]
            weight = WEIGHT_MAX[component] * (0.25 + generation * 0.07 + (0.12 if role == "repair" else 0))
            child = spec({**parent["components"][0], "weight": weight}, *parent["components"][1:])
            if child in known:
                continue
            current.update(parent_digest=parent_id, reward_spec=child, edits=[{"op": "UPDATE_WEIGHT", "from": component}])
            if role == "repair":
                current["observed"] = {k: look[k] for k in ("unsafe_episodes", "episode_count")}
                if path == "invalid" and generation == 3:
                    current["edits"] = [{"op": "REMOVE", "from": component}]
        result[slot] = current
    return result
