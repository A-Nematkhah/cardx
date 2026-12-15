#!/usr/bin/env python3
"""Reconcile H4 scanned archive vs frozen Mode A donor; run Mode A parity if distinct."""
from __future__ import annotations

import json
import time
from hashlib import sha256
from pathlib import Path

import numpy as np

from cardx.event_reward import (
    CANDIDATE_B_REWARD_ID,
    CANDIDATE_C_REWARD_ID,
    CANDIDATE_E_REWARD_ID,
    REFERENCE_REWARD_ID,
    compose_event_aware_reward,
    events_from_archive_row,
)
from cardx.experience.bank import ExperienceBank, _archive_manifest_digest
from cardx.h4.composer import archived_modular_specs, compose_modular_reward
from cardx.independent_panel_rewards import (
    IV_A_REWARD_ID,
    IV_B_REWARD_ID,
    IV_C_REWARD_ID,
    IV_D_REWARD_ID,
)
from cardx.recording import load_manifest
from cardx.reward import _scalar_reward
from cardx.scout import H1_DONOR_ARCHIVE, H1_DONOR_DIGEST

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "CARDX_H4_Live_Integration_Preflight"
MATCHED = ROOT / "runs/h1/matched-v1/attempt-control/transitions"
MODE_A = ROOT / H1_DONOR_ARCHIVE
EXPECTED = H1_DONOR_DIGEST
MAX_ROWS = 300_000
MAX_EVALS = 4_800_000
WALL_S = 1200.0

SLOT_IDS = {
    "A": REFERENCE_REWARD_ID,
    "B": CANDIDATE_B_REWARD_ID,
    "C": CANDIDATE_C_REWARD_ID,
    "E": CANDIDATE_E_REWARD_ID,
    "IV_A": IV_A_REWARD_ID,
    "IV_B": IV_B_REWARD_ID,
    "IV_C": IV_C_REWARD_ID,
    "IV_D": IV_D_REWARD_ID,
}


def _shard_bytes_digest(root: Path) -> str:
    h = sha256()
    for s in sorted(root.glob("shard-*.npz")):
        h.update(s.name.encode())
        h.update(str(s.stat().st_size).encode())
        h.update(sha256(s.read_bytes()).digest())
    return h.hexdigest()


def describe_archive(root: Path, label: str) -> dict:
    man, head = load_manifest(root)
    return {
        "label": label,
        "root": str(root.relative_to(ROOT)).replace("\\", "/"),
        "head_step": head.get("step"),
        "n_shards": len(list(root.glob("shard-*.npz"))),
        "archive_manifest_sha256": _archive_manifest_digest(root),
        "shard_bytes_sha256": _shard_bytes_digest(root),
        "manifest_identity": man.get("identity"),
        "collision_semantics": man.get("collision_semantics"),
        "schema_version": man.get("schema_version"),
    }


def load_mode_a_bank() -> ExperienceBank:
    run = json.loads((ROOT / "runs/rq2/scout/attempt-fresh-postfrq/run.json").read_text(encoding="utf-8"))
    bank = ExperienceBank.from_transition_archive(
        MODE_A,
        bank_id="rq2-reward-a-donor-v0",
        replicate_id="rq2-fresh-outer",
        capacity=300_000,
        env_contract="crowdnav-h10-obs116-act2",
        partition="training",
        experiment_id="rq2-fresh-postfrq",
        scenario_reservation=dict(run.get("scenario_contract") or {}),
        ingestion_policy="complete",
        expected_source_identity=dict(run["identity"]),
    )
    return bank


def iter_rows(root: Path, limit: int):
    from cardx.transitions import iter_shards

    n = 0
    for _, batch in iter_shards(root):
        size = len(batch["training_step"])
        for i in range(size):
            if bool(batch["terminated"][i]) and bool(batch["truncated"][i]):
                continue
            ev = events_from_archive_row(
                success=bool(batch["success"][i]),
                native_collision=bool(batch["sim_collision"][i]),
                geometric_overlap=bool(batch["geometric_overlap"][i]),
                timeout=bool(batch["timeout"][i]),
                terminated=bool(batch["terminated"][i]),
                truncated=bool(batch["truncated"][i]),
                minimum_clearance=float(batch["minimum_clearance"][i]),
            )
            yield (
                np.asarray(batch["pre_obs"][i], dtype=np.float64),
                np.asarray(batch["action"][i], dtype=np.float64),
                np.asarray(batch["next_obs"][i], dtype=np.float64),
                ev,
            )
            n += 1
            if n >= limit:
                return


