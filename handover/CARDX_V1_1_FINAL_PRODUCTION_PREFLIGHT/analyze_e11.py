"""Reconcile E1.1 wire evidence and score it against the fixed offline contract."""
import csv

from cardx.evolution_v2 import ABSTAIN, METRICS, PROPOSE, ROLES, ROLE_FIELDS, semantic_diff, validate
from cardx.evolution_witness import diagnose
from cardx.h4.contracts import parse_modular_spec
from cardx.integrated.xai_generation import completion
from cardx.transitions import write_json

from run_e11 import (
    E1, ENVIRONMENT, OUT, PHYSICAL, RESERVE_TICKS, SCOPES, AuthorizationLedger,
    file_sha256, historical_memory, parse_json_strict, read, verify_execution,
)
from replay_and_freeze import training_rows


def dimensions(proposal, slot, memory, child):
    p = proposal if isinstance(proposal, dict) else {}
    role = ROLES[slot]
    target = memory["parents"].get(role)
    evidence = memory["observations"].get(target, {})
    ids = p.get("evidence_ids")
    evidence_valid = bool(isinstance(ids, list) and ids and all(
        isinstance(v, str) and v in memory["observations"] for v in ids
    ) and len(set(ids)) == len(ids))
    expected = ("role", "action", "reason") if p.get("action") == "abstain" else (*PROPOSE, *ROLE_FIELDS[role])
    proposed = p.get("action") == "propose"
    h = p.get("hypothesis")
    hypothesis_valid = bool(isinstance(h, dict) and set(h) == {"metric", "direction", "age"}
                           and isinstance(h["metric"], str) and h["metric"] in METRICS
                           and METRICS[h["metric"]] == h["direction"] and type(h["age"]) is int and h["age"] > 0)
    if role == "repair":
        hypothesis_valid = hypothesis_valid and h["metric"] == "unsafe_episodes" and h["age"] == evidence.get("age")
    parent_valid = bool(target and evidence_valid and target in ids and p.get("parent_digest") == evidence["spec_digest"])
    observed = p.get("observed")
    required_observed = {k: evidence.get(k) for k in ("unsafe_episodes", "episode_count")}
    count_valid = bool(isinstance(observed, dict) and all(type(v) is int for v in observed.values())
                       and observed == required_observed and required_observed["unsafe_episodes"])
    independent_diff = None
    edit_result = None
    if proposed and role != "exploration" and child and evidence:
        parent = parse_modular_spec(memory["specs"][evidence["spec_digest"]])
        before = {t.component: t.to_dict() for t in parent.components}
        after = {t.component: t.to_dict() for t in child.components}
        independent_diff = {"edits_claimed": p.get("edits"), "term_changes": [
            {"component": k, "before": before.get(k), "after": after.get(k)}
            for k in sorted(before.keys() | after.keys()) if before.get(k) != after.get(k)
        ]}
        try:
            independent_diff["verified"] = semantic_diff(parent, child, p.get("edits"))
        except ValueError as exc:
            edit_result = str(exc)
        else:
            edit_result = "VERIFIED"
    return {
        "role_and_exact_field_schema_valid": bool(p.get("role") == role and set(p) == set(expected)
                                                  and p.get("action") in ("propose", "abstain")),
        "parent_lineage_valid": parent_valid if proposed and role != "exploration" else None,
        "evidence_valid": evidence_valid and (role == "exploration" or parent_valid) if proposed else None,
        "repair_counts_valid": count_valid if proposed and role == "repair" else None,
        "hypothesis_valid": hypothesis_valid if proposed else None,
        "verified_semantic_edits": edit_result, "tradeoff": p.get("tradeoff"),
    }, independent_diff


