"""Allowlisted developmental memory and deterministic offline request rendering."""
import math
import re

from cardx.evolution_v2 import COMPONENTS, EDIT_FIELDS, METRICS, VERSION, canonical, schema_contract
from cardx.h4.contracts import parse_modular_spec
from cardx.integrated.xai_generation import MODEL, MAX_INPUT, MAX_OUTPUT, byte_token_upper_bound

IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,48}")
HEX = re.compile(r"[0-9a-f]{64}")
FORBIDDEN_ID = re.compile(r"verif|held.?out|final|test", re.I)
COUNT_FIELDS = ("episode_count", "clean_success", "unsafe_episodes", "timeout_episodes",
                "collision_episodes", "geometric_unsafe_episodes", "discomfort_steps", "training_charged",
                "stall_episodes")
MEASURE_FIELDS = ("median_progress", "median_clearance_m", "median_episode_steps", "stall_seconds")
REJECTION_CODES = frozenset({"H4_REJECTED", "HISTORICAL_OR_SIBLING_REPEAT", "INVALID_ROLE_FIELDS",
                             "INVALID_ROLE", "INVALID_HYPOTHESIS", "INVALID_EVIDENCE", "INVALID_PARENT",
                             "INVALID_REPLACEMENT", "CLAIMED_EDITS_DISAGREE", "INVALID_EDIT_SCHEMA",
                             "MISSING_EDITS", "REPAIR_EVIDENCE_MISMATCH", "REPAIR_HYPOTHESIS_MISMATCH",
                             "EXPLORATION_REQUIRES_NEW_COMPONENT_SET", "INVALID_OR_OVERCLAIMED_RATIONALE",
                             "INVALID_ABSTENTION", "ABSTAINED", "UNKNOWN_REJECTION"})
COMPACT_CONTRACT = "cardx_h15_development_memory_compact_v1"


def _id(value):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value) or FORBIDDEN_ID.search(value):
        raise ValueError("Invalid developmental identifier")
    return value


def _sha(value):
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise ValueError("Invalid development digest")
    return value


def _number(value, *, count):
    if count:
        if type(value) is not int or value < 0:
            raise ValueError("Invalid development count")
    elif type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Invalid developmental measure")
    return value


def _diagnostics(source):
    result = {}
    for metric in ("activation_count", "mean_weighted_contribution"):
        if metric in source:
            result[metric] = {
                name: _number(source[metric][name], count=metric == "activation_count")
                for name in sorted(COMPONENTS) if name in source[metric]
            }
    return result


