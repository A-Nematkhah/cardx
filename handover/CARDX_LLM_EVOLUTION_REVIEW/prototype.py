"""Offline-only evolutionary packet and proposal review. No transport or learner entrypoint."""
from dataclasses import dataclass
import json
from pathlib import Path
from statistics import median

import numpy as np
from cardx.files import file_sha256
from cardx.auth_seal import verify_authorization_digest
from cardx.h4.composer import compose_modular_reward, modular_reward_identity
from cardx.h4.contracts import parse_modular_spec
from cardx.h4.generation import REQUIRED_SLOTS, admit_three_slot_generation
from cardx.integrated.external_llm_interface import (
    active_component_registry, generation_prompt_packet, h4_json_schema, parse_json_strict, protected_event_contract,
)

ROLES = dict(zip(REQUIRED_SLOTS, ("exploitation", "repair", "exploration")))
OUTCOMES = {"clean_success": "increase", "unsafe_episodes": "decrease",
            "discomfort_steps": "decrease", "median_progress": "increase"}
MISSING = {"true_stall_steps": None, "oscillation": None, "term_activation": None,
           "reward_component_contributions": None, "development_transition_witness": None}


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def read(path):
    return parse_json_strict(path.read_text(encoding="utf-8-sig"))


def components(spec):
    return {term.component: {"weight":term.weight, "params":dict(term.params)} for term in spec.components}


def reward_diff(parent, child):
    prior = components(parent) if parent is not None else {}
    new = components(child)
    return [{"component":name, "before":prior.get(name), "after":new.get(name)}
            for name in sorted(prior.keys() | new.keys()) if prior.get(name) != new.get(name)]


def risk_lookup(rows):
    return {
        "n":len(rows), "native_success":sum(r["native_success"] for r in rows),
        "clean":sum(r["clean_success"] for r in rows), "unsafe":sum(r["unsafe_episode"] for r in rows),
        "collision":sum(r["native_collision"] for r in rows), "overlap":sum(r["geometric_unsafe"] for r in rows),
        "timeout":sum(r["timeout"] for r in rows), "median_clearance_m":round(median(r["minimum_clearance_m"] for r in rows), 5),
        "median_progress":round(median(r["normalized_goal_progress"] for r in rows), 5),
        "median_steps":median(r["steps"] for r in rows), "discomfort_steps":sum(r["discomfort_steps"] for r in rows),
        "negative_progress":sum(r["normalized_goal_progress"] < 0 for r in rows),
        "unsafe_cases":[r["registry_scenario_id"] for r in rows if r["unsafe_episode"]],
    }


