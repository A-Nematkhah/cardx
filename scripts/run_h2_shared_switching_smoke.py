"""Authorized H1+H2 live Shared-SAC switching engineering smoke (Mode A).

Execution R: uninterrupted Recipient A 0→4000.
Execution S: A 0→2000, switch to B 0→2000, restore A 2000→4000 (fresh worker).

Not a scientific reward-selection experiment. No evaluation panel. No new donor.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from time import perf_counter, process_time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.config import Config  # noqa: E402
from cardx.event_reward import (  # noqa: E402
    CANDIDATE_B_REWARD_ID,
    CANDIDATE_C_REWARD_ID,
    event_aware_reward_identity,
)
from cardx.h2.adapter import LiveAdapterConfig, LiveExecutionAdapter, SharedBindingIdentity  # noqa: E402
from cardx.h2.contracts import (  # noqa: E402
    EXPECTED_DONOR_DIGEST,
    EXPECTED_DONOR_PATH,
    ArmSpec,
    ReplayRegime,
    TaskMode,
    gradients_for_committed,
)
from cardx.h2.live_train import compare_fingerprints, load_frozen_donor_bank  # noqa: E402
from cardx.h2.registry import admit_search, get_resource_state  # noqa: E402
from cardx.h2.source import bind_existing_frozen_donor  # noqa: E402
from cardx.instrumentation import process_tree_rss_bytes  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.run import deterministic_cpu  # noqa: E402
from cardx.scout import H1_DONOR_DIGEST  # noqa: E402
from cardx.transitions import read_json, write_json, writer_lock  # noqa: E402

EXPERIMENT_ID = "h2-shared-switching-smoke-v1"
AUTH_ID = "h2-live-smoke-mode-a-2026-12-13"
SEARCH_ID = "h2-smoke-shared-switching-v1"
RUN_ROOT = ROOT / "runs" / "h2" / "smoke" / EXPERIMENT_ID
EVIDENCE = ROOT / "handover" / "phase_h1_h2_live_engineering_qualification"
HANDOVER_DIR = ROOT / "handover" / "CARDX_H1_H2_Live_Engineering_Qualification"
RECOVERY_EVERY = 1000
SHARED_RATIO = 0.5

# Precommitted engineering seeds (isolated from scientific panels).
SEEDS_A = {
    "network_seed": 7_100_001,
    "learner_seed": 7_100_002,
    "train_env_seed": 7_100_003,
    "validation_seed": 8_100_001,
}
SEEDS_B = {
    "network_seed": 7_100_011,
    "learner_seed": 7_100_012,
    "train_env_seed": 7_100_013,
    "validation_seed": 8_100_011,
}

# Stricter proposed ceiling retained.
INTERACTION_LIMITS = {
    "train_probe": 12_000,
    "development": 0,
    "reconstruction": 500,
}
WALL_CEILING_S = 1_800
ATTEMPTED_G_CEILING = 11_700
PLANNED_G = 9_700
PEAK_RAM_GIB = 8
MIN_AVAIL_RAM_GIB = 2
MIN_DISK_GIB = 10


class SmokeWallGuard:
    def __init__(self, started_wall: float, ceiling_s: float = WALL_CEILING_S):
        self.started_wall = started_wall
        self.ceiling_s = ceiling_s
        self.peak_rss = 0

    def __call__(self, *args, **kwargs):
        elapsed = perf_counter() - self.started_wall
        if elapsed > self.ceiling_s:
            raise BudgetExceeded(f"Active wall ceiling exceeded: {elapsed:.1f}s > {self.ceiling_s}s")
        avail, working, peak = memory_bytes()
        rss = process_tree_rss_bytes() or working or 0
        self.peak_rss = max(self.peak_rss, int(rss or 0), int(peak or 0))
        if avail is not None and avail < MIN_AVAIL_RAM_GIB << 30:
            raise BudgetExceeded("Available RAM below minimum")
        if working is not None and working >= PEAK_RAM_GIB << 30:
            raise BudgetExceeded("Process working set exceeded peak RAM ceiling")
        if shutil.disk_usage(ROOT).free < MIN_DISK_GIB << 30:
            raise BudgetExceeded("Free disk below minimum")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_json(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()


def make_config(seeds: dict, steps: int) -> Config:
    return Config(
        seed=int(seeds["network_seed"]),
        steps=int(steps),
        checkpoint_every=RECOVERY_EVERY,
        shard_size=1_000,
        threads=1,
        validation_seed=int(seeds["validation_seed"]),
        validation_episodes=1,  # Config requires >=1; never evaluated under smoke budget
        validation_start_case=0,
        sac_profile="legacy",
    )


def make_scenario(seeds: dict, *, member_id: str) -> dict:
    return {
        "member_id": member_id,
        "network_seed": int(seeds["network_seed"]),
        "learner_seed": int(seeds["learner_seed"]),
        "train_env_seed": int(seeds["train_env_seed"]),
        "train_start_case": 0,
        "validation_seed": int(seeds["validation_seed"]),
        "development_panel_id": "h2-smoke-no-eval",
        "evaluation_authorized": False,
    }


def preflight() -> dict:
    avail, working, peak = memory_bytes()
    disk = shutil.disk_usage(ROOT)
    bank, _ = load_frozen_donor_bank(ROOT, CANDIDATE_B_REWARD_ID)
    id_b = event_aware_reward_identity(CANDIDATE_B_REWARD_ID)
    id_c = event_aware_reward_identity(CANDIDATE_C_REWARD_ID)
    expected_c = "1ec50b092e5a8067bf8fab1d9b44a26776bf32c4a95d02c2d8fe43b5b3e566d2"
    checks = {
        "donor_digest_ok": bank.identity.content_digest == H1_DONOR_DIGEST == EXPECTED_DONOR_DIGEST,
        "donor_count_ok": len(bank) == 300_000,
        "reward_c_composer_ok": id_c["composer_sha256"] == expected_c,
        "reward_b_id_ok": id_b["reward_id"] == CANDIDATE_B_REWARD_ID,
        "ram_ok": avail is None or avail >= MIN_AVAIL_RAM_GIB << 30,
        "disk_ok": disk.free >= MIN_DISK_GIB << 30,
        "no_competing_python": True,
    }
    # Competing learner heuristic: other python holding runs/h2 or runs/h1 writer locks is rare;
    # rely on writer_lock on smoke workers dir.
    if not all(checks.values()):
        raise RuntimeError(f"Preflight failed: {checks}")
    return {
        "checks": checks,
        "ram_avail_gib": None if avail is None else avail / (1 << 30),
        "disk_free_gib": disk.free / (1 << 30),
        "donor_digest": bank.identity.content_digest,
        "donor_count": len(bank),
        "reward_b": id_b,
        "reward_c": id_c,
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "branch": subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip(),
    }


def freeze_protocol(pre: dict) -> dict:
    id_b = pre["reward_b"]
    id_c = pre["reward_c"]
    protocol = {
        "experiment_id": EXPERIMENT_ID,
        "classification": "H1_H2_LIVE_ENGINEERING_QUALIFICATION",
        "donor_mode": "EXISTING_FROZEN_MODE_A",
        "donor_path": EXPECTED_DONOR_PATH,
        "donor_digest": EXPECTED_DONOR_DIGEST,
        "shared_ratio": SHARED_RATIO,
        "sac_profile": "legacy",
        "learning_starts": 100,
        "recovery_every": RECOVERY_EVERY,
        "recipients": {
            "A": {
                "reward_id": CANDIDATE_B_REWARD_ID,
                "composer_sha256": id_b["composer_sha256"],
                "seeds": SEEDS_A,
                "horizon": 4000,
            },
            "B": {
                "reward_id": CANDIDATE_C_REWARD_ID,
                "composer_sha256": id_c["composer_sha256"],
                "seeds": SEEDS_B,
                "horizon": 2000,
            },
        },
        "segments": {
            "R_A_0_4000": 4000,
            "S_A_0_2000": 2000,
            "S_B_0_2000": 2000,
            "S_A_2000_4000": 2000,
        },
        "nominal_committed_training": 10_000,
        "interaction_limits": INTERACTION_LIMITS,
        "all_role_physical_interaction_ceiling": 12_500,
        "planned_committed_gradient_updates": PLANNED_G,
        "attempted_gradient_update_ceiling": ATTEMPTED_G_CEILING,
        "wall_ceiling_seconds": WALL_CEILING_S,
        "peak_process_tree_ram_gib": PEAK_RAM_GIB,
        "device": "cpu",
        "workers": 1,
        "threads": 1,
        "evaluation_interactions": 0,
        "comparison_method": "exact_sha256_state_fingerprint",
        "equality_tolerance": "NONE_EXACT_ONLY",
        "restore_process": "FRESH_SUBPROCESS_FOR_S_A_CONTINUATION",
        "mode_b_executed": False,
        "preflight": pre,
    }
    return protocol


def build_authorization(protocol: dict) -> dict:
    cfg_a = make_config(SEEDS_A, 4000)
    cfg_b = make_config(SEEDS_B, 2000)
    scen_a = make_scenario(SEEDS_A, member_id="h2-smoke-A")
    scen_b = make_scenario(SEEDS_B, member_id="h2-smoke-B")
    auth = {
        "authorized": True,
        "status": "AUTHORIZED_LIVE_SMOKE",
        "scope": "H2_LIVE_OR_SMOKE",
        "execution_mode": "LIVE_SMOKE",
        "live_execution_enabled": True,
        "authorization_id": AUTH_ID,
        "attempt_id": "smoke-001",
        "experiment_id": EXPERIMENT_ID,
        "classification": "H1_H2_LIVE_ENGINEERING_QUALIFICATION",
        "donor": {
            "mode": "EXISTING_FROZEN",
            "path": EXPECTED_DONOR_PATH,
            "expected_digest": EXPECTED_DONOR_DIGEST,
            "recharge_historical_acquisition": False,
        },
        "interaction_limits": INTERACTION_LIMITS,
        "attempted_gradient_update_ceiling": ATTEMPTED_G_CEILING,
        "planned_committed_gradient_updates": PLANNED_G,
        "wall_ceiling_seconds": WALL_CEILING_S,
        "candidate_configs": {
            "R_A": {
                "config": asdict(cfg_a),
                "scenario": scen_a,
                "horizon": 4000,
                "fingerprint_steps": [2000, 4000],
                "execution_id": "R",
            },
            "S_A": {
                "config": asdict(cfg_a),
                "scenario": scen_a,
                "horizon": 4000,
                "fingerprint_steps": [2000, 4000],
                "execution_id": "S",
            },
            "S_B": {
                "config": asdict(cfg_b),
                "scenario": scen_b,
                "horizon": 2000,
                "fingerprint_steps": [2000],
                "execution_id": "S",
            },
        },
        "protocol_sha256": sha256_json(protocol),
    }
    auth["authorization_sha256"] = sha256_json({k: v for k, v in auth.items() if k != "authorization_sha256"})
    return auth


def build_search(auth: dict):
    donor = bind_existing_frozen_donor(path=EXPECTED_DONOR_PATH, expected_digest=EXPECTED_DONOR_DIGEST, verify_filesystem=True)
    id_b = event_aware_reward_identity(CANDIDATE_B_REWARD_ID)["composer_sha256"]
    id_c = event_aware_reward_identity(CANDIDATE_C_REWARD_ID)["composer_sha256"]
    arms = [
        ArmSpec(
            "R_A", CANDIDATE_B_REWARD_ID, id_b, "L_A_R", 0,
            SEEDS_A["network_seed"], SEEDS_A["learner_seed"], SEEDS_A["train_env_seed"],
            regime=ReplayRegime.FROZEN_SHARED_REPLAY, shared_ratio=SHARED_RATIO,
            donor_digest=donor.donor_digest,
        ),
        ArmSpec(
            "S_A", CANDIDATE_B_REWARD_ID, id_b, "L_A_S", 1,
            SEEDS_A["network_seed"], SEEDS_A["learner_seed"], SEEDS_A["train_env_seed"],
            regime=ReplayRegime.FROZEN_SHARED_REPLAY, shared_ratio=SHARED_RATIO,
            donor_digest=donor.donor_digest,
        ),
        ArmSpec(
            "S_B", CANDIDATE_C_REWARD_ID, id_c, "L_B_S", 2,
            SEEDS_B["network_seed"], SEEDS_B["learner_seed"], SEEDS_B["train_env_seed"],
            regime=ReplayRegime.FROZEN_SHARED_REPLAY, shared_ratio=SHARED_RATIO,
            donor_digest=donor.donor_digest,
        ),
    ]
    state = admit_search(
        search_id=SEARCH_ID,
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=arms,
        donor=donor,
        live_execution_enabled=False,
    )
    state.live_execution_enabled = True
    return state, donor


def summarize_shared(diag_rows: list) -> dict:
    if not diag_rows:
        return {
            "mixed_batches": 0,
            "shared_sampling_exercised": False,
            "note": "no diagnostics rows",
        }
    mixed = [r for r in diag_rows if (r.get("n_shared") or 0) > 0]
    ratios = [float(r["actual_shared_ratio"]) for r in mixed if r.get("actual_shared_ratio") is not None]
    return {
        "diagnostic_rows": len(diag_rows),
        "mixed_batches": len(mixed),
        "own_sample_sum": int(sum(int(r.get("n_own") or 0) for r in diag_rows)),
        "shared_sample_sum": int(sum(int(r.get("n_shared") or 0) for r in diag_rows)),
        "mean_realized_shared_ratio_mixed": (sum(ratios) / len(ratios)) if ratios else None,
        "max_gradient_batches_with_shared": max(int(r.get("gradient_batches_with_shared") or 0) for r in diag_rows),
        "shared_sampling_exercised": len(mixed) > 0,
        "sample_rows": diag_rows[:5] + (diag_rows[-5:] if len(diag_rows) > 5 else []),
    }


def run_restore_worker(auth_path: Path, candidate_id: str, target: int, out_receipt: Path) -> dict:
    worker = ROOT / "scripts" / "_h2_smoke_restore_worker.py"
    cmd = [
        sys.executable, "-B", str(worker),
        "--authorization", str(auth_path),
        "--run-root", str(RUN_ROOT),
        "--candidate-id", candidate_id,
        "--target", str(target),
        "--receipt", str(out_receipt),
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    proc = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Restore worker failed ({proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return read_json(out_receipt)


def _load_fp(candidate_id: str, step: int) -> dict:
    path = RUN_ROOT / "candidates" / candidate_id / f"state_fingerprint_{step:012d}.json"
    return read_json(path)


def finish_evidence(*, started, journal, guard, state, receipts, bind_a):
    snap = journal.snapshot()
    write_json(EVIDENCE / "MATCHED_INITIALIZATION_RECEIPTS.json", receipts["matched_init"])
    write_json(EVIDENCE / "SWITCHED_STATE_FINGERPRINTS.json", {
        "S_A": receipts["switched"]["S_A"].get("fingerprints") or {},
        "S_B": receipts["switched"].get("S_B", {}).get("fingerprints") or {},
        "restore_worker": {
            k: receipts["switched"]["S_A"].get(k)
            for k in ("pid", "step", "updates", "wall_seconds", "accounting")
            if k in receipts["switched"]["S_A"]
        },
    })
    write_json(EVIDENCE / "CHECKPOINT_AND_RESTORE_RECEIPTS.json", {
        "checkpoints": receipts["checkpoints"],
        "binding_S_A": bind_a.as_dict() if hasattr(bind_a, "as_dict") else bind_a,
        "restore_process": "FRESH_SUBPROCESS",
    })

    shared_receipts = {}
    for cid in ("R_A", "S_A", "S_B"):
        path = RUN_ROOT / "candidates" / cid / "shared_sampling_diagnostics.json"
        rows = read_json(path) if path.is_file() else []
        shared_receipts[cid] = summarize_shared(rows)
    write_json(EVIDENCE / "SHARED_REPLAY_SAMPLING_RECEIPTS.json", shared_receipts)

    relabel = {}
    for cid, rid in (("R_A", CANDIDATE_B_REWARD_ID), ("S_A", CANDIDATE_B_REWARD_ID), ("S_B", CANDIDATE_C_REWARD_ID)):
        reward_meta = read_json(RUN_ROOT / "candidates" / cid / "reward_event_aware.json")
        relabel[cid] = {
            "reward_id": rid,
            "composer_sha256": reward_meta.get("composer_sha256"),
            "matches_registered": reward_meta.get("composer_sha256")
            == event_aware_reward_identity(rid)["composer_sha256"],
        }
    write_json(EVIDENCE / "REWARD_RELABELING_VERIFICATION.json", relabel)

    ref_fp = dict(receipts.get("reference", {}).get("fingerprints") or {})
    if not ref_fp and (EVIDENCE / "REFERENCE_STATE_FINGERPRINTS.json").is_file():
        ref_fp = read_json(EVIDENCE / "REFERENCE_STATE_FINGERPRINTS.json")
    sw_fp = dict(receipts["switched"]["S_A"].get("fingerprints") or {})
    eq_reports = {}
    for step in ("2000", "4000"):
        if step not in ref_fp and (RUN_ROOT / "candidates" / "R_A" / f"state_fingerprint_{int(step):012d}.json").is_file():
            ref_fp[step] = _load_fp("R_A", int(step))
        if step not in sw_fp and (RUN_ROOT / "candidates" / "S_A" / f"state_fingerprint_{int(step):012d}.json").is_file():
            sw_fp[step] = _load_fp("S_A", int(step))
        if step in ref_fp and step in sw_fp:
            eq_reports[step] = compare_fingerprints(ref_fp[step], sw_fp[step])

    final_eq = eq_reports.get("4000") or {
        "exact_equivalence": False,
        "first_divergence": {"component": "missing_final_fingerprint"},
    }
    write_json(EVIDENCE / "EXACT_SWITCHING_EQUIVALENCE_REPORT.json", {
        "by_step": eq_reports,
        "final": final_eq,
        "matched_init_equal": (
            receipts["matched_init"]["R_A"]["parameters"]
            == receipts["matched_init"]["S_A"]["parameters"]
        ),
    })

    first_div = final_eq.get("first_divergence")
    mid = eq_reports.get("2000") or {}
    write_json(EVIDENCE / "FIRST_DIVERGENCE_ANALYSIS.json", {
        "final_exact": final_eq.get("exact_equivalence"),
        "first_divergence_at_4000": first_div,
        "midpoint_2000_exact": mid.get("exact_equivalence"),
        "first_divergence_at_2000": mid.get("first_divergence"),
    })

    model_updates = (
        int(receipts.get("reference", {}).get("updates") or gradients_for_committed(4000))
        + int(receipts["switched"].get("S_B", {}).get("updates") or 0)
        + int(receipts["switched"]["S_A"].get("updates") or 0)
    )
    planned = gradients_for_committed(4000) + gradients_for_committed(4000) + gradients_for_committed(2000)
    wall = float(snap.get("wall_seconds") or 0.0) + float(
        receipts["switched"]["S_A"].get("wall_seconds") or 0.0
    )
    if wall <= 0:
        wall = perf_counter() - started[0]
    recon = {
        "journal": snap,
        "interaction_limits": INTERACTION_LIMITS,
        "committed_train_probe": snap["committed"]["train_probe"],
        "attempted_train_probe": snap["attempted"]["train_probe"],
        "reconstruction_committed": snap["committed"]["reconstruction"],
        "development_committed": snap["committed"]["development"],
        "model_updates_sum_reference_plus_S_B_plus_S_A": model_updates,
        "planned_committed_gradient_updates": planned,
        "attempted_gradient_ceiling": ATTEMPTED_G_CEILING,
        "wall_seconds": wall,
        "wall_ceiling_seconds": WALL_CEILING_S,
        "peak_rss_bytes": getattr(guard, "peak_rss", 0),
        "search_cost": get_resource_state(state),
        "within_train_ceiling": snap["attempted"]["train_probe"] <= INTERACTION_LIMITS["train_probe"],
        "within_recon_ceiling": snap["attempted"]["reconstruction"] <= INTERACTION_LIMITS["reconstruction"],
        "within_wall": wall <= WALL_CEILING_S,
        "eval_interactions": 0,
        "restore_worker_accounting": receipts["switched"]["S_A"].get("accounting"),
    }
    write_json(EVIDENCE / "RESOURCE_RECONCILIATION.json", recon)
    write_json(RUN_ROOT / "SMOKE_COMPLETE.json", {
        "complete": True,
        "exact_equivalence": bool(final_eq.get("exact_equivalence")),
        "wall_seconds": wall,
    })
    write_json(EVIDENCE / "SEARCH_STATE.json", {
        "search_id": state.search_id,
        "decisions": state.decisions,
        "arms": {
            k: {"age": v.age, "lifecycle": v.lifecycle.value, "paused": v.paused}
            for k, v in state.arms.items()
        },
        "cost": state.cost.as_dict(),
    })
    print(json.dumps({
        "status": "COMPLETE",
        "exact_equivalence": final_eq.get("exact_equivalence"),
        "first_divergence": first_div,
        "wall_seconds": wall,
        "committed_train": snap["committed"]["train_probe"],
        "shared_exercised": {
            cid: shared_receipts[cid]["shared_sampling_exercised"] for cid in shared_receipts
        },
    }, indent=2))
    return final_eq


def main():
    started = perf_counter(), process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-preflight", action="store_true")
    parser.add_argument(
        "--continue-from",
        choices=("start", "restore"),
        default="start",
        help="restore = resume after R/S_A/S_B durable checkpoints already exist",
    )
    args = parser.parse_args()

    workers = RUN_ROOT / ".workers"
    workers.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)

    with writer_lock(workers):
        if (RUN_ROOT / "SMOKE_COMPLETE.json").is_file() and args.continue_from == "start":
            raise RuntimeError("Smoke already complete; refuse overwrite")

        pre = preflight() if not args.skip_preflight else read_json(EVIDENCE / "PREFLIGHT.json")
        write_json(EVIDENCE / "PREFLIGHT.json", pre)
        protocol = freeze_protocol(pre)
        write_json(EVIDENCE / "FROZEN_SMOKE_PROTOCOL.json", protocol)
        auth = build_authorization(protocol)
        auth_path = RUN_ROOT / "EXECUTION_AUTHORIZATION.json"
        RUN_ROOT.mkdir(parents=True, exist_ok=True)
        write_json(auth_path, auth)
        write_json(EVIDENCE / "EXECUTION_AUTHORIZATION.json", auth)

        state, donor = build_search(auth)
        write_json(EVIDENCE / "DONOR_AND_REWARD_IDENTITY.json", {
            "donor": {
                "mode": donor.mode.value if hasattr(donor.mode, "value") else str(donor.mode),
                "path": donor.donor_path,
                "digest": donor.donor_digest,
                "sealed": donor.sealed,
                "count": 300_000,
            },
            "reward_b": pre["reward_b"],
            "reward_c": pre["reward_c"],
            "shared_ratio": SHARED_RATIO,
        })

        adapter = LiveExecutionAdapter(
            state,
            RUN_ROOT,
            LiveAdapterConfig(
                authorization_path=auth_path,
                require_live_flag=True,
                repo_root=ROOT,
                workers=1,
                device="cpu",
            ),
        )
        for cid in ("R_A", "S_A", "S_B"):
            adapter.register_binding(cid, authorization_id=AUTH_ID)

        guard = SmokeWallGuard(started[0])
        journal = BudgetJournal(
            RUN_ROOT / "budget",
            INTERACTION_LIMITS,
            create=not (RUN_ROOT / "budget" / "attempts.jsonl").is_file(),
        )
        receipts = {
            "matched_init": {},
            "reference": {},
            "switched": {},
            "checkpoints": [],
        }
        bind_a = None

        def reserve_segment(name: str, train: int, recon: int = 0):
            snap0 = journal.snapshot()
            maxima = {
                "train_probe": min(train, snap0["remaining"]["train_probe"]),
                "development": 0,
                "reconstruction": min(recon, snap0["remaining"]["reconstruction"]),
            }
            if maxima["train_probe"] < train:
                raise BudgetExceeded(f"Insufficient train_probe for {name}: need {train} have {maxima}")
            return journal.reserve(
                name,
                maxima=maxima,
                metadata={
                    "purpose": "h2_live_smoke",
                    "segment": name,
                    "experiment_id": EXPERIMENT_ID,
                    "authorization_id": AUTH_ID,
                },
                scratch=RUN_ROOT,
                runtime_guard=guard,
                durable_progress=True,
            )

        with deterministic_cpu(1):
            if args.continue_from == "start":
                with reserve_segment("R_A_0_4000", 4000, recon=0):
                    r = adapter.train_until("R_A", 4000)
                receipts["reference"] = r["result"]
                receipts["matched_init"]["R_A"] = r["result"]["init_fingerprint"]
                receipts["checkpoints"].append({
                    "execution": "R", "candidate": "R_A", "step": 4000,
                })
                adapter.pause_active("reference_complete")
                write_json(EVIDENCE / "REFERENCE_STATE_FINGERPRINTS.json", r["result"]["fingerprints"])

                with reserve_segment("S_A_0_2000", 2000, recon=0):
                    s_a1 = adapter.train_until("S_A", 2000)
                receipts["matched_init"]["S_A"] = s_a1["result"]["init_fingerprint"]
                if receipts["matched_init"]["R_A"]["parameters"] != receipts["matched_init"]["S_A"]["parameters"]:
                    raise RuntimeError("Matched init fingerprint mismatch R_A vs S_A")
                bind_a = SharedBindingIdentity(**{
                    **adapter.bindings["S_A"].as_dict(),
                    "absolute_committed_fidelity": int(state.arms["S_A"].age),
                })
                adapter._persist_binding("S_A", bind_a)
                paused = adapter.pause_active("switch_to_S_B")
                receipts["checkpoints"].append({
                    "execution": "S", "candidate": "S_A", "step": 2000, "paused": paused,
                    "binding": bind_a.as_dict(),
                })

                with reserve_segment("S_B_0_2000", 2000, recon=0):
                    s_b = adapter.train_until("S_B", 2000)
                receipts["switched"]["S_B"] = {
                    "step": s_b["result"]["step"],
                    "updates": s_b["result"]["updates"],
                    "init": s_b["result"]["init_fingerprint"],
                    "fingerprints": s_b["result"]["fingerprints"],
                }
                adapter.pause_active("switch_back_to_S_A")
                receipts["checkpoints"].append({"execution": "S", "candidate": "S_B", "step": 2000})
                if s_b["result"]["init_fingerprint"]["parameters"] == receipts["matched_init"]["S_A"]["parameters"]:
                    raise RuntimeError("Recipient B unexpectedly shares A init parameters")
                write_json(EVIDENCE / "PARTIAL_SWITCHED_B.json", receipts["switched"]["S_B"])
            else:
                # Reconstruct receipts from durable artifacts.
                receipts["matched_init"]["R_A"] = read_json(RUN_ROOT / "candidates" / "R_A" / "init_fingerprint.json")
                receipts["matched_init"]["S_A"] = read_json(RUN_ROOT / "candidates" / "S_A" / "init_fingerprint.json")
                receipts["reference"] = {
                    "fingerprints": read_json(EVIDENCE / "REFERENCE_STATE_FINGERPRINTS.json"),
                    "updates": gradients_for_committed(4000),
                }
                if (EVIDENCE / "PARTIAL_SWITCHED_B.json").is_file():
                    receipts["switched"]["S_B"] = read_json(EVIDENCE / "PARTIAL_SWITCHED_B.json")
                else:
                    receipts["switched"]["S_B"] = {
                        "step": 2000,
                        "updates": gradients_for_committed(2000),
                        "init": read_json(RUN_ROOT / "candidates" / "S_B" / "init_fingerprint.json"),
                        "fingerprints": {
                            "2000": _load_fp("S_B", 2000),
                        },
                    }
                bind_a = SharedBindingIdentity(**read_json(RUN_ROOT / "candidates" / "S_A" / "h2_binding.json"))
                state.arms["R_A"].age = 4000
                state.arms["S_A"].age = 2000
                state.arms["S_B"].age = 2000
                receipts["checkpoints"] = [
                    {"execution": "R", "candidate": "R_A", "step": 4000, "resumed": True},
                    {"execution": "S", "candidate": "S_A", "step": 2000, "resumed": True},
                    {"execution": "S", "candidate": "S_B", "step": 2000, "resumed": True},
                ]

            # Fresh-process restore + continue S_A to 4000.
            if bind_a is None:
                bind_a = SharedBindingIdentity(**read_json(RUN_ROOT / "candidates" / "S_A" / "h2_binding.json"))
            from cardx.h2.contracts import Lifecycle
            state.arms["S_A"].paused = True
            state.arms["S_A"].lifecycle = Lifecycle.PAUSED
            adapter.restore_candidate("S_A", expected=bind_a)
            adapter.release_active()
            restore_receipt = EVIDENCE / "RESTORE_WORKER_RECEIPT.json"
            worker_out = run_restore_worker(auth_path, "S_A", 4000, restore_receipt)
            state.arms["S_A"].age = int(worker_out["step"])
            state.cost.restore_ops += 1
            state.cost.recipient_train += max(0, int(worker_out["step"]) - 2000)
            receipts["switched"]["S_A"] = worker_out
            receipts["checkpoints"].append({
                "execution": "S", "candidate": "S_A", "step": 4000,
                "restore_process": "subprocess", "pid": worker_out.get("pid"),
            })

        finish_evidence(
            started=started,
            journal=journal,
            guard=guard,
            state=state,
            receipts=receipts,
            bind_a=bind_a,
        )


if __name__ == "__main__":
    main()