def build_memory(*, through, looks, proposals, parent_evidence):
    """Project verifier-fed records. Caller owns receipt authentication and role attestation."""
    if type(through) is not int or through < 1:
        raise ValueError("Invalid developmental cutoff")

    def boundary(row):
        g = row.get("generation")
        if row.get("source_role") != "development" or type(g) is not int or not 1 <= g <= through:
            raise ValueError("Non-development or future record")
        return g

    specs, observations, history = {}, {}, []
    for proposed in proposals:
        generation = boundary(proposed)
        candidate, lineage = _id(proposed["candidate_id"]), _id(proposed["lineage"])
        status = proposed["status"]
        row = {"generation": generation, "candidate_id": candidate, "lineage": lineage, "status": status}
        if status not in ("admitted", "rejected", "abstained"):
            raise ValueError("Invalid proposal disposition")
        if proposed.get("reward_spec") is not None:
            canonical_spec = parse_modular_spec(proposed["reward_spec"], allow_parent_metadata=False)
            digest = canonical_spec.content_digest()
            if digest != _sha(proposed["spec_digest"]):
                raise ValueError("Reward identity mismatch")
            row["spec_digest"] = digest
            if status == "admitted":
                specs[digest] = canonical_spec.to_dict()
            else:
                row["reward_spec"] = canonical_spec.to_dict()
        elif status == "admitted":
            raise ValueError("Admitted development proposal is missing its H4 spec")
        if "proposal_digest" in proposed:
            row["proposal_digest"] = _sha(proposed["proposal_digest"])
        if proposed.get("parent_digest") is not None:
            row["parent_digest"] = _sha(proposed["parent_digest"])
        if "hypothesis" in proposed:
            h = proposed["hypothesis"]
            metric, direction = h["metric"], h["direction"]
            age = _number(h["age"], count=True)
            if metric not in METRICS or direction != METRICS[metric] or age < 1:
                raise ValueError("Invalid historical hypothesis")
            row["hypothesis"] = {"metric": metric, "direction": direction, "age": age}
        if status != "admitted":
            code = proposed.get("reason_code")
            row["reason_code"] = code if isinstance(code, str) and code in REJECTION_CODES else "UNKNOWN_REJECTION"
        if "edits" in proposed:
            edits = []
            for edit in proposed["edits"]:
                op = edit["op"]
                keys = EDIT_FIELDS.get(op)
                if keys is None or any(edit.get(k) not in COMPONENTS for k in keys):
                    raise ValueError("Invalid historical semantic edit")
                edits.append({"op": op, **{k: edit[k] for k in keys}})
            row["edits"] = edits
        history.append(row)
    identities = {(r["generation"], r["candidate_id"]): r for r in history}
    if len(identities) != len(history):
        raise ValueError("Duplicate history identity")
    for row in history:
        if "parent_digest" in row and not any(
            old["generation"] < row["generation"] and old["status"] == "admitted"
            and old.get("spec_digest") == row["parent_digest"] for old in history
        ):
            raise ValueError("Parent lineage is outside the earlier development history")
    for look in looks:
        generation = boundary(look)
        cid = _id(look["candidate_id"])
        parent = identities.get((generation, cid))
        if not parent or parent["status"] != "admitted" or parent["spec_digest"] != look["spec_digest"]:
            raise ValueError("Development look is not bound to admitted lineage")
        age = _number(look["age"], count=True)
        if age <= 0 or f"{cid}@{age}" in observations:
            raise ValueError("Invalid or duplicate development look age")
        row = {"source_role": "development", "generation": generation, "candidate_id": cid, "age": age,
               "spec_digest": parent["spec_digest"]}
        for key in COUNT_FIELDS + MEASURE_FIELDS:
            if key in look:
                row[key] = _number(look[key], count=key in COUNT_FIELDS)
        for key in ("episode_count", "clean_success", "unsafe_episodes", "timeout_episodes", "training_charged"):
            if key not in row:
                raise ValueError("Incomplete development look")
        n = row["episode_count"]
        if not n or any(row.get(k, 0) > n for k in (*COUNT_FIELDS[1:6], "stall_episodes")):
            raise ValueError("Inconsistent development episode counts")
        diagnostics = _diagnostics(look.get("reward_diagnostics", {}))
        if diagnostics:
            row["reward_diagnostics"] = diagnostics
        observations[f"{cid}@{age}"] = row
    parents = {role: parent_evidence.get(role) for role in ("exploitation", "repair")}
    for role, evidence in parents.items():
        if evidence is None:
            continue
        metric = "unsafe_episodes" if role == "repair" else "clean_success"
        if evidence not in observations or not observations[evidence][metric]:
            raise ValueError("Parent look lacks the required development signal")
    return {"through": through, "specs": specs, "observations": observations, "parents": parents,
            "proposals": sorted(history, key=lambda row: (row["generation"], row["candidate_id"]))}


def require_projected(memory):
    proposed = []
    for row in memory["proposals"]:
        item = {**row, "source_role": "development"}
        if row["status"] == "admitted":
            item["reward_spec"] = memory["specs"][row["spec_digest"]]
        proposed.append(item)
    if build_memory(through=memory["through"], looks=memory["observations"].values(), proposals=proposed,
                    parent_evidence=memory["parents"]) != memory:
        raise ValueError("Only the exact development projection is accepted")


def _provider_memory(memory, columns):
    """Keep every look and reward identity while sending exact specs only for assigned parents."""
    observations = memory["observations"]
    parent_keys = {key for key in memory["parents"].values() if key is not None}
    parent_digests = {observations[key]["spec_digest"] for key in parent_keys}
    specs = {digest: memory["specs"][digest] for digest in sorted(parent_digests)}
    component_order = sorted(COMPONENTS)
    proposals = []
    for row in memory["proposals"]:
        summary = {k: row[k] for k in ("generation", "candidate_id", "status", "reason_code", "spec_digest",
                                       "parent_digest", "hypothesis") if k in row}
        digest = row.get("spec_digest")
        if digest:
            spec = memory["specs"][digest] if row["status"] == "admitted" else row["reward_spec"]
            summary["component_set"] = sorted(component_order.index(term["component"]) for term in spec["components"])
            if digest in parent_digests and row["status"] == "admitted":
                summary["lineage"] = row["lineage"]
        proposals.append(summary)

    def compact_row(key, row):
        values = [row.get(k) for k in columns]
        for field in MEASURE_FIELDS:
            index = columns.index(field)
            if isinstance(values[index], float):
                values[index] = float(format(values[index], ".6g"))
        diagnostics = row.get("reward_diagnostics")
        if key in parent_keys and diagnostics:
            names = [term["component"] for term in specs[row["spec_digest"]]["components"]]
            values[-1] = {
                metric: [float(format(by_name[name], ".6g")) if isinstance(by_name.get(name), float)
                         else by_name.get(name) for name in names]
                for metric, by_name in diagnostics.items()
            }
        else:
            values[-1] = None
        return values

    return {"through": memory["through"], "specs": specs, "proposals": proposals, "component_order": component_order,
            "parent_evidence": memory["parents"], "observation_columns": columns,
            "observations": {key: compact_row(key, row) for key, row in observations.items()}}


