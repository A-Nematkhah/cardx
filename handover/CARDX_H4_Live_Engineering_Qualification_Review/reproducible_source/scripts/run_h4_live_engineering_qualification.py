#!/usr/bin/env python3
"""H4 live engineering qualification — three matched arms (legacy C vs modular C).

Arm A: legacy Reward C continuous 0→4000
Arm B: modular Reward C continuous 0→4000
Arm C: modular Reward C 0→2000, fresh-process restore →4000

No evaluation. No new donor. Component cache OFF.
"""
from __future__ import annotations

import ctypes
import gc
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path
from time import perf_counter, process_time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.auth_seal import seal_authorization  # noqa: E402
from cardx.config import Config  # noqa: E402
from cardx.event_reward import CANDIDATE_C_REWARD_ID, event_aware_reward_identity  # noqa: E402
from cardx.h2.adapter import LiveAdapterConfig, LiveExecutionAdapter  # noqa: E402
from cardx.h2.contracts import (  # noqa: E402
    EXPECTED_DONOR_DIGEST,
    EXPECTED_DONOR_PATH,
    ArmSpec,
    ReplayRegime,
    TaskMode,
    gradients_for_committed,
)
from cardx.h2.live_train import compare_fingerprints, load_frozen_donor_bank_only  # noqa: E402
from cardx.h2.registry import admit_search  # noqa: E402
from cardx.h2.source import bind_existing_frozen_donor  # noqa: E402
from cardx.h4.composer import archived_modular_specs, modular_reward_identity  # noqa: E402
from cardx.h4.integration import seal_modular_artifact  # noqa: E402
from cardx.instrumentation import process_tree_rss_bytes  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.transitions import read_json, write_json, writer_lock  # noqa: E402

EXPERIMENT_ID = "h4-live-engineering-qualification-v1"
AUTH_ID = "h4-live-eng-qual-2026-12-15"
SEARCH_ID = "h4-live-eng-qual-v1"
RUN_ROOT = ROOT / "runs" / "h4" / "live_qualification" / EXPERIMENT_ID
EVIDENCE = ROOT / "handover" / "CARDX_H4_Live_Engineering_Qualification_Review"
PRIOR_BLOCKED = EVIDENCE / "OFFLINE_ADMISSION_GATES.json"
RECOVERY_EVERY = 1000
SHARED_RATIO = 0.5
HORIZON = 4000

# Matched seeds across all arms
SEEDS = {
    "network_seed": 7_400_001,
    "learner_seed": 7_400_002,
    "train_env_seed": 7_400_003,
    "validation_seed": 8_400_001,
}

INTERACTION_LIMITS = {
    "train_probe": 12_000,
    "development": 0,
    "reconstruction": 1_200,
}
WALL_CEILING_S = 5_400
ATTEMPTED_G_CEILING = 12_000
EXPECTED_NOMINAL_G = 11_700
PEAK_RAM_GIB = 8
MIN_AVAIL_RAM_GIB = 3
MIN_DISK_GIB = 50


class WallGuard:
    def __init__(self, started_wall: float):
        self.started_wall = started_wall
        self.peak_rss = 0

    def __call__(self, *args, **kwargs):
        elapsed = perf_counter() - self.started_wall
        if elapsed > WALL_CEILING_S:
            raise BudgetExceeded(f"Wall ceiling exceeded: {elapsed:.1f}s")
        avail, working, peak = memory_bytes()
        rss = process_tree_rss_bytes() or working or 0
        self.peak_rss = max(self.peak_rss, int(rss or 0), int(peak or 0))
        if avail is not None and avail < MIN_AVAIL_RAM_GIB << 30:
            raise BudgetExceeded("Available RAM below minimum")
        if working is not None and working >= PEAK_RAM_GIB << 30:
            raise BudgetExceeded("Process RSS exceeded ceiling")
        if shutil.disk_usage(ROOT).free < MIN_DISK_GIB << 30:
            raise BudgetExceeded("Free disk below 50 GiB")


def release_orchestrator_memory() -> None:
    """Drop parent-process donor caches so segment workers retain the 3 GiB floor."""
    from cardx.h2 import live_train as _live_train

    _live_train._FROZEN_DONOR_BANK_CACHE.clear()
    gc.collect()
    ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess())
    ctypes.windll.psapi.EmptyWorkingSet(handle)


