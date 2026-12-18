"""Reproduce the H5 integration review from local archived worker receipts."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import zipfile

from cardx.files import file_sha256
from cardx.h4.integration import verify_sealed_modular_artifact
from cardx.h5.decision import decide_refinement
from cardx.h5.retrospective import run_retrospective
from cardx.integrated.campaign_ledger import summarize_worker_journal
from cardx.integrated.external_llm_interface import load_json_strict
from cardx.integrated.h5_evaluation import historical_feedback, read_development_evaluation
from cardx.transitions import write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[3]
    h = repo / "handover"
    prior = h / "CARDX_H5_FINAL_ENGINEERING_QUALIFICATION"
    baseline = load_json_strict(h / "CARDX_V1_STABILIZATION_FINAL/qualification/INTEGRATED_LIVE_SMOKE_RECEIPT.json")
    forced = load_json_strict(prior / "LIVE_SMOKE_RECEIPT.json")
    prior_hashes = load_json_strict(prior / "SHA256_MANIFEST.json")
    result = {"source_receipts": [], "paired_gate_decisions": [], "new_simulator_interactions": 0}
    for label, scope, auth_file, journal_digest in (
        ("stabilization", baseline, "authorized.json", baseline["journal_sha256"]),
        ("forced_child_frontier", forced, "authorization.json", prior_hashes["live_evidence/attempts.jsonl"]),
    ):
        root = repo / scope["run_root" if label == "stabilization" else "root"]
        auth = load_json_strict(root.parent / auth_file)
        if (file_sha256(root / "budget/attempts.jsonl") != journal_digest
                or auth["authorization_sha256"] != scope["authorization_sha256"]):
            raise ValueError(f"{label} source differs from the archived qualification")
        journal = summarize_worker_journal(root, auth)
        records = [
            read_development_evaluation(root, auth, attempt)
            for attempt in journal["settled_dispatch_order"] if "-eval-" in attempt
        ]
        if label == "forced_child_frontier" and (
            len(records) != 1
            or records[0]["evaluation_receipt_sha256"] != forced["evaluation_receipt_file_sha256"]
        ):
            raise ValueError("forced frontier receipt differs from the qualification")
        pairs = {}
        for record in records:
            candidate = record["candidate_id"]
            pairs.setdefault(candidate, []).append(record)
            result["source_receipts"].append({
                "source": label, **{k: record[k] for k in ("attempt_id", "candidate_id", "train_age",
                    "checkpoint_digest", "evaluation_receipt_sha256", "executable_sha256", "reward_spec_sha256")},
                "actual_cases": len(record["episodes"]),
                "clean": sum(row["clean_success"] for row in record["episodes"]),
                "unsafe": sum(row["unsafe_episode"] for row in record["episodes"]),
                "timeout": sum(row["timeout"] for row in record["episodes"]),
            })
        for candidate, looks in pairs.items():
            if len(looks) != 2:
                continue
            left, right = [
                historical_feedback(record, review_id=f"archive_{candidate}", look_index=index)
                for index, record in enumerate(looks)
            ]
            spec, _ = verify_sealed_modular_artifact(auth["modular_by_candidate"][candidate]["artifact"])
            decision = decide_refinement(left, right, parent_spec=spec, parent_executable_sha256=left.executable_sha256)
            if decision.operational or decision.selective_add_permitted:
                raise ValueError("historical replay accidentally granted refinement authority")
            result["paired_gate_decisions"].append({
                "source": label, "candidate": candidate, "look_ages": [left.train_age, right.train_age],
                "decision": decision.to_dict(), "cutoff_basis": "journal ordinal represented in H5 date format",
            })

    h2 = h / "CARDX_H2_Final_Scientific_Closure.zip"
    h4 = h / "CARDX_H4_Deep_Research_and_Modular_Reward_Architecture.zip"
    historical_integrity = load_json_strict(prior / "HISTORICAL_INTEGRITY.json")
    for path in (h2, h4):
        if file_sha256(path) != historical_integrity[path.name]["archive_sha256"]:
            raise ValueError(f"{path.name} differs from the authenticated historical input")
    with zipfile.ZipFile(h4) as archive:
        mapping = json.loads(archive.read("ARCHIVED_REWARD_MAPPING.json"))
    reproduced = run_retrospective(h2, mapping)
    with (prior / "RETROSPECTIVE_REPRODUCTION.csv").open(newline="", encoding="utf-8") as stream:
        archived = list(csv.DictReader(stream))
    for row in archived:
        row.pop("design_decision")
        row.pop("parity")
    if [{k: str(v) for k, v in row.items()} for row in reproduced] != archived:
        raise ValueError("H5 retrospective parity changed")
    result["retrospective"] = {"windows": len(reproduced), "decisions": Counter(row["decision"] for row in reproduced)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, result)


if __name__ == "__main__":
    main()
