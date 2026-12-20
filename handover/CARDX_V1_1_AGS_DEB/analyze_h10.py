"""Read-only replay of archived H10 development and training facts."""
import argparse
import csv
from collections import Counter
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import numpy as np

from cardx.event_reward import events_from_archive_row
from cardx.experience.bank import ExperienceBank, _content_fingerprint
from cardx.experience.relabel import RelabelCache, h4_modular_reward_spec
from cardx.files import file_sha256
from cardx.h4.composer import compose_modular_reward
from cardx.h4.contracts import parse_modular_spec
from cardx.integrated.adaptive_stopping import StoppingThresholds, decide
from cardx.integrated.dynamic_bank import _sample, _strata
from cardx.resources import memory_bytes
from cardx.transitions import iter_shards, load_manifest, read_json, write_json

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("historical_repo", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
root = args.historical_repo.resolve()
run = root / "runs/xai_three_generation_v1"
csv_path = root / "handover/CARDX_REAL_LLM_THREE_GENERATION_PILOT/CANDIDATE_DEVELOPMENT_COMPARISON.csv"
with csv_path.open(encoding="utf-8-sig", newline="") as stream:
    looks = [{
        "source_role": "development", "generation": int(row["generation"]), "candidate_id": row["candidate"],
        "age": int(row["age"]), "episode_count": int(row["episodes"]), "clean_success": int(row["clean"]),
        "unsafe_episodes": int(row["unsafe"]), "receipt": row["receipt"],
    } for row in csv.DictReader(stream)]
policy = StoppingThresholds()
sensitivity = {}
for label, setting in {
    "default": policy,
    "higher_clean_floor": replace(policy, min_clean_lower=0.90),
    "tighter_unsafe_bound": replace(policy, max_unsafe_upper=0.10),
    "less_strict_clean_floor": replace(policy, min_clean_lower=0.70),
}.items():
    history = []
    for g in range(1, 4):
        rows = [r for r in looks if r["generation"] <= g]
        active = sorted({r["candidate_id"] for r in rows if r["generation"] == g})
        decision = decide(g, rows, active, {"can_dispatch": g < 3}, setting)
        history.append({k: decision[k] for k in ("generation", "reason", "decision_digest")})
        if decision["state"] == "TERMINAL":
            break
    sensitivity[label] = history
training = [read_json(run / f"g{g}/ACTUAL_RESOURCES.json")["charged"]["train_probe"] for g in range(1, 4)]
stop = sensitivity["default"][-1]["generation"]
provider = [{key: receipt[key] for key in ("input_tokens", "output_tokens", "cost_in_usd_ticks")}
            for receipt in (read_json(run / f"g{g}/provider_receipt.json") for g in range(1, 4))]

sources = {"native_basis": root / "runs/rq2/scout/attempt-fresh-postfrq/transitions"}
sources.update({f"gen1_slot_{i}": run / f"g1/candidates/gen1_slot_{i}/transitions" for i in range(3)})
paths = {label: load_manifest(path) for label, path in sources.items()}
source_records = {
    label: {"manifest_sha256": file_sha256(sources[label] / "manifest.json"), "rows": head["step"],
            "shard_bytes": sum((sources[label] / s["file"]).stat().st_size for s in manifest["shards"] if s["active"])}
    for label, (manifest, head) in paths.items()
}
spec = parse_modular_spec({"schema_version": "h4_modular_v1", "components": [
    {"component": "clearance_normalized@1", "params": {"margin_m": 0.3}, "weight": 0.2},
]})
relabel_spec = h4_modular_reward_spec(spec.canonical_bytes().decode(), reward_id="offline_h10")
results = {}
for anchor in (25, 50, 75, 100):
    start = perf_counter()
    rng = np.random.default_rng(2)
    per_source = (100 - anchor) * 300_000 // 300
    quotas = {label: min(per_source, v["rows"]) for label, v in source_records.items() if label != "native_basis"}
    quotas = {"native_basis": 300_000 - sum(quotas.values()), **quotas}
    buckets = np.zeros(12, dtype=int)
    fingerprints = set()
    totals = Counter()
    parity_count = 0
    peak_error = 0.
    estimate = 0.
    for source, quota in quotas.items():
        path = sources[source]
        estimate += source_records[source]["shard_bytes"] * quota / source_records[source]["rows"]
        if not quota:
            continue
        selected, mix = _sample(path, quota, rng)
        buckets += mix
        checked_source = False
        for shard, batch in iter_shards(path):
            begin, end = selected.searchsorted([shard["first"], shard["last"] + 1])
            if begin == end:
                continue
            idx = selected[begin:end] - shard["first"]
            data = {key: value[idx] for key, value in batch.items()}
            for i in range(len(idx)):
                fingerprints.add(_content_fingerprint(
                    data["pre_obs"][i], data["action"][i], data["next_obs"][i],
                    data["terminated"][i], data["truncated"][i], data["timeout"][i]))
            for k in ("success", "sim_collision", "geometric_overlap", "timeout", "terminated", "truncated"):
                totals[k] += int(data[k].sum())
            if not checked_source:
                n = min(len(idx), 48)
                if n != 48:
                    continue
                bank = ExperienceBank.from_arrays(
                    bank_id="h10-analysis", replicate_id="offline", partition="training", env_contract="h10-offline",
                    pre_obs=data["pre_obs"][:n], next_obs=data["next_obs"][:n], actions=data["action"][:n],
                    **{k: data[k][:n] for k in ("terminated", "truncated", "timeout", "success", "sim_collision",
                                               "geometric_overlap", "minimum_clearance")},
                )
                actual = RelabelCache(relabel_spec).label_batch(bank, np.arange(n))
                expected = np.array([compose_modular_reward(
                    bank.pre_obs[i], bank.actions[i], bank.next_obs[i], events_from_archive_row(**bank.canonical_events(i)), spec=spec,
                )[0] for i in range(n)], dtype=np.float32)
                peak_error = max(peak_error, float(np.max(np.abs(actual - expected))))
                parity_count += n
                checked_source = True
    draws = np.random.default_rng(42).integers(0, 300_000, size=100_000)
    boundaries = np.cumsum([0, *quotas.values()])
    replay = {source: int(len(np.unique(draws[(draws >= left) & (draws < right)])))
              for source, left, right in zip(quotas, boundaries[:-1], boundaries[1:])}
    results[str(anchor)] = {
        "source_counts": quotas, "event_stage_counts": buckets.tolist(), "overlapping_event_counts": dict(totals),
        "repeated_factual_fingerprints": 300_000 - len(fingerprints), "duplicate_source_step_identities": 0,
        "estimated_archive_bytes": round(estimate), "analysis_seconds": round(perf_counter() - start, 3),
        "unique_rows_in_100k_uniform_draws": replay, "parity_rows": parity_count, "parity_max_abs_error": peak_error,
    }
write_json(args.output, {
    "development_csv_sha256": file_sha256(csv_path), "historical_training_charged": training,
    "default_stop_generation": stop, "hypothetical_training_avoided": sum(training[stop:]),
    "historical_provider_usage": provider, "sensitivity": sensitivity,
    "archive_sources": source_records, "composition": results, "process_peak_working_set_bytes": memory_bytes()[2],
})
