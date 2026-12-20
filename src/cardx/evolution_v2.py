"""Offline Evolution V2 proposal boundary. This module has no dispatch entrypoint."""
from __future__ import annotations

import json
import re

from cardx.h4.contracts import ARCHIVE_ONLY, MAX_COMPONENTS, PARAM_BOUNDS, SCHEMA_VERSION, WEIGHT_MAX, parse_modular_spec
from cardx.h4.generation import REQUIRED_SLOTS, admit_three_slot_generation
from cardx.integrated.external_llm_interface import parse_json_strict, protected_event_contract
from cardx.scenarios import canonical_digest

VERSION = "cardx_evolution_v2"
EDIT_VERSION = "h4_semantic_edits_v1"
ROLES = dict(zip(REQUIRED_SLOTS, ("exploitation", "repair", "exploration")))
METRICS = {"clean_success": "increase", "unsafe_episodes": "decrease",
           "discomfort_steps": "decrease", "median_progress": "increase"}
EDIT_FIELDS = {"ADD": ("to",), "REMOVE": ("from",), "REPLACE": ("from", "to"),
               "UPDATE_WEIGHT": ("from",), "UPDATE_PARAMS": ("from",)}
PROPOSE = ("role", "action", "evidence_ids", "hypothesis", "rationale", "expected_benefit", "tradeoff", "reward_spec")
ROLE_FIELDS = {"exploitation": ("parent_digest", "edits"),
               "repair": ("parent_digest", "edits", "observed"), "exploration": ()}
ABSTAIN = ("role", "action", "reason")
TEXT_FIELDS = ("rationale", "expected_benefit", "tradeoff")
UNSUPPORTED = re.compile(r"\b(?:proves?|guarantees?|sole cause|caused (?:the|all)|will (?:prevent|eliminate))\b", re.I)
COMPONENTS = frozenset(WEIGHT_MAX) - ARCHIVE_ONLY


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def schema_contract():
    return {
        "version": VERSION,
        "slots": ROLES,
        "required_exact_propose_keys_by_role": {r: (*PROPOSE, *fields) for r, fields in ROLE_FIELDS.items()},
        "required_exact_abstain_keys": ABSTAIN,
        "optional_fields": [],
        "text_fields": TEXT_FIELDS,
        "max_trimmed_text_length": 300,
        "h4": {"schema_version": SCHEMA_VERSION, "max_components": MAX_COMPONENTS,
               "terms": {name: {"max_weight": WEIGHT_MAX[name], "params": PARAM_BOUNDS.get(name, {})}
                         for name in sorted(COMPONENTS)}},
        "hypothesis": {"exact_keys": ("metric", "direction", "age"), "metric_and_direction": METRICS,
                       "age": "positive training steps; repair uses the cited failed look age"},
        "repair_observed_exact_keys": ("unsafe_episodes", "episode_count"),
        "semantic_edit_version": EDIT_VERSION,
        "semantic_edit_keys_in_addition_to_op": EDIT_FIELDS,
        "protected_events": protected_event_contract(),
    }


def _terms(spec):
    return {term.component: term.to_dict() for term in spec.components}


def signature(spec):
    return frozenset(_terms(spec))


def _edit(op, **keys):
    return {"op": op, **keys}


def semantic_diff(parent, child, claimed):
    """Derive changed terms from H4. A declared replacement may pair two real disjoint changes."""
    before, after = _terms(parent), _terms(child)
    removed, added = before.keys() - after.keys(), after.keys() - before.keys()
    if not isinstance(claimed, list) or not claimed:
        raise ValueError("MISSING_EDITS")
    computed = []
    for edit in claimed:
        op = edit.get("op") if isinstance(edit, dict) else None
        if (not isinstance(op, str) or op not in EDIT_FIELDS or set(edit) != {"op", *EDIT_FIELDS[op]}
                or any(not isinstance(edit[k], str) or edit[k] not in COMPONENTS for k in EDIT_FIELDS[op])):
            raise ValueError("INVALID_EDIT_SCHEMA")
        if op == "REPLACE":
            src, dst = edit["from"], edit["to"]
            if src not in removed or dst not in added:
                raise ValueError("INVALID_REPLACEMENT")
            removed.remove(src)
            added.remove(dst)
            computed.append(_edit("REPLACE", **{"from": src, "to": dst}))
    computed.extend(_edit("REMOVE", **{"from": src}) for src in sorted(removed))
    computed.extend(_edit("ADD", to=dst) for dst in sorted(added))
    for name in sorted(before.keys() & after.keys()):
        if before[name]["weight"] != after[name]["weight"]:
            computed.append(_edit("UPDATE_WEIGHT", **{"from": name}))
        if before[name]["params"] != after[name]["params"]:
            computed.append(_edit("UPDATE_PARAMS", **{"from": name}))
    if sorted(map(canonical, claimed)) != sorted(map(canonical, computed)):
        raise ValueError("CLAIMED_EDITS_DISAGREE")
    term_changes = [{"component": name, "before": before.get(name), "after": after.get(name)}
                    for name in sorted(before.keys() | after.keys()) if before.get(name) != after.get(name)]
    return {"operations": sorted(computed, key=canonical), "term_changes": term_changes}