def memory_from_development(run, through):
    if type(through) is not int or not 1 <= through <= 3:
        raise ValueError("Invalid completed development cutoff")
    run = Path(run).resolve()
    seen = {}
    observations = {}
    selected = None
    latest_repairs = []
    for generation in range(1, through + 1):
        stage = run / f"g{generation}"
        feedback = read(stage / "DEVELOPMENT_FEEDBACK.json")
        authorization = read(stage / "LEARNER_AUTH.json")
        verify_authorization_digest(authorization)
        settlements = {
            entry["attempt_id"]: entry
            for line in (stage / "budget" / "attempts.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip() and (entry := parse_json_strict(line)).get("kind") == "settle"
            and "-eval-" in entry["attempt_id"]
        }
        if feedback["generation"] != generation or feedback.get("held_out_or_verification_excluded") is not True:
            raise ValueError("Expected a complete development-only packet")
        decision = feedback["h2_decision"]
        if decision["action"] == "LOCK":
            selected = decision["candidate_id"]
        latest_repairs = []
        for candidate in feedback["candidate_slots"]:
            if candidate["admission"] not in ("admitted", "repaired_admitted"):
                continue
            cid = candidate["candidate_id"]
            slot = candidate["slot"]
            if slot not in REQUIRED_SLOTS or cid != f"gen{generation}_{slot}":
                raise ValueError("Development candidate identity disagrees with the slot")
            cfg = authorization["candidate_configs"][cid]
            spec = parse_modular_spec(candidate["reward_spec"])
            digest = spec.content_digest()
            if candidate["spec_digest"] != digest or authorization["modular_by_candidate"][cid]["spec_sha256"] != digest:
                raise ValueError("Development reward identity mismatch")
            seen[digest] = spec.to_dict()
            for look in candidate["development_looks"]:
                age = int(look["age"])
                paths = list((stage/"receipts").glob(f"*-eval-*-{cid}-{age}.json"))
                if len(paths) != 1:
                    raise ValueError("Provenance-bound development receipt missing or ambiguous")
                receipt = read(paths[0])
                sealed_hash = file_sha256(paths[0])
                settlement = settlements.get(receipt["attempt_id"], {})
                if (receipt["kind"] != "development" or receipt["authorization_sha256"] != authorization["authorization_sha256"]
                        or receipt["candidate_id"] != cid or receipt["train_age"] != age
                        or receipt["reward_spec_sha256"] != digest
                        or receipt["executable_sha256"] != modular_reward_identity(spec)["composer_sha256"]
                        or settlement.get("status") != "complete"
                        or settlement.get("receipt_sha256") != sealed_hash
                        or receipt["scenario_panel_id"] != cfg["scenario"]["development_panel_id"]):
                    raise ValueError("Receipt is outside its bound development frontier")
                rows = receipt["rows"]
                stats = risk_lookup(rows)
                if (len(rows) != receipt["episodes"] or len(rows) != look["episode_count"]
                        or stats["clean"] != look["clean_success"] or stats["unsafe"] != look["unsafe_episodes"]):
                    raise ValueError("Development counts disagree with the original packet")
                evidence_id = f"{cid}@{age}"
                observations[evidence_id] = {
                    "source_role":"development", "candidate_id":cid, "generation":generation, "age":age,
                    "spec_digest":digest, "lineage":candidate["lineage"], "metrics":stats,
                    "receipt_sha256":sealed_hash, "resource_consumption":{
                        k:look.get(k) for k in ("training_charged", "development_steps_physical",
                                                "development_steps_charged", "reconstruction_charged")},
                    "reward_component_diagnostics_available":look.get("reward_component_diagnostics") is not None,
                }
                if age == 50_000:
                    latest_repairs.append(evidence_id)
    repair = max(latest_repairs, key=lambda e:(observations[e]["metrics"]["unsafe"],
                                             -observations[e]["metrics"]["clean"],e), default=None)
    exploit = max((key for key,v in observations.items() if v["candidate_id"]==selected),
                  key=lambda key:observations[key]["age"], default=None)
    return {"through":through, "specs":seen, "observations":observations,
            "parents":{"exploitation":exploit, "repair":repair, "exploration":None}}


@dataclass(frozen=True)
class WitnessPanel:
    """Trusted offline witness only. Set fixture explicitly for synthetic tests."""
    scope: str
    witness_id: str
    rows: tuple

    def shaping(self, spec):
        if self.scope not in ("development", "synthetic_fixture") or not self.witness_id:
            raise ValueError("Only development or explicitly synthetic witness panels are accepted")
        values=[]
        for pre, action, post, events in self.rows:
            reward, terms=compose_modular_reward(pre, action, post, events, spec=spec)
            dense=reward-terms["fixed_task"]
            if events.unsafe_event or events.success:
                if dense != 0:
                    raise ValueError("Protected event shaping changed")
            else:
                values.append(dense)
        return np.asarray(values)


def similarity(panel, child, prior):
    if panel is None:
        return "UNAVAILABLE_NO_DEVELOPMENT_TRANSITIONS"
    a, b = panel.shaping(child), panel.shaping(prior)
    if len(a) < 20:
        return "INSUFFICIENT_UNPROTECTED_SUPPORT"
    delta=np.abs(a-b)
    return "NEAR_DUPLICATE" if np.quantile(delta,.95) <= .01 and np.mean(delta <= .01) >= .95 else "DISTINCT_ON_WITNESS"


def prompt_for(generation, memory):
    if generation != memory["through"]+1 or generation not in (2,3):
        raise ValueError("Requested next prompt does not follow its development cutoff")
    slim={}
    for key, row in memory["observations"].items():
        if row["source_role"] != "development":
            raise ValueError("Non-development value in evolutionary memory")
        m=row["metrics"]
        slim[key]=[row["spec_digest"][:12],m["n"],m["clean"],m["unsafe"],m["collision"],m["overlap"],
                   m["timeout"],m["discomfort_steps"],m["median_progress"],m["median_clearance_m"],
                   row["resource_consumption"]["training_charged"],row["resource_consumption"]["development_steps_charged"]]
    parents={}
    for role,evidence_id in memory["parents"].items():
        if evidence_id:
            row=memory["observations"][evidence_id]
            parents[role]={"evidence_id":evidence_id,"spec_digest":row["spec_digest"],
                           "focused_development_diagnosis":{k:v for k,v in row["metrics"].items() if k!="unsafe_cases"}}
        else:
            parents[role]=None
    repair=parents["repair"]
    if repair:
        repair["testable_hypothesis_prompt"]=(
            "Unsafe early stops with low progress are observed. Test ONE clearance activation or goal/progress tradeoff "
            "change. Term contributions, stalling and oscillation are unknown. Treat the mechanism as a hypothesis."
        )
    packet={"generation":generation,"development_cutoff":memory["through"],"roles":ROLES,"parents":parents,
            "pool":memory["specs"],"unavailable":MISSING,
            "curve_columns":["spec_digest_prefix","n","clean","unsafe","collision","overlap","timeout","discomfort",
                             "median_progress","median_clearance_m","train_charged","development_charged"],
            "curves":slim,
            "protected_events":protected_event_contract(),"h4_schema":h4_json_schema(),
            "component_bounds":{key:active_component_registry()["registry"][key] for key in ("param_bounds","weight_max")}}
    instructions=(
        generation_prompt_packet()["exact_prompt"]+"\n"
        "Return the research wrapper described below for exactly slot_0, slot_1 and slot_2. "
        "Slot_0 exploits the referenced successful development parent with a bounded edit. "
        "Slot_1 repairs the referenced failed development parent with one component edit and a testable safety hypothesis. "
        "Slot_2 explores a component signature absent from the cumulative pool and cites at least one development look. "
        "Use full parent digest and exact evidence IDs. Keep fixed task and protected event semantics. "
        "Do not reproduce any known spec. Output action abstain and a reason if you cannot justify a change. "
        "Never infer a causal reward-component mechanism from episode summaries. "
        "Per proposal fields are role, action='propose', parent_digest (null for exploration), evidence_ids, "
        "hypothesis={metric,direction}, reward_spec (canonical H4). For abstention use role, action='abstain', reason. "
        "The review computes structural changes itself. Do not write executable Python.\n"
    )
    return instructions+canonical(packet)


def validate_proposals(memory, payload, *, panel=None, replication_permissions=None):
    if isinstance(payload,str):
        payload=parse_json_strict(payload)
    if not isinstance(payload,dict) or set(payload)!=set(REQUIRED_SLOTS):
        raise ValueError("Exactly three wrapper slots required")
    admitted={}
    known={d:parse_modular_spec(p) for d,p in memory["specs"].items()}
    replication_permissions=replication_permissions or {}
    for slot, role in ROLES.items():
        proposal=payload[slot]
        if not isinstance(proposal,dict) or proposal.get("role")!=role:
            admitted[slot]={"status":"REJECT_ROLE"}
            continue
        action=proposal.get("action")
        if action=="abstain":
            reason=proposal.get("reason")
            valid_reason=(set(proposal)=={"role","action","reason"} and isinstance(reason,str)
                          and 1 <= len(reason.strip()) <= 300)
            admitted[slot]={"status":"ABSTAINED","reason":reason} if valid_reason else {"status":"REJECT_REASON"}
            continue
        keys={"role","action","parent_digest","evidence_ids","hypothesis","reward_spec"}
        if action not in ("propose","replicate") or set(proposal)!=keys:
            admitted[slot]={"status":"REJECT_WRAPPER"}
            continue
        ids=proposal["evidence_ids"]
        if (not isinstance(ids,list) or not ids or not all(isinstance(e,str) and e in memory["observations"]
                and memory["observations"][e]["source_role"]=="development"
                and memory["observations"][e]["generation"]<=memory["through"] for e in ids)):
            admitted[slot]={"status":"REJECT_EVIDENCE"}
            continue
        expected=memory["parents"][role]
        parent=memory["observations"][expected]["spec_digest"] if expected is not None else None
        if (role!="exploration" and (expected is None or expected not in ids)) or proposal["parent_digest"]!=parent:
            admitted[slot]={"status":"REJECT_LINEAGE"}
            continue
        hypothesis=proposal["hypothesis"]
        if (not isinstance(hypothesis,dict) or set(hypothesis)!={"metric","direction"}
                or not isinstance(hypothesis["metric"],str) or hypothesis["metric"] not in OUTCOMES
                or OUTCOMES[hypothesis["metric"]]!=hypothesis["direction"]
                or (role=="repair" and hypothesis["metric"]!="unsafe_episodes")):
            admitted[slot]={"status":"REJECT_HYPOTHESIS"}
            continue
        gate=admit_three_slot_generation({slot:proposal["reward_spec"]})
        h4_slot=next(row for row in gate.slots if row.slot==slot)
        if h4_slot.status!="admitted":
            admitted[slot]={"status":"REJECT_H4","reason":h4_slot.reason}
            continue
        spec=parse_modular_spec(proposal["reward_spec"])
        digest=spec.content_digest()
        edits=reward_diff(known[parent] if parent else None, spec)
        if any(info.get("spec_digest")==digest for info in admitted.values() if info.get("status","").startswith("ACCEPT")):
            admitted[slot]={"status":"REJECT_DUPLICATE_SIBLING","spec_digest":digest}
            continue
        if action=="replicate":
            allowed=replication_permissions.get(slot)
            if role!="exploitation" or digest!=parent or allowed!=digest:
                admitted[slot]={"status":"REJECT_REPLICATION_NOT_PRESPECIFIED"}
                continue
            admitted[slot]={"status":"ACCEPT_INTENTIONAL_REPLICATION","spec_digest":digest,
                            "parent_digest":parent,"changes":[],"evidence_ids":ids}
            continue
        if digest in known or (parent and not edits):
            admitted[slot]={"status":"REJECT_EXACT_OR_COSMETIC_DUPLICATE","spec_digest":digest}
            continue
        if role=="exploitation" and len(edits)>2:
            admitted[slot]={"status":"REJECT_EXPLOITATION_EDIT_BUDGET"}
            continue
        if role=="repair" and len(edits)!=1:
            admitted[slot]={"status":"REJECT_REPAIR_NOT_SINGLE_COMPONENT"}
            continue
        if role=="exploration" and any(set(components(spec))==set(components(old)) for old in known.values()):
            admitted[slot]={"status":"REJECT_EXPLORATION_SIGNATURE_REPEATED"}
            continue
        comparators=dict(known)
        comparators.update({info["spec_digest"]:parse_modular_spec(info["reward_spec"])
                            for info in admitted.values() if info.get("status")=="ACCEPT_PROTOTYPE"
                            and info.get("reward_spec")})
        signatures={d:similarity(panel,spec,old) for d,old in comparators.items()}
        if "NEAR_DUPLICATE" in signatures.values():
            admitted[slot]={"status":"REJECT_FUNCTIONAL_NEAR_DUPLICATE","functional_comparisons":signatures}
            continue
        admitted[slot]={"status":"ACCEPT_PROTOTYPE","spec_digest":digest,"parent_digest":parent,
                        "changes":edits,"evidence_ids":ids,"functional_comparisons":signatures,
                        "reward_spec":spec.to_dict()}
    return admitted