def request_body(memory, *, environment, generation, compact=False):
    """Render a compact, config-bound request without a provider call."""
    if generation != memory["through"] + 1:
        raise ValueError("Request generation must follow the development cutoff")
    require_projected(memory)
    contract = environment["contract"]
    if not isinstance(contract, str) or not re.fullmatch(r"[a-z0-9-]{1,150}", contract) or FORBIDDEN_ID.search(contract):
        raise ValueError("Invalid environment contract identity")
    context = {"profile": _id(environment["profile"]), "contract": contract,
               "human_count": _number(environment["human_count"], count=True),
               "sensor_range_m": _number(environment["sensor_range_m"], count=False)}
    for field in ("observation_width", "action_width"):
        context[field] = _number(environment[field], count=True)
    columns = ("generation", "candidate_id", "age", *COUNT_FIELDS, *MEASURE_FIELDS, "reward_diagnostics")
    curves = {key: [row.get(k) for k in columns] for key, row in memory["observations"].items()}
    if any(row["source_role"] != "development" or row["generation"] >= generation for row in memory["observations"].values()):
        raise ValueError("Invalid prompt evidence boundary")
    packet = {
        "generation": generation, "environment": context, "contract": schema_contract(),
        "memory": {"through": memory["through"], "specs": memory["specs"], "proposals": memory["proposals"],
                   "parent_evidence": memory["parents"], "observation_columns": columns, "observations": curves},
    }
    instructions = (
        f"Return one {VERSION} JSON object with exactly slot_0,slot_1,slot_2. "
        "Use each slot's designated role and exact keys for action propose or abstain; omit every other field. "
        "For reward_spec use only schema_version and components, each term exactly component,params,weight. "
        "Use every listed parameter and inclusive bounds; weight is positive and at most its component max. "
        "Observe the fixed task and protected events. Never repeat or reorder a known or sibling spec. "
        "Cite unique observation keys. Exploitation and repair must cite their assigned look and full parent digest "
        "from the matching proposal record. Preserve demonstrated strengths or abstain. Describe symptoms, "
        "a tentative explanation, expected benefit and a possible downside. Claims of a proven cause are unsupported. "
        "Repair must quote observed unsafe_episodes and episode_count, and hypothesize unsafe_episodes/decrease "
        "at the failed look age. Exploration has no parent or edits and needs an unseen component set. "
        "Edits list exactly the semantic difference. REPLACE pairs one removed and one added component; "
        "UPDATE_WEIGHT and UPDATE_PARAMS refer to retained components. No redundant ops. "
        "If a focused or grounded proposal cannot be made, use abstain. Null denotes an unknown observation.\n"
    )
    if compact:
        packet["memory_format"] = COMPACT_CONTRACT
        packet["memory"] = _provider_memory(memory, columns)
        instructions = (
            "Return JSON with exactly slot_0,slot_1,slot_2 and their designated roles. Follow the exact propose "
            "or abstain keys. RewardSpec keys: schema_version,components. Each term: component,params,weight. "
            "Supply all params within inclusive bounds and positive bounded weights. Preserve protected events. "
            "Never repeat or reorder a known or sibling spec. Proposal component_set indices refer to component_order "
            "(zero-based); history includes H4-valid rejections. Exploration needs an unseen component set and no "
            "parent or edits. Cite unique exact observation keys. Exploitation and repair must cite their assigned "
            "look and full parent digest; specs gives their exact parent rewards. Describe the symptom, tentative "
            "explanation, expected benefit and downside concisely. Preserve demonstrated strengths or abstain. "
            "Repair quotes observed unsafe_episodes and episode_count with unsafe_episodes/decrease at that look age. "
            "Edits must match the exact semantic difference: REPLACE pairs a removed and added term, UPDATE_WEIGHT "
            "and UPDATE_PARAMS apply to retained terms. Null denotes unavailable data. Measurements are rounded; "
            "counts are exact. Parent diagnostic vectors follow their RewardSpec component order.\n"
        )
    prompt = instructions + canonical(packet)
    if byte_token_upper_bound(prompt) > MAX_INPUT:
        raise ValueError("Local input guard exceeded before dispatch")
    return {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"}, "max_completion_tokens": MAX_OUTPUT,
            "reasoning_effort": "none", "n": 1, "stream": False}