def main():
    authorization, frozen = verify_execution()
    stage = OUT / "provider"
    ledger = {r["attempt_key"]: r for r in AuthorizationLedger(OUT / "REQUEST_LEDGER.jsonl").entries()}
    frozen_rows = {r["context"]: r for r in frozen["requests"]}
    samples = list(training_rows())
    old_return = read(E1 / "REWARD_SPEC_DIFFS.json")
    e1_bc = parse_modular_spec(next(r["canonical_spec"] for r in old_return if r["request"] == "BC" and r["slot"] == "slot_1"))
    prior = read(E1 / "FUNCTIONAL_WITNESSES.json")
    rows, diffs, receipts, output_manifest, witnesses = [], [], [], {}, []
    confirmed_ticks, unresolved_reserve, input_tokens, output_tokens, reasoning_tokens = 0, 0, 0, 0, 0
    for level, context in enumerate(SCOPES, 1):
        memory = historical_memory(level)
        row = frozen_rows[context]
        capture_path = stage / f"{context}.capture.json"
        capture = read(capture_path) if capture_path.is_file() else {}
        raw_path = stage / f"{context}.response.json"
        envelope, provenance, usage = {}, {}, {}
        available = raw_path.is_file() and capture.get("status") == "RECEIVED"
        if available:
            claim = ledger[context]
            assert claim["authorization_sha256"] == f"{authorization}:{context}"
            assert claim["metadata"]["body_sha256"] == capture["body_sha256"] == row["body_sha256"]
            assert capture["authenticated_transport"] and file_sha256(raw_path) == capture["response_sha256"]
            output_manifest[raw_path.name] = file_sha256(raw_path)
            raw = raw_path.read_bytes()
            try:
                body = parse_json_strict(raw.decode())
                usage = body.get("usage") or {}
                choice, = body["choices"]
                parsed = parse_json_strict(choice["message"]["content"])
                if isinstance(parsed, dict):
                    envelope = parsed
            except (ValueError, KeyError, TypeError, RecursionError, AttributeError):
                pass
            try:
                _, provenance = completion(raw)
            except ValueError:
                pass
        if capture:
            output_manifest[capture_path.name] = file_sha256(capture_path)
        cost = usage.get("cost_in_usd_ticks")
        if type(cost) is int and cost >= 0:
            confirmed_ticks += cost
        elif context in ledger:
            unresolved_reserve += RESERVE_TICKS
        input_tokens += usage.get("prompt_tokens") or 0
        output_tokens += usage.get("completion_tokens") or 0
        reasoning_tokens += (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
        receipts.append({"context": context, "provider_compatible_complete": bool(provenance), "capture": capture,
                         "usage": usage, "provider": provenance, "frozen_request_sha256": row["body_sha256"],
                         "historical_context_sha256": row["memory_sha256"], "prompt_version": "cardx_evolution_v2"})
        # Missing slots stay missing in evidence. The fixed validator scores available slots without filling proposals.
        scored = validate(memory, {slot: envelope.get(slot) for slot in ROLES})
        historic = {d: parse_modular_spec(s) for d, s in memory["specs"].items()}
        for slot in ROLES:
            p = envelope.get(slot)
            fixed = scored["slots"][slot]
            child = parse_modular_spec(p["reward_spec"], allow_parent_metadata=False) if fixed["h4_valid"] else None
            details, edits = dimensions(p, slot, memory, child)
            result = {"context": context, "slot": slot, "returned": slot in envelope, "h4_valid": fixed["h4_valid"],
                      "h4_reason": fixed["h4_reason"], "fixed_validator_status": fixed["status"],
                      "fixed_validator_reason": fixed.get("reason"),
                      "within_generation_duplicate": fixed.get("sibling_duplicate"),
                      **(fixed.get("novelty") or {}), **details}
            rows.append(result)
            diff = {"context": context, "slot": slot, "raw_proposal": p, "canonical_spec": child.to_dict() if child else None,
                    "candidate_sha256": child.content_digest() if child else None, "computed_diff": edits}
            diffs.append(diff)
            if not child:
                continue
            kw = dict(scope="training", source_environment=ENVIRONMENT["contract"], expected_environment=ENVIRONMENT["contract"])
            comparisons = {d: diagnose(old, child, samples, **kw) for d, old in historic.items()}
            witnessed = {"context": context, "slot": slot, "comparisons_to_historical": comparisons,
                         "relevant_parent": p.get("parent_digest") if isinstance(p.get("parent_digest"), str) else None,
                         "development_support": "UNAVAILABLE"}
            if slot == "slot_1":
                witnessed["comparison_to_e1_bc_repair"] = diagnose(e1_bc, child, samples, **kw)
            witnesses.append(witnessed)
        for slot in sorted(set(envelope) - set(ROLES)):
            diffs.append({"context": context, "slot": slot, "raw_proposal": envelope[slot], "extra_slot": True})
    write_json(OUT / "PROVIDER_RECEIPTS.json", receipts)
    write_json(OUT / "RAW_RESPONSE_MANIFEST.json", {"directory": "provider", "hashes": output_manifest})
    write_json(OUT / "SEMANTIC_REWARD_DIFFS.json", diffs)
    write_json(OUT / "FUNCTIONAL_WITNESSES.json", {"comparisons": witnesses, "e1_reference_protected": prior["protected_rows_invariant"],
                                                "e1_reference_unprotected": prior["unprotected_rows_per_spec"]})
    write_json(OUT / "RESOURCE_ACCOUNTING.json", {
        "real_request_reservations": len(ledger), "captured_responses": len(output_manifest.keys() & {"A.response.json", "B.response.json"}),
        "confirmed_cost_ticks": confirmed_ticks, "confirmed_cost_usd": f"{confirmed_ticks / 10**10:.10f}".rstrip("0"),
        "conservative_unresolved_ticks": unresolved_reserve, "reserved_max_ticks": len(ledger) * RESERVE_TICKS,
        "input_tokens": input_tokens, "output_tokens": output_tokens, "reasoning_tokens": reasoning_tokens,
        "automatic_retries": 0, "paid_repairs": 0, "physical": PHYSICAL,
    })
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with (OUT / "CANDIDATE_COMPARISON.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