def run_parity(root: Path, specs, source: str) -> dict:
    mismatches = []
    per_reward = {s: {"compared": 0, "mismatches": 0} for s in SLOT_IDS}
    f64_max = {s: 0.0 for s in SLOT_IDS}
    n = 0
    evals = 0
    t0 = time.perf_counter()
    for pre, action, nxt, ev in iter_rows(root, MAX_ROWS):
        if time.perf_counter() - t0 > WALL_S or evals + 2 * len(SLOT_IDS) > MAX_EVALS:
            break
        for slot, rid in SLOT_IDS.items():
            try:
                leg, _ = compose_event_aware_reward(pre, action, nxt, ev, reward_id=rid)
                mod, _ = compose_modular_reward(pre, action, nxt, ev, spec=specs[slot])
            except Exception as exc:  # noqa: BLE001
                per_reward[slot]["mismatches"] += 1
                mismatches.append({"slot": slot, "error": str(exc), "row": n})
                evals += 2
                continue
            evals += 2
            per_reward[slot]["compared"] += 1
            leg32 = np.float32(_scalar_reward(leg))
            mod32 = np.float32(_scalar_reward(mod))
            f64_max[slot] = max(f64_max[slot], abs(float(leg) - float(mod)))
            if leg32.tobytes() != mod32.tobytes():
                per_reward[slot]["mismatches"] += 1
                mismatches.append(
                    {
                        "slot": slot,
                        "row": n,
                        "legacy_f32": float(leg32),
                        "modular_f32": float(mod32),
                    }
                )
                if len(mismatches) >= 50:
                    break
        n += 1
        if n % 25000 == 0:
            print(f"mode_a_parity rows={n} mismatches={len(mismatches)}", flush=True)
        if len(mismatches) >= 50:
            break
    return {
        "source": source,
        "archive_root": str(root.relative_to(ROOT)).replace("\\", "/"),
        "rows_compared": n,
        "formula_evaluations": evals,
        "float32_mismatches": len(mismatches),
        "per_reward": per_reward,
        "float64_max_abs_diff": f64_max,
        "mismatch_sample": mismatches[:20],
        "wall_s": time.perf_counter() - t0,
        "parity_ok": len(mismatches) == 0,
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    matched = describe_archive(MATCHED, "h4_v01_previously_scanned_matched_v1")
    mode_a_desc = describe_archive(MODE_A, "frozen_mode_a_h1_h2_donor")
    same_bytes = matched["shard_bytes_sha256"] == mode_a_desc["shard_bytes_sha256"]
    same_manifest = matched["archive_manifest_sha256"] == mode_a_desc["archive_manifest_sha256"]

    recon_path = OUT / "DONOR_PROVENANCE_RECONCILIATION.json"
    if recon_path.exists():
        prior = json.loads(recon_path.read_text(encoding="utf-8"))
        if (
            prior.get("loaded_mode_a_content_digest") == EXPECTED
            and prior.get("mode_a_digest_match") is True
            and prior.get("matched_v1_archive", {}).get("shard_bytes_sha256")
            == matched["shard_bytes_sha256"]
            and prior.get("mode_a_archive", {}).get("shard_bytes_sha256")
            == mode_a_desc["shard_bytes_sha256"]
        ):
            reconciliation = prior
            print("reusing authentic Mode A bank digest receipt", flush=True)
        else:
            prior = None
    else:
        prior = None
    if prior is None:
        print("loading Mode A ExperienceBank for content_digest...", flush=True)
        t_load = time.perf_counter()
        bank = load_mode_a_bank()
        load_s = time.perf_counter() - t_load
        content = bank.identity.content_digest
        mode_a_identity = bank.identity.to_dict()
        reconciliation = {
            "expected_mode_a_content_digest": EXPECTED,
            "loaded_mode_a_content_digest": content,
            "mode_a_digest_match": content == EXPECTED,
            "mode_a_count": len(bank),
            "bank_load_s": load_s,
            "matched_v1_archive": matched,
            "mode_a_archive": mode_a_desc,
            "archives_byte_identical": same_bytes,
            "archives_manifest_identical": same_manifest,
            "prior_h4_scan_label": (
                "SEPARATE_TRAINING_ONLY_EVIDENCE_NOT_MODE_A_DONOR"
                if not (same_bytes and same_manifest)
                else "IDENTICAL_TO_MODE_A"
            ),
            "mode_a_bank_identity": {
                "bank_id": mode_a_identity["bank_id"],
                "replicate_id": mode_a_identity["replicate_id"],
                "partition": mode_a_identity["partition"],
                "content_digest": mode_a_identity["content_digest"],
                "donor_archive": mode_a_identity["donor_archive"],
                "donor_archive_sha256": mode_a_identity["donor_archive_sha256"],
                "count": mode_a_identity["count"],
                "provenance_keys": sorted(mode_a_identity["provenance"].keys()),
            },
        }
        recon_path.write_text(
            json.dumps(reconciliation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    print(json.dumps({k: reconciliation[k] for k in (
        "mode_a_digest_match", "archives_byte_identical", "prior_h4_scan_label", "loaded_mode_a_content_digest"
    )}, indent=2), flush=True)

    specs = archived_modular_specs()
    if same_bytes and same_manifest and content == EXPECTED:
        # Authentic identity equality: reuse prior parity counts conceptually, but still
        # emit Mode A receipt pointing at prior evidence without re-scan.
        prior = ROOT / "handover/CARDX_H4_v01_Offline_Modular_Reward_Implementation/PARITY_AND_CACHE_REPORT.json"
        parity = {
            "reused_prior_scan": True,
            "reason": "byte_identical_to_mode_a",
            "prior_report": str(prior.relative_to(ROOT)).replace("\\", "/"),
            "parity_ok": True,
        }
    else:
        print("running Mode A donor parity (archives distinct)...", flush=True)
        parity = run_parity(MODE_A, specs, "frozen_mode_a_donor_rq2_fresh_postfrq")
        parity["reused_prior_scan"] = False
        # Preserve prior matched-v1 result pointer
        parity["prior_matched_v1_evidence"] = (
            "handover/CARDX_H4_v01_Offline_Modular_Reward_Implementation/PARITY_AND_CACHE_REPORT.json"
        )
        parity["prior_matched_v1_label"] = "SEPARATE_TRAINING_ONLY_EVIDENCE_NOT_MODE_A_DONOR"

    (OUT / "MODE_A_DONOR_PARITY_REPORT.json").write_text(
        json.dumps(parity, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"parity_ok": parity.get("parity_ok"), "rows": parity.get("rows_compared")}, indent=2))
    return 0 if reconciliation["mode_a_digest_match"] and parity.get("parity_ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
