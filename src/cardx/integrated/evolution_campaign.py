"""Bridge the versioned Evolution V2 contract to qualified campaign boundaries."""
from hashlib import sha256
from statistics import median

from cardx.environment_profile import H15, environment_contract, h15_configuration
from cardx.evolution_memory import COMPACT_CONTRACT, REJECTION_CODES, build_memory, request_body
from cardx.evolution_v2 import VERSION, canonical, validate
from cardx.h4.contracts import parse_modular_spec
from cardx.h5.contracts import H5Error


def provider_cleared(evidence, runtime_binding):
    if not isinstance(evidence, dict):
        return False
    expected = {"REAL_PROVIDER_EVOLUTION_V2_COMPATIBILITY": {"verdict": "PASS"},
                "H15_INTEGRATION_READINESS": {"verdict": "GO_FOR_H15_INTEGRATION"},
                "H15_PROMPT_FORMAT": {"memory_format": COMPACT_CONTRACT,
                                      "runtime_source_sha256": runtime_binding["runtime_source_sha256"]}}
    return all(isinstance(evidence.get(key), dict) and
               all(evidence[key].get(field) == value for field, value in fields.items())
               for key, fields in expected.items())


def evolutionary_request(generation, memory, profile):
    if profile != H15:
        raise H5Error("Integrated Evolution V2 requires the sealed H15 environment")
    cfg = h15_configuration()
    context = {"profile": profile, "contract": environment_contract(profile), "human_count": cfg["human_count"],
               "sensor_range_m": cfg["robot_sensing_range_m"],
               "observation_width": cfg["observation"]["width"], "action_width": cfg["action_width"]}
    return request_body(memory, environment=context, generation=generation, compact=True)


def candidate_boundary(generation, enabled, memory, envelope):
    if not enabled or generation == 1:
        return envelope, None
    result = validate(memory, envelope)
    return result["h4_input"], result


def append_development(generation, prefix, admission, envelope, evolution, traces, prior, *, episodes):
    """Project only the development observations already accepted by the receipt-bound driver."""
    prior_looks, prior_proposals = prior
    for row in admission["admission"]["slots"]:
        slot = row["slot"]
        candidate = f"{prefix}_{slot}"
        record = {"source_role": "development", "generation": generation, "candidate_id": candidate,
                  "lineage": f"L_{candidate}"}
        proposed = envelope.get(slot)
        if slot in admission["sealed"]:
            raw_spec = proposed if evolution is None else proposed["reward_spec"]
            spec = parse_modular_spec(raw_spec, allow_parent_metadata=False)
            if spec.content_digest() != admission["sealed"][slot]["spec_digest"]:
                raise H5Error("Evolution projection disagrees with H4 admission")
            record.update(status="admitted", reward_spec=spec.to_dict(), spec_digest=spec.content_digest())
            if evolution is not None:
                record["hypothesis"] = proposed["hypothesis"]
                if proposed.get("parent_digest"):
                    record.update(parent_digest=proposed["parent_digest"],
                                  edits=evolution["slots"][slot]["analysis"]["operations"])
        else:
            disposition = (evolution or {}).get("slots", {}).get(slot, {})
            abstained = disposition.get("status") == "ABSTAINED"
            reason = disposition.get("reason")
            record.update(status="abstained" if abstained else "rejected",
                          reason_code=("ABSTAINED" if abstained else reason if reason in REJECTION_CODES else "H4_REJECTED"),
                          proposal_digest=sha256(canonical(proposed).encode()).hexdigest())
            if disposition.get("h4_valid"):
                spec = parse_modular_spec(proposed["reward_spec"], allow_parent_metadata=False)
                record.update(reward_spec=spec.to_dict(), spec_digest=spec.content_digest())
        prior_proposals.append(record)
        if record["status"] != "admitted":
            continue
        charges = 0
        for event in traces:
            if event["event"] != "train_eval" or event["candidate_id"] != candidate:
                continue
            packet = event.get("development_rows")
            if not isinstance(packet, list) or len(packet) != episodes:
                raise H5Error("Evolution V2 requires settled development episode rows")
            clean = sum(bool(episode["clean_success"]) for episode in packet)
            unsafe = sum(bool(episode["unsafe_episode"]) for episode in packet)
            if (clean, unsafe) != (event["clean"], event["unsafe"]):
                raise H5Error("Evolution development counts disagree with driver receipt")
            charges += event["training_charged"]
            look = {
                "source_role": "development", "generation": generation, "candidate_id": candidate,
                "spec_digest": record["spec_digest"], "age": event["target"], "episode_count": len(packet),
                "clean_success": clean, "unsafe_episodes": unsafe, "training_charged": charges,
                "timeout_episodes": sum(bool(r["timeout"]) for r in packet),
                "collision_episodes": sum(bool(r["native_collision"]) for r in packet),
                "geometric_unsafe_episodes": sum(bool(r["geometric_unsafe"]) for r in packet),
                "discomfort_steps": sum(r["discomfort_steps"] for r in packet),
                "median_progress": median(r["normalized_goal_progress"] for r in packet),
                "median_clearance_m": median(r["minimum_clearance_m"] for r in packet),
                "median_episode_steps": median(r["steps"] for r in packet),
            }
            telemetry = [r.get("development_telemetry") for r in packet]
            if all(t is not None for t in telemetry):
                look["stall_episodes"] = sum(t["stall_runs"] > 0 for t in telemetry)
                look["stall_seconds"] = sum(t["stall_seconds"] for t in telemetry)
                counts, means = {}, {}
                total_rows = sum(r["steps"] for r in packet)
                for name in sorted(telemetry[0]["activation_count"]):
                    counts[name] = sum(t["activation_count"][name] for t in telemetry)
                    means[name] = sum(t["weighted_sum"][name] for t in telemetry) / total_rows
                look["reward_diagnostics"] = {"activation_count": counts, "mean_weighted_contribution": means}
            prior_looks.append(look)
    focus = [r for r in prior_looks if r["generation"] == generation]
    key = lambda r: f"{r['candidate_id']}@{r['age']}"
    exploit = max((r for r in focus if r["clean_success"] > 0), default=None,
                  key=lambda r: (r["clean_success"] / r["episode_count"], -r["unsafe_episodes"], r["age"], key(r)))
    repair = max((r for r in focus if r["unsafe_episodes"] > 0), default=None,
                 key=lambda r: (r["unsafe_episodes"] / r["episode_count"], -r["clean_success"], -r["age"], key(r)))
    return build_memory(through=generation, looks=prior_looks, proposals=prior_proposals,
                        parent_evidence={"exploitation": key(exploit) if exploit else None,
                                         "repair": key(repair) if repair else None})
