"""Read-only preflight and reporting for the future H15 Evolution V2 campaign."""
import argparse
import json
from pathlib import Path
import shutil

from cardx.environment_profile import H15, environment_contract
from cardx.files import file_sha256
from cardx.integrated.live_driver import campaign_runtime_binding
from cardx.integrated.campaign_ledger import summarize_worker_journal
from cardx.integrated.evolution_campaign import provider_cleared
from cardx.integrated.xai_campaign import active_foreign_workers, campaign_totals, seed_registry
from cardx.integrated.xai_generation import request_body, prompt_text, byte_token_upper_bound, MAX_INPUT
from cardx.resources import memory_bytes
from cardx.transitions import read_json


def capacity_cleared(receipt):
    phases = receipt.get("phase_memory")
    return (receipt.get("scope") == "synthetic_production_capacity_no_simulator_no_sac_training"
            and receipt.get("completed") is True
            and receipt.get("online_replay_capacity") == 1_000_000
            and receipt.get("online_replay_bytes") == 948_000_000
            and receipt.get("synthetic_donor_rows") == 300_000
            and receipt.get("synthetic_donor_observation_action_bytes") == 280_800_000
            and isinstance(phases, dict) and set(phases) == {"allocation", "publication", "restoration"}
            and receipt.get("minimum_available_host_bytes", 0) >= 4 << 30
            and 0 < receipt.get("peak_working_set_bytes", 0) < 8 << 30
            and receipt.get("disk_free_bytes_after", 0) >= 70 << 30)


def preflight(root, qualification, capacity):
    if root.exists():
        raise ValueError("Fresh production root must not exist")
    target = next(path for path in root.parents if path.exists())
    available = memory_bytes()[0]
    bound = byte_token_upper_bound(prompt_text(request_body(1, None, environment_profile=H15)))
    free = shutil.disk_usage(target).free
    binding = campaign_runtime_binding()
    ready_evidence = qualification and qualification.is_file() and provider_cleared(read_json(qualification), binding)
    ready_memory = capacity and capacity.is_file() and capacity_cleared(read_json(capacity))
    assertions = {"provider_qualification_pass": bool(ready_evidence), "production_capacity_pass": bool(ready_memory),
                  "ram_pass": (available or 0) >= 4 << 30,
                  "disk_pass": free >= 70 << 30, "gen1_input_guard_pass": bound <= MAX_INPUT,
                  "worker_guard_pass": not active_foreign_workers()}
    return {"preflight_pass": all(assertions.values()), "checks": assertions, "fresh_root": str(root),
            "physical_ram_available_bytes": available, "disk_free_bytes": free, "gen1_input_guard": bound,
            "runtime_binding": binding, "environment_contract": environment_contract(H15),
            "seed_registry": seed_registry(H15), "provider_calls": 0, "execution_grant_issued": False}


def report(root):
    if not root.is_dir():
        raise FileNotFoundError(root)
    completion = root / "COMPLETE.json"
    records = {}
    for generation in range(1, 4):
        stage = root / f"g{generation}"
        authorization = stage / "LEARNER_AUTH.json"
        if authorization.is_file():
            records[str(generation)] = summarize_worker_journal(stage, read_json(authorization))
    totals = campaign_totals(root, max(map(int, records), default=0))
    for name in ("charged_training", "charged_evaluation", "reconstruction"):
        totals[f"donor_inclusive_{name}"] = totals[name] + totals.get(f"donor_{name}", 0)
    return {"root": str(root), "complete": read_json(completion) if completion.exists() else None,
            "completion_hash": file_sha256(completion) if completion.exists() else None,
            "stage_journals": records, "settled_campaign_totals": totals,
            "heartbeat": read_json(root / "HEARTBEAT.json") if (root / "HEARTBEAT.json").exists() else None,
            "safe_stop_requested": (root / "STOP").exists(),
            "unsettled_costs_need_reconciliation": not completion.exists()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("preflight", "report"))
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--provider-qualification", type=Path)
    p.add_argument("--capacity-receipt", type=Path)
    args = p.parse_args()
    result = (preflight(args.root.resolve(), args.provider_qualification, args.capacity_receipt) if args.mode == "preflight"
              else report(args.root.resolve()))
    print(json.dumps(result, indent=2))
    if args.mode == "preflight" and not result["preflight_pass"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
