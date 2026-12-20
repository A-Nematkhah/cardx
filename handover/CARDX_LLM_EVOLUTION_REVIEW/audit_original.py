"""Read-only evidence reconstruction for the original xAI campaign."""
from hashlib import sha256
import itertools
import json
from pathlib import Path
from statistics import median

import numpy as np
from cardx.auth_seal import verify_authorization_digest
from cardx.event_reward import events_from_archive_row
from cardx.files import file_sha256
from cardx.h4.composer import compose_modular_reward
from cardx.h4.integration import verify_sealed_modular_artifact
from cardx.h4.contracts import PARAM_BOUNDS, WEIGHT_MAX, parse_modular_spec
from cardx.integrated.xai_generation import encoded
from cardx.llm import SECRET_PATTERN
from cardx.transitions import iter_shards

ROOT = Path.cwd()
RUN = ROOT / "runs/xai_three_generation_v1"
OUT = Path(__file__).resolve().parent
OLD = ROOT / "handover/CARDX_REAL_LLM_THREE_GENERATION_PILOT"


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dump(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def rel(path):
    return path.relative_to(ROOT).as_posix()


def core_evidence():
    closed = load(OLD / "XAI_EVIDENCE_RECONCILIATION.json")
    grant = load(OLD / "XAI_CAMPAIGN_GRANT_LIVE.json")
    authorization = verify_authorization_digest(grant)
    assert authorization == load(RUN / "COMPLETE.json")["authorization_sha256"]
    assert authorization == closed["authorization_sha256"]
    requests, views, outcomes, shapes = [], [], [], []
    previous = None
    for g, indexed in enumerate(closed["generation_records"], 1):
        stage = RUN / f"g{g}"
        assert all(file_sha256(ROOT / item["path"]) == item["file_sha256"] for item in indexed["evidence"].values())
        req, raw, receipt, admission, feedback, child = (
            load(stage / file) for file in ("request.json", "response.json", "provider_receipt.json",
                "ADMISSION.json", "DEVELOPMENT_FEEDBACK.json", "LEARNER_AUTH.json")
        )
        request_hash = sha256(encoded(req)).hexdigest()
        assert request_hash == receipt["request_sha256"]
        assert file_sha256(stage / "response.json") == receipt["response_sha256"]
        assert receipt["authenticated_transport"] and not receipt["fixture_only"]
        assert raw["id"] == receipt["response_id"] and raw["model"] == req["model"] == receipt["model"]
        assert raw["usage"]["cost_in_usd_ticks"] == receipt["cost_in_usd_ticks"]
        assert verify_authorization_digest(child) and child["parent_campaign_sha256"] == authorization
        messages = req["messages"]
        assert [x["role"] for x in messages] == ["user"]
        prompt = messages[0]["content"]
        assert prompt == (stage / "prompt.txt").read_text(encoding="utf-8")
        prefix, payload = prompt.rsplit("\n", 1)
        assert json.loads(payload)["prior_development_feedback"] == previous
        cleaned = [dict(role=m["role"], content=SECRET_PATTERN.sub("[REDACTED]",m["content"])) for m in messages]
        requests.append({"generation":g,"request_sha256":request_hash,"system_message":None,"messages":cleaned,
                         "request_parameters":{k:v for k,v in req.items() if k != "messages"}})
        view = json.loads(raw["choices"][0]["message"]["content"])
        assert set(view)==set(admission["sealed"])
        functions = {}
        for slot, proposal in view.items():
            entry = admission["sealed"][slot]
            spec, meta = verify_sealed_modular_artifact(entry["path"], expected_identity=entry["identity"],
                                                         expected_spec_sha256=entry["spec_digest"])
            assert parse_modular_spec(proposal).content_digest() == spec.content_digest()
            cfg = child["candidate_configs"][f"gen{g}_{slot}"]
            functions[slot] = spec
            assert cfg["reward_sha256"] == meta["identity"]["composer_sha256"]
            candidate = stage / "candidates" / f"gen{g}_{slot}"
            binding = load(candidate / "h2_binding.json")
            assert binding["reward_sha256"] == cfg["reward_sha256"]
            assert binding["shared_ratio"] == 0.5
            assert binding["donor_digest"] == child["donor"]["expected_digest"]
        assert tuple(functions) == ("slot_0", "slot_1", "slot_2")
        shapes.append(functions)
        assert all(row["kind"] == "development" for path in (stage/"receipts").glob("*-eval-*.json")
                   for row in (load(path),))
        for path in sorted((stage/"receipts").glob("*-eval-*.json")):
            data=load(path)
            rows=data["rows"]
            assert sum(r["episode_clean_success"] for r in rows)==data["clean"]
            assert sum(r["unsafe_episode"] for r in rows)==data["unsafe"]
            outcomes.append({"generation":g,"candidate":data["candidate_id"],"age":data["train_age"],
                 "receipt":rel(path),"receipt_sha256":file_sha256(path),"episodes":len(rows),
                 "native_success":sum(r["native_success"] for r in rows),"clean_success":data["clean"],"unsafe":data["unsafe"],
                 "native_collision":sum(r["native_collision"] for r in rows),
                 "geometric_unsafe":sum(r["geometric_unsafe"] for r in rows),
                 "collision_and_geometric":sum(r["native_collision"] and r["geometric_unsafe"] for r in rows),
                 "timeout_flags":sum(r["timeout"] for r in rows),"discomfort_steps":sum(r["discomfort_steps"] for r in rows),
                 "median_clearance_m":median(r["minimum_clearance_m"] for r in rows),
                 "p10_clearance_m":float(np.quantile([r["minimum_clearance_m"] for r in rows],.10)),
                 "median_progress":median(r["normalized_goal_progress"] for r in rows),
                 "median_steps":median(r["steps"] for r in rows),
                 "unsafe_cases":[r["registry_scenario_id"] for r in rows if r["unsafe_episode"]]
            })
        views.append({"generation":g,"identical_instruction_prefix_sha256":sha256(prefix.encode()).hexdigest(),
                      "payload_keys_in_order":list(json.loads(payload)),
                      "utf8_bytes":len(prompt.encode()),"billed_input":receipt["input_tokens"],
                      "cached_input":raw["usage"]["prompt_tokens_details"]["cached_tokens"],
                      "output":receipt["output_tokens"],"finish_reason":raw["choices"][0]["finish_reason"],
                      "raw_slot_format_digest":sha256(raw["choices"][0]["message"]["content"].encode()).hexdigest(),
                      "canonical_slots":{k:v.content_digest() for k,v in functions.items()},
                      "full_feedback_matches_previous":g>1,
                      "shared_donor":child["donor"]["expected_digest"],
                      "scenarios":{
                       c:{key: cfg["scenario"].get(key) for key in ("network_seed","learner_seed","train_env_seed","validation_seed","verification_seed")}
                       for c,cfg in child["candidate_configs"].items()},
                      "verdict":indexed["verification"]})
        resources = feedback["resource_consumption"]
        looks = [look for slot in feedback["candidate_slots"] for look in slot["development_looks"]]
        views[-1]["verification_resource_metadata_in_feedback"] = {
            "reservation_ids": [key for key in resources["reserved"] if "-verify-" in key],
            "charged_steps_in_mixed_bucket": resources["charged"]["development"] -
                sum(look["development_steps_charged"] for look in looks),
            "physical_steps_in_mixed_bucket": resources["physical_lower"]["development"] -
                sum(look["development_steps_physical"] for look in looks),
            "verification_scores_in_feedback": False,
        }
        previous=feedback
    assert len({v["identical_instruction_prefix_sha256"] for v in views})==1
    assert all(v["canonical_slots"]==views[0]["canonical_slots"] for v in views)
    assert len(outcomes)==18
    dump("ACTUAL_SANITIZED_MESSAGES.json", requests)
    dump("PROMPT_AND_IDENTITY_EVIDENCE.json", views)
    dump("DEVELOPMENT_TELEMETRY.json", outcomes)
    return shapes[0]


def structural_and_functional(specs):
    features={slot:{c.component:c for c in spec.components} for slot,spec in specs.items()}
    supports=[]
    for generation in range(1,4):
        for slot in specs:
            root=RUN/f"g{generation}"/"candidates"/f"gen{generation}_{slot}"/"transitions"
            labels=[]
            activation={slot_id:{term:0 for term in features[slot_id]} for slot_id in specs}
            term_sums={slot_id:{term:0. for term in features[slot_id]} for slot_id in specs}
            count=0
            protected=0
            for shard,batch in iter_shards(root):
                if shard["first"] > 50_000:
                    break
                idx = np.flatnonzero((batch["training_step"] - 1) % 97 == 0)
                for j in idx:
                    events=events_from_archive_row(success=batch["success"][j],native_collision=batch["sim_collision"][j],
                        geometric_overlap=batch["geometric_overlap"][j],timeout=batch["timeout"][j],
                        terminated=batch["terminated"][j],truncated=batch["truncated"][j],
                        minimum_clearance=batch["minimum_clearance"][j])
                    row=[]
                    for spec_slot,spec in specs.items():
                        value, terms=compose_modular_reward(batch["pre_obs"][j],batch["action"][j],batch["next_obs"][j],events,spec=spec)
                        row.append(value - terms["fixed_task"])
                        if not (events.unsafe_event or events.success):
                            for term in activation[spec_slot]:
                                val=terms[f"w::{term}"]
                                activation[spec_slot][term]+=int(abs(val)>1e-8)
                                term_sums[spec_slot][term]+=val
                    if events.unsafe_event or events.success:
                        assert all(x==0 for x in row)
                        protected+=1
                    else:
                        labels.append(row)
                    count+=1
            supports.append({"generation":generation,"source_slot":slot,"archive":rel(root),
                "rows":count,"protected":protected,"activation_unprotected":activation,
                "weighted_term_means":{k:{t:v/len(labels) for t,v in values.items()} for k,values in term_sums.items()},
                "shaping":labels})
    result=[]
    for a,b in itertools.combinations(specs,2):
        terms_a,terms_b=features[a],features[b]
        common=terms_a.keys() & terms_b.keys()
        norm=[]
        for term in sorted(common):
            norm.append({"component":term,"parameter":"weight",
                 "normalized_absolute_delta":abs(terms_a[term].weight-terms_b[term].weight)/WEIGHT_MAX[term]})
            for k,(lo,hi) in PARAM_BOUNDS.get(term,{}).items():
                norm.append({"component":term,"parameter":k,
                 "normalized_absolute_delta":abs(terms_a[term].params[k]-terms_b[term].params[k])/(hi-lo)})
        x,y=list(specs).index(a),list(specs).index(b)
        matrix=[]
        for support in supports:
            values=np.array(support["shaping"])
            d=np.abs(values[:,x]-values[:,y])
            matrix.append({"generation":support["generation"],"source_slot":support["source_slot"],
                           "p95_abs":float(np.quantile(d,.95)),"mean_abs":float(d.mean()),
                           "close_fraction":float(np.isclose(values[:,x],values[:,y],atol=1e-8,rtol=1e-5).mean())})
        result.append({"slots":[a,b],"component_jaccard":len(common)/len(terms_a.keys()|terms_b.keys()),
                        "shared_term_parameter_distances":norm,"training_only_functional_results":matrix})
    dump("DIVERSITY_EVIDENCE.json",{"status":"DEVELOPMENT_TRANSITION_WITNESSES_UNAVAILABLE",
         "surrogate_partition":"training","sample":"every 97th active row through 50k on each of nine candidate archives",
         "common_factual_support": "both compared composers receive the same row",
         "supports":[{k:v for k,v in support.items() if k!="shaping"} for support in supports],
         "cross_slot_pairs":result})


def freeze_archive():
    # Fingerprint the entire sealed run, including retained checkpoint and transition
    # bytes. Independent verification is only preserved, never read as feedback.
    paths=sorted(p for p in RUN.rglob("*") if p.is_file())
    sidecars=[OLD/name for name in ("XAI_CAMPAIGN_GRANT_LIVE.json","XAI_FULL_REGRESSION.txt",
        "XAI_CAMPAIGN_COMPLETION.json","XAI_EVIDENCE_RECONCILIATION.json")]
    sidecars.extend(RUN.parent/sub/"journal.jsonl" for sub in (".xai-campaign-requests",".xai-campaign-launches")
                    if (RUN.parent/sub/"journal.jsonl").is_file())
    dump("ORIGINAL_ARTIFACT_FINGERPRINTS.json",{
         "runtime_source_commit":"924a6356554e9d9fcd98fc92a7b1cffcb01f8a82",
         "run":"runs/xai_three_generation_v1","files":{rel(p):{"bytes":p.stat().st_size,"sha256":file_sha256(p)}
                                                     for p in paths+sidecars}})


if __name__ == "__main__":
    structural_and_functional(core_evidence())
    freeze_archive()