def novelty(spec, history):
    return {
        "exact": any(spec.content_digest() == old.content_digest() for old in history),
        "cosmetic": any(_terms(spec) == _terms(old) and spec.content_digest() != old.content_digest()
                        for old in history),
        "structural": all(signature(spec) != signature(old) for old in history),
        "parameter": any(signature(spec) == signature(old) for old in history)
                     and all(_terms(spec) != _terms(old) for old in history),
    }


def _text(value):
    return isinstance(value, str) and 1 <= len(value.strip()) <= 300


def validate(memory, envelope):
    """Validate three role slots. Only accepted contract proposals become bare H4 input."""
    if isinstance(envelope, str):
        envelope = parse_json_strict(envelope)
    if not isinstance(envelope, dict) or set(envelope) != set(REQUIRED_SLOTS):
        raise ValueError("INVALID_ENVELOPE")
    from cardx.evolution_memory import require_projected

    require_projected(memory)
    known = {digest: parse_modular_spec(spec, allow_parent_metadata=False)
             for digest, spec in memory["specs"].items()}
    outcomes, admitted = {}, {}
    seen = []
    for slot, role in ROLES.items():
        proposal = envelope[slot]
        supplied = proposal.get("reward_spec") if isinstance(proposal, dict) else None
        h4 = admit_three_slot_generation({slot: supplied})
        receipt = next(item for item in h4.slots if item.slot == slot)
        row = {"status": "REJECTED", "h4_valid": receipt.status == "admitted", "h4_reason": receipt.reason}
        outcomes[slot] = row
        if row["h4_valid"]:
            spec = parse_modular_spec(supplied, allow_parent_metadata=False)
            row.update(spec_digest=spec.content_digest(), novelty=novelty(spec, tuple(known.values())),
                       sibling_duplicate=any(_terms(spec) == _terms(old) for old in seen))
            seen.append(spec)
        try:
            diagnostics = _validate_role(proposal, role, row, memory, known)
        except ValueError as exc:
            row["reason"] = str(exc)
            continue
        row.update(diagnostics)
        if row["status"] == "ACCEPTED_PROPOSAL_CONTRACT":
            admitted[slot] = spec.to_dict()
    return {"slots": outcomes, "h4_input": admitted, "disposition": "ADMIT_ELIGIBLE" if admitted else "ABSTAIN_ALL"}


def _validate_role(proposal, role, row, memory, known):
    if not isinstance(proposal, dict) or proposal.get("role") != role:
        raise ValueError("INVALID_ROLE")
    if proposal.get("action") == "abstain":
        if set(proposal) != set(ABSTAIN) or not _text(proposal.get("reason")):
            raise ValueError("INVALID_ABSTENTION")
        return {"status": "ABSTAINED", "reason": proposal["reason"], "h4_reason": None}
    if proposal.get("action") != "propose" or set(proposal) != set((*PROPOSE, *ROLE_FIELDS[role])):
        raise ValueError("INVALID_ROLE_FIELDS")
    if not row["h4_valid"]:
        raise ValueError("H4_REJECTED")
    history = row["novelty"]
    if history["exact"] or history["cosmetic"] or row["sibling_duplicate"]:
        raise ValueError("HISTORICAL_OR_SIBLING_REPEAT")
    if not all(_text(proposal[k]) and not UNSUPPORTED.search(proposal[k]) for k in TEXT_FIELDS):
        raise ValueError("INVALID_OR_OVERCLAIMED_RATIONALE")
    observations = memory["observations"]
    ids = proposal["evidence_ids"]
    if (not isinstance(ids, list) or not ids or not all(isinstance(e, str) and e in observations for e in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("INVALID_EVIDENCE")
    h = proposal["hypothesis"]
    if (not isinstance(h, dict) or set(h) != {"metric", "direction", "age"}
            or not isinstance(h["metric"], str) or METRICS.get(h["metric"]) != h["direction"]
            or h["metric"] not in METRICS or type(h["age"]) is not int or h["age"] <= 0):
        raise ValueError("INVALID_HYPOTHESIS")
    details = {}
    if role == "exploration":
        if not history["structural"]:
            raise ValueError("EXPLORATION_REQUIRES_NEW_COMPONENT_SET")
    else:
        target = memory["parents"][role]
        if target is None or target not in ids or proposal["parent_digest"] != observations[target]["spec_digest"]:
            raise ValueError("INVALID_PARENT")
        parent = known[observations[target]["spec_digest"]]
        if role == "repair":
            observed = proposal["observed"]
            look = observations[target]
            measurements = {k: look[k] for k in ("unsafe_episodes", "episode_count")}
            if (not isinstance(observed, dict) or any(type(v) is not int for v in observed.values())
                    or observed != measurements or not measurements["unsafe_episodes"]):
                raise ValueError("REPAIR_EVIDENCE_MISMATCH")
            if h["metric"] != "unsafe_episodes" or h["age"] != look["age"]:
                raise ValueError("REPAIR_HYPOTHESIS_MISMATCH")
        child = parse_modular_spec(proposal["reward_spec"], allow_parent_metadata=False)
        details = semantic_diff(parent, child, proposal["edits"])
    return {"status": "ACCEPTED_PROPOSAL_CONTRACT", "analysis": details, "functional_influence": "UNKNOWN"}