def make_config() -> Config:
    return Config(
        seed=int(SEEDS["network_seed"]),
        steps=HORIZON,
        checkpoint_every=RECOVERY_EVERY,
        shard_size=1_000,
        threads=1,
        validation_seed=int(SEEDS["validation_seed"]),
        validation_episodes=1,
        validation_start_case=0,
        sac_profile="legacy",
    )


def make_scenario(member_id: str) -> dict:
    return {
        "member_id": member_id,
        "network_seed": int(SEEDS["network_seed"]),
        "learner_seed": int(SEEDS["learner_seed"]),
        "train_env_seed": int(SEEDS["train_env_seed"]),
        "train_start_case": 0,
        "validation_seed": int(SEEDS["validation_seed"]),
        "development_panel_id": "h4-live-no-eval",
        "evaluation_authorized": False,
    }


def preflight(mod_identity: dict, art: Path) -> dict:
    disk = shutil.disk_usage(ROOT)
    avail, _, _ = memory_bytes()
    bank = load_frozen_donor_bank_only(ROOT)
    id_c = event_aware_reward_identity(CANDIDATE_C_REWARD_ID)
    checks = {
        "donor_digest_ok": bank.identity.content_digest == EXPECTED_DONOR_DIGEST,
        "donor_count_ok": len(bank) == 300_000,
        "disk_ok": disk.free >= MIN_DISK_GIB << 30,
        "ram_ok": avail is None or avail >= MIN_AVAIL_RAM_GIB << 30,
        "modular_artifact_exists": art.is_file() and Path(str(art) + ".complete").is_file(),
        "modular_identity_bound": bool(mod_identity.get("composer_sha256")),
    }
    if not all(checks.values()):
        raise RuntimeError(f"Preflight failed: {checks} free_gib={disk.free/1024**3:.3f}")
    return {
        "checks": checks,
        "disk_free_gib": disk.free / (1 << 30),
        "ram_avail_gib": None if avail is None else avail / (1 << 30),
        "donor_digest": bank.identity.content_digest,
        "legacy_c": id_c,
        "modular_c": mod_identity,
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
    }


def build_auth(*, mod_identity: dict, art: Path, protocol_sha: str) -> dict:
    cfg = make_config()
    scen = make_scenario("h4-matched")
    body = {
        "authorized": True,
        "status": "AUTHORIZED_H4_LIVE_ENGINEERING_QUALIFICATION",
        "scope": "H2_LIVE_OR_SMOKE",
        "h4_qualification": "H4_LIVE_ENGINEERING_QUALIFICATION",
        "execution_mode": "LIVE_SMOKE",
        "live_execution_enabled": True,
        "require_immutable_digest": True,
        "authorization_id": AUTH_ID,
        "attempt_id": "h4-live-001",
        "experiment_id": EXPERIMENT_ID,
        "modular_live_enabled": True,
        "modular_candidate_ids": ["arm_B", "arm_C"],
        "modular_artifact": str(art.resolve()),
        "modular_reward_identity": mod_identity,
        "modular_spec_sha256": mod_identity["spec_sha256"],
        "donor": {
            "mode": "EXISTING_FROZEN",
            "path": EXPECTED_DONOR_PATH,
            "expected_digest": EXPECTED_DONOR_DIGEST,
            "recharge_historical_acquisition": False,
        },
        "interaction_limits": INTERACTION_LIMITS,
        "attempted_gradient_update_ceiling": ATTEMPTED_G_CEILING,
        "expected_nominal_gradient_updates": EXPECTED_NOMINAL_G,
        "wall_ceiling_seconds": WALL_CEILING_S,
        "peak_process_tree_ram_bytes": PEAK_RAM_GIB << 30,
        "min_available_ram_bytes": MIN_AVAIL_RAM_GIB << 30,
        "min_free_disk_bytes": MIN_DISK_GIB << 30,
        "max_additional_disk_bytes": 2 << 30,
        "evaluation_interactions": 0,
        "protocol_sha256": protocol_sha,
        "candidate_configs": {
            "arm_A": {
                "config": asdict(cfg),
                "scenario": make_scenario("h4-arm-A"),
                "horizon": HORIZON,
                "reward_id": CANDIDATE_C_REWARD_ID,
                "reward_sha256": event_aware_reward_identity(CANDIDATE_C_REWARD_ID)["composer_sha256"],
                "fingerprint_steps": [2000, 4000],
                "recovery_every": RECOVERY_EVERY,
                "execution_id": "A",
            },
            "arm_B": {
                "config": asdict(cfg),
                "scenario": make_scenario("h4-arm-B"),
                "horizon": HORIZON,
                "reward_id": mod_identity["reward_id"],
                "reward_sha256": mod_identity["composer_sha256"],
                "modular_artifact": str(art.resolve()),
                "fingerprint_steps": [2000, 4000],
                "recovery_every": RECOVERY_EVERY,
                "execution_id": "B",
            },
            "arm_C": {
                "config": asdict(cfg),
                "scenario": make_scenario("h4-arm-C"),
                "horizon": HORIZON,
                "reward_id": mod_identity["reward_id"],
                "reward_sha256": mod_identity["composer_sha256"],
                "modular_artifact": str(art.resolve()),
                "fingerprint_steps": [2000, 4000],
                "recovery_every": RECOVERY_EVERY,
                "execution_id": "C",
            },
        },
    }
    return seal_authorization(body)


def build_search(auth: dict, mod_identity: dict):
    donor = bind_existing_frozen_donor(
        path=EXPECTED_DONOR_PATH, expected_digest=EXPECTED_DONOR_DIGEST, verify_filesystem=True
    )
    id_c = event_aware_reward_identity(CANDIDATE_C_REWARD_ID)["composer_sha256"]
    arms = [
        ArmSpec(
            "arm_A",
            CANDIDATE_C_REWARD_ID,
            id_c,
            "L_A",
            0,
            SEEDS["network_seed"],
            SEEDS["learner_seed"],
            SEEDS["train_env_seed"],
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=SHARED_RATIO,
            donor_digest=donor.donor_digest,
        ),
        ArmSpec(
            "arm_B",
            mod_identity["reward_id"],
            mod_identity["composer_sha256"],
            "L_B",
            1,
            SEEDS["network_seed"],
            SEEDS["learner_seed"],
            SEEDS["train_env_seed"],
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=SHARED_RATIO,
            donor_digest=donor.donor_digest,
        ),
        ArmSpec(
            "arm_C",
            mod_identity["reward_id"],
            mod_identity["composer_sha256"],
            "L_C",
            2,
            SEEDS["network_seed"],
            SEEDS["learner_seed"],
            SEEDS["train_env_seed"],
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=SHARED_RATIO,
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


def load_fp(cid: str, step: int) -> dict:
    return read_json(RUN_ROOT / "candidates" / cid / f"state_fingerprint_{step:012d}.json")


def main() -> int:
    started = perf_counter()
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    workers = RUN_ROOT / ".workers"
    workers.mkdir(parents=True, exist_ok=True)

    # Preserve prior blocked-run report pointer
    if PRIOR_BLOCKED.is_file():
        write_json(
            EVIDENCE / "PRIOR_BLOCKED_RUN_PRESERVED.json",
            {"path": str(PRIOR_BLOCKED.relative_to(ROOT)).replace("\\", "/"), "preserved": True},
        )

    maps = archived_modular_specs()
    art = RUN_ROOT / "sealed" / "modular_reward_c.json"
    if art.exists():
        for p in (art, Path(str(art) + ".identity.json"), Path(str(art) + ".complete")):
            if p.exists():
                p.unlink()
    mod_identity = seal_modular_artifact(
        maps["C"], art, reward_id="h4_modular_v1__reward_c_live", overwrite=True
    )
    # Ensure identity matches modular_reward_identity recomputation
    mod_identity = modular_reward_identity(maps["C"], reward_id="h4_modular_v1__reward_c_live")
    # Re-seal with exact identity (overwrite once for consistency)
    for p in (art, Path(str(art) + ".identity.json"), Path(str(art) + ".complete")):
        if p.exists():
            p.unlink()
    mod_identity = seal_modular_artifact(
        maps["C"], art, reward_id="h4_modular_v1__reward_c_live", overwrite=True
    )

    pre = preflight(mod_identity, art)
    write_json(EVIDENCE / "LIVE_PREFLIGHT.json", pre)
    release_orchestrator_memory()

    protocol = {
        "experiment_id": EXPERIMENT_ID,
        "arms": ["arm_A_legacy_C", "arm_B_modular_C", "arm_C_modular_C_interrupt"],
        "horizon": HORIZON,
        "shared_ratio": SHARED_RATIO,
        "matched_seeds": SEEDS,
        "donor_digest": EXPECTED_DONOR_DIGEST,
        "ceilings": INTERACTION_LIMITS,
        "expected_nominal_gradients": EXPECTED_NOMINAL_G,
        "wall_ceiling_seconds": WALL_CEILING_S,
    }
    write_json(EVIDENCE / "FROZEN_LIVE_PROTOCOL.json", protocol)
    import hashlib

    protocol_sha = hashlib.sha256(
        json.dumps(protocol, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()

    auth = build_auth(mod_identity=mod_identity, art=art, protocol_sha=protocol_sha)
    auth_path = RUN_ROOT / "EXECUTION_AUTHORIZATION.json"
    write_json(auth_path, auth)
    write_json(EVIDENCE / "SEALED_EXECUTION_AUTHORIZATION.json", auth)

    # Admission reject: unauthorized configs before any sim
    bad = dict(auth)
    bad["modular_spec_sha256"] = "0" * 64
    bad.pop("authorization_sha256", None)
    from cardx.auth_seal import seal_authorization as _seal

    bad = _seal(bad)
    bad_path = RUN_ROOT / "BAD_AUTHORIZATION.json"
    write_json(bad_path, bad)
    state0, _ = build_search(auth, mod_identity)
    bad_adapter = LiveExecutionAdapter(
        state0,
        RUN_ROOT / "bad_probe",
        LiveAdapterConfig(authorization_path=bad_path, require_live_flag=True, repo_root=ROOT),
    )
    bad_adapter.state.live_execution_enabled = True
    # Digest verifies but modular identity mismatch should fail at train admission
    # First ensure coherent scope loads; mismatch caught when admitting modular.
    loaded_bad = bad_adapter._require_authorization()
    from cardx.h4.contracts import ModularSpecError
    from cardx.h4.integration import admit_authorized_modular_live

    mismatch_rejected = False
    try:
        admit_authorized_modular_live(authorization=loaded_bad, modular_artifact=art)
    except ModularSpecError:
        mismatch_rejected = True
    if not mismatch_rejected:
        raise RuntimeError("Expected modular identity mismatch rejection before live")
    write_json(
        EVIDENCE / "UNAUTHORIZED_CONFIG_REJECTION.json",
        {"mismatch_rejected_before_sim": True, "sim_interactions": 0},
    )
    del state0
    del bad_adapter
    release_orchestrator_memory()

    with writer_lock(workers):
        if (RUN_ROOT / "COMPLETE.json").is_file():
            raise RuntimeError("H4 live qualification already complete; refuse overwrite")

        # Confirm adapter admits coherent auth (no sim yet) via owner path.
        state, _donor = build_search(auth, mod_identity)
        adapter = LiveExecutionAdapter(
            state,
            RUN_ROOT,
            LiveAdapterConfig(authorization_path=auth_path, require_live_flag=True, repo_root=ROOT),
        )
        for cid in ("arm_A", "arm_B", "arm_C"):
            adapter.register_binding(cid, authorization_id=AUTH_ID)
        adapter._require_authorization()
        del adapter
        del state
        del _donor
        release_orchestrator_memory()

        # Journal is created by the first segment worker (avoids empty reopen).
        guard = WallGuard(started)
        receipts: dict = {"arms": {}, "matched_init": {}, "checkpoints": []}
        worker = ROOT / "scripts" / "_h4_live_segment_worker.py"
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")

        def wait_ram(min_gib: float = float(MIN_AVAIL_RAM_GIB) + 2.5, timeout_s: float = 900.0) -> None:
            deadline = perf_counter() + timeout_s
            while perf_counter() < deadline:
                release_orchestrator_memory()
                avail, _, _ = memory_bytes()
                free = shutil.disk_usage(ROOT).free
                if (avail is None or avail >= min_gib * (1 << 30)) and free >= MIN_DISK_GIB << 30:
                    return
                time.sleep(5)
            raise BudgetExceeded("Timed out waiting for available RAM / disk headroom")

        def run_segment(
            *,
            candidate_id: str,
            target: int,
            attempt_id: str,
            train_budget: int,
            recon_budget: int = 0,
            resume: bool = False,
            receipt_name: str,
        ) -> dict:
            wait_ram()
            guard()
            receipt_path = RUN_ROOT / receipt_name
            cmd = [
                sys.executable,
                "-B",
                str(worker),
                "--authorization",
                str(auth_path),
                "--run-root",
                str(RUN_ROOT),
                "--candidate-id",
                candidate_id,
                "--target",
                str(target),
                "--receipt",
                str(receipt_path),
                "--search-id",
                SEARCH_ID,
                "--attempt-id",
                attempt_id,
                "--train-budget",
                str(train_budget),
                "--recon-budget",
                str(recon_budget),
            ]
            if resume:
                cmd.append("--resume")
            proc = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
            if proc.returncode != 0:
                raise RuntimeError(
                    f"Segment {attempt_id} failed ({proc.returncode}):\n"
                    f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
                )
            return read_json(receipt_path)

        # Each arm in a fresh process so prior SAC heaps cannot starve the 3 GiB floor.
        r_a = run_segment(
            candidate_id="arm_A",
            target=4000,
            attempt_id="arm_A_0_4000",
            train_budget=4000,
            receipt_name="arm_A_receipt.json",
        )
        receipts["arms"]["arm_A"] = r_a
        receipts["matched_init"]["arm_A"] = r_a.get("init_fingerprint")
        receipts["checkpoints"].append({"arm": "arm_A", "step": 4000, "fresh_process": True})

        r_b = run_segment(
            candidate_id="arm_B",
            target=4000,
            attempt_id="arm_B_0_4000",
            train_budget=4000,
            receipt_name="arm_B_receipt.json",
        )
        receipts["arms"]["arm_B"] = r_b
        receipts["matched_init"]["arm_B"] = r_b.get("init_fingerprint")
        receipts["checkpoints"].append({"arm": "arm_B", "step": 4000, "fresh_process": True})

        r_c1 = run_segment(
            candidate_id="arm_C",
            target=2000,
            attempt_id="arm_C_0_2000",
            train_budget=2000,
            receipt_name="arm_C_interrupt_receipt.json",
        )
        receipts["matched_init"]["arm_C"] = r_c1.get("init_fingerprint")
        receipts["checkpoints"].append({"arm": "arm_C", "step": 2000, "interrupted": True, "fresh_process": True})

        r_c2 = run_segment(
            candidate_id="arm_C",
            target=4000,
            attempt_id="arm_C_2000_4000",
            train_budget=2000,
            recon_budget=200,
            resume=True,
            receipt_name="arm_C_restore_receipt.json",
        )
        receipts["arms"]["arm_C"] = r_c2
        receipts["checkpoints"].append({"arm": "arm_C", "step": 4000, "fresh_restore": True})

        def compare_ab(ref: dict, other: dict) -> dict:
            """A vs B: ignore intentional reward-identity metadata differences."""
            raw = compare_fingerprints(ref, other)
            # shared.reward intentionally differs (legacy vs modular IDs/digests).
            if raw.get("first_divergence", {}) and raw["first_divergence"].get("component") == "shared.reward":
                # Recompute first divergence excluding reward metadata only.
                comps = dict(raw.get("comparisons") or {})
                comps.pop("shared.reward", None)
                first = None
                for key, row in comps.items():
                    if key == "schedule_horizon":
                        continue
                    if isinstance(row, dict) and row.get("equal") is False:
                        first = {"component": key, "reference": row.get("reference"), "switched": row.get("switched")}
                        break
                sh_ok = comps.get("schedule_horizon", {}).get("equal", True)
                return {
                    "exact_equivalence": first is None and sh_ok,
                    "first_divergence": first,
                    "ignored_expected_representation_diff": ["shared.reward"],
                    "comparisons": comps,
                    "schedule_horizon_matched": sh_ok,
                }
            # If first divergence is elsewhere, keep; still annotate reward inequality as expected.
            note = {"ignored_expected_representation_diff": ["shared.reward"]}
            if (raw.get("comparisons") or {}).get("shared.reward", {}).get("equal") is False:
                raw = {**raw, **note}
            return raw

        # Comparisons
        comparisons = {}
        for step in (2000, 4000):
            fa = load_fp("arm_A", step)
            fb = load_fp("arm_B", step)
            comparisons[f"A_vs_B_{step}"] = compare_ab(fa, fb)
        for step in (2000, 4000):
            fb = load_fp("arm_B", step)
            fc = load_fp("arm_C", step)
            comparisons[f"B_vs_C_{step}"] = compare_fingerprints(fb, fc)

        first_div = None
        for key in ("A_vs_B_2000", "A_vs_B_4000", "B_vs_C_2000", "B_vs_C_4000"):
            rep = comparisons[key]
            if not rep.get("exact_equivalence"):
                first_div = {"comparison": key, "detail": rep.get("first_divergence")}
                break

        write_json(EVIDENCE / "LEARNING_STATE_COMPARISON.json", comparisons)
        write_json(
            EVIDENCE / "FIRST_DIVERGENCE_REPORT.json",
            {"first_divergence": first_div, "exact_all": first_div is None},
        )
        (EVIDENCE / "FIRST_DIVERGENCE_REPORT.md").write_text(
            (
                json.dumps({"first_divergence": first_div}, indent=2) + "\n"
                if first_div
                else "No learning-state divergence observed across A/B/C at 2k and 4k.\n"
            ),
            encoding="utf-8",
        )
        write_json(EVIDENCE / "MATCHED_INITIALIZATION_RECEIPTS.json", receipts["matched_init"])
        write_json(EVIDENCE / "CHECKPOINT_AND_RESTORE_RECEIPTS.json", {
            "checkpoints": receipts["checkpoints"],
            "arm_C_restore": receipts["arms"]["arm_C"],
        })
        write_json(EVIDENCE / "ARM_EXECUTION_RECEIPTS.json", {
            "arm_A": {k: receipts["arms"]["arm_A"].get(k) for k in ("step", "updates", "wall_seconds", "fingerprints")},
            "arm_B": {k: receipts["arms"]["arm_B"].get(k) for k in ("step", "updates", "wall_seconds", "fingerprints")},
            "arm_C": receipts["arms"]["arm_C"],
        })

        journal = BudgetJournal(RUN_ROOT / "budget", INTERACTION_LIMITS, create=False)
        snap = journal.snapshot()
        wall = perf_counter() - started
        recon = {
            "journal": snap,
            "interaction_limits": INTERACTION_LIMITS,
            "attempted_train": snap["attempted"]["train_probe"],
            "committed_train": snap["committed"]["train_probe"],
            "reconstruction": snap["committed"]["reconstruction"],
            "expected_nominal_gradients": EXPECTED_NOMINAL_G,
            "gradients_formula_per_arm_4000": gradients_for_committed(4000),
            "wall_seconds": wall,
            "wall_ceiling": WALL_CEILING_S,
            "peak_rss_bytes": guard.peak_rss,
            "within_train": snap["attempted"]["train_probe"] <= INTERACTION_LIMITS["train_probe"],
            "within_recon": snap["attempted"]["reconstruction"] <= INTERACTION_LIMITS["reconstruction"],
            "within_wall": wall <= WALL_CEILING_S,
            "eval_interactions": 0,
            "llm_calls": 0,
        }
        write_json(EVIDENCE / "RESOURCE_LEDGER.json", recon)
        write_json(RUN_ROOT / "COMPLETE.json", {
            "complete": True,
            "exact_equivalence": first_div is None,
            "first_divergence": first_div,
            "wall_seconds": wall,
        })
        print(
            json.dumps(
                {
                    "status": "COMPLETE",
                    "exact_equivalence": first_div is None,
                    "first_divergence": first_div,
                    "wall_seconds": wall,
                    "committed_train": snap["committed"]["train_probe"],
                },
                indent=2,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
