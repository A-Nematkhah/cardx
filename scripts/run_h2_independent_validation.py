"""Authorized independent H2 validation: SHARED_UNIFORM_FULL IV panel 50k→300k.

Researcher-authorized scientific campaign. Uses sealed immutable authorization.
Do not extend ceilings. Mode A frozen donor. Serial one-learner execution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.auth_seal import (  # noqa: E402
    AuthorizationImmutabilityError,
    assert_limits_unchanged,
    bind_worker_authorization,
    open_sealed_budget_journal,
    refuse_budget_extension,
    seal_authorization,
    verify_authorization_digest,
)
from cardx.checkpoint import verified_checkpoint  # noqa: E402
from cardx.config import Config  # noqa: E402
from cardx.event_reward import event_aware_reward_identity  # noqa: E402
from cardx.files import atomic_write_bytes, file_sha256  # noqa: E402
from cardx.h2.accounting import (  # noqa: E402
    apply_eval_delta,
    ledger_from_journal_snapshot,
    persist_ledger,
    sample_peak_ram_bytes,
)
from cardx.h2.adapter import LiveAdapterConfig, LiveExecutionAdapter, SharedBindingIdentity  # noqa: E402
from cardx.h2.contracts import (  # noqa: E402
    BLOCK,
    DEV_EPISODES,
    EXPECTED_DONOR_DIGEST,
    EXPECTED_DONOR_PATH,
    GRID,
    H,
    ArmSpec,
    Lifecycle,
    ReplayRegime,
    TaskMode,
    feasible_task_a,
    priority_key,
)
from cardx.h2.engine import LiveExecutionDenied  # noqa: E402
from cardx.h2.live_train import build_identity, load_frozen_donor_bank  # noqa: E402
from cardx.h2.registry import admit_search, get_resource_state, pause_candidate  # noqa: E402
from cardx.h2.source import bind_existing_frozen_donor  # noqa: E402
from cardx.independent_panel_rewards import (  # noqa: E402
    IV_A_REWARD_ID,
    IV_B_REWARD_ID,
    IV_C_REWARD_ID,
    IV_D_REWARD_ID,
)
from cardx.instrumentation import process_tree_rss_bytes  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.run import deterministic_cpu, validate_checkpoint  # noqa: E402
from cardx.scenarios import study_panels  # noqa: E402
from cardx.scout import H1_DONOR_DIGEST, save_scene_receipt  # noqa: E402
from cardx.transitions import read_json, write_json, writer_lock  # noqa: E402

EXPERIMENT_ID = "h2-independent-validation-v1"
SEARCH_ID = EXPERIMENT_ID
AUTH_ID = "h2-independent-validation-researcher-2026-12-14"
RUN_ROOT = ROOT / "runs" / "h2" / "independent_validation" / EXPERIMENT_ID
EVIDENCE = ROOT / "handover" / "phase_h2_independent_validation"
PREV_REG = ROOT / "handover" / "phase_h2_shared_50k_calibration" / "H2_SCENARIO_REGISTRY.json"
H1_REG = ROOT / "handover" / "phase_h1_execution_v2" / "H1_SCENARIO_REGISTRY.json"
REG_PATH = EVIDENCE / "H2_IV_SCENARIO_REGISTRY.json"
CFG_PATH = EVIDENCE / "H2_IV_CONFIG.json"
PREFLIGHT_RESOURCE = (
    ROOT / "handover" / "CARDX_H2_Independent_Validation_Launch_Preflight" / "EXACT_PROPOSED_RESOURCE_AUTHORIZATION.json"
)

RECOVERY_EVERY = 10_000
CHECKPOINT_EVERY = 50_000
SHARED_RATIO = 0.5
TRAIN_MEMBER = "h2-iv-outer-v1"
DEV_PANEL = "h2-iv-dev"

# Fresh seeds — distinct from prior calibration (7200001 family).
SEEDS = {
    "network_seed": 8_314_201,
    "learner_seed": 8_314_202,
    "train_env_seed": 8_314_203,
    "validation_seed": 8_314_500,
}

EXPECTED_COMPOSER = {
    IV_A_REWARD_ID: "43b88a4c05dc88aca7c3974e5a88864638ea01b926aae4ae836d95e8e14521fa",
    IV_B_REWARD_ID: "3be2bc1aeccce1a694d77ce3f6a90ab3b79e9d86f9efefab513b8ccdf09c01a2",
    IV_C_REWARD_ID: "79e05c13b54a1077a56519d5b673ebb2496c90e5d557ba4e4f667a46c69af3e5",
    IV_D_REWARD_ID: "2a1e9ce96c07719a17ad8aa2b1800ae8ee0ab4a766c8e02833c9396aabdd19e7",
}

CANDIDATES = (
    ("IV_A", IV_A_REWARD_ID, 0, "L_IV_A_ctrl_dense_progress"),
    ("IV_B", IV_B_REWARD_ID, 1, "L_IV_B_ctrl_goal_oriented"),
    ("IV_C", IV_C_REWARD_ID, 2, "L_IV_C_ctrl_safety_oriented"),
    ("IV_D", IV_D_REWARD_ID, 3, "L_IV_D_hist_llm_r94a8d024"),
)

INTERACTION_LIMITS = {
    "train_probe": 1_320_000,
    "development": 160_000,
    "reconstruction": 16_000,
}
WALL_CEILING_S = 86_400
CPU_CEILING_S = 55_000
PEAK_RAM_BYTES = 8_589_934_592
MIN_AVAIL_RAM_BYTES = 3_221_225_472
MIN_DISK_BYTES = 50_000_000_000
MAX_FAILED_TRAIN_ATTEMPTS = 24
RECON_PER_RESTORE = 300
WORKERS = 1
EARLY_RANK_FIDELITIES = tuple(GRID)
PLANNED_TRAIN = len(CANDIDATES) * H
RESEARCHER_AUTH_SCOPE = "H2_INDEPENDENT_VALIDATION_SCIENTIFIC_CAMPAIGN"


class CalWallGuard:
    def __init__(self, started_wall: float, ceiling_s: float = WALL_CEILING_S):
        self.started_wall = started_wall
        self.ceiling_s = ceiling_s
        self.peak_rss = 0
        self.cpu0 = __import__("time").process_time()

    def __call__(self, *args, **kwargs):
        elapsed = perf_counter() - self.started_wall
        if elapsed > self.ceiling_s:
            raise BudgetExceeded(f"Wall ceiling exceeded: {elapsed:.1f}s > {self.ceiling_s}s")
        cpu = __import__("time").process_time() - self.cpu0
        if cpu > CPU_CEILING_S:
            raise BudgetExceeded(f"CPU ceiling exceeded: {cpu:.1f}s > {CPU_CEILING_S}s")
        avail, working, peak = memory_bytes()
        rss = process_tree_rss_bytes() or working or 0
        self.peak_rss = max(self.peak_rss, int(rss or 0), int(peak or 0))
        if avail is not None and avail < MIN_AVAIL_RAM_BYTES:
            raise BudgetExceeded("Available RAM below authorized minimum")
        if working is not None and working >= PEAK_RAM_BYTES:
            raise BudgetExceeded("Process working set exceeded peak RAM ceiling")
        if self.peak_rss >= PEAK_RAM_BYTES:
            raise BudgetExceeded("Process-tree RAM exceeded authorized ceiling")
        if shutil.disk_usage(ROOT).free < MIN_DISK_BYTES:
            raise BudgetExceeded("Free disk below authorized minimum")


def sha256_json(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()


def verify_reward_hashes() -> dict:
    out = {}
    for cid, rid, _, _ in CANDIDATES:
        got = event_aware_reward_identity(rid)["composer_sha256"]
        exp = EXPECTED_COMPOSER[rid]
        out[cid] = {"reward_id": rid, "composer_sha256": got, "expected": exp, "ok": got == exp}
        if got != exp:
            raise RuntimeError(f"Reward hash mismatch for {cid}: {got} != {exp}")
    return out


def summarize_eval(rows: list[dict]) -> dict:
    n = len(rows)
    clean = sum(bool(r.get("episode_clean_success", r.get("clean_success", False))) for r in rows)
    unsafe = sum(bool(r.get("unsafe_episode", False)) for r in rows)
    return {
        "episodes": n,
        "clean_successes": clean,
        "unsafe_episodes": unsafe,
        "episode_clean_success_rate": clean / n if n else 0.0,
        "episode_unsafe_rate": unsafe / n if n else 0.0,
        "mean_goal_progress": float(np.mean([r.get("normalized_goal_progress", 0.0) for r in rows])),
        "feasible_task_a": feasible_task_a(clean, unsafe),
        "priority_key": None,
    }


def build_registry() -> dict:
    hist = []
    for path in (PREV_REG, H1_REG):
        if path.is_file():
            hist.extend(list(read_json(path).get("historical_intervals") or []))
    # Explicit prior calibration + H1 intervals already in hist; add IV isolation block markers.
    hist = hist + [
        [7_200_000, 7_500_100],  # prior H2 calibration seed neighborhood
        [3_000_000, 4_400_019],
        [2_500_000, 2_800_000],
    ]
    return {
        "version": 1,
        "blocks": {
            TRAIN_MEMBER: {
                "role": "train",
                "reservation": {
                    "phase": "train",
                    "seed": int(SEEDS["train_env_seed"]),
                    "start_case": 0,
                    "resets": 300_001,
                    "case_size": 4_294_965_295,
                },
            },
            DEV_PANEL: {
                "role": "development",
                "reservation": {
                    "phase": "val",
                    "seed": int(SEEDS["validation_seed"]),
                    "start_case": 0,
                    "resets": DEV_EPISODES,
                    "case_size": 100,
                },
            },
        },
        "historical_intervals": hist,
        "initial_observation_sha256": [],
        "initial_state_sha256": [],
        "held_out_access": False,
        "note": "Fresh IV panels; overlap rejected via historical_intervals without exposing held-out contents",
    }


def build_config() -> Config:
    return Config(
        seed=int(SEEDS["network_seed"]),
        steps=H,
        checkpoint_every=CHECKPOINT_EVERY,
        shard_size=10_000,
        threads=1,
        validation_seed=int(SEEDS["validation_seed"]),
        validation_episodes=DEV_EPISODES,
        validation_start_case=0,
        sac_profile="legacy",
    )


def make_scenario() -> dict:
    return {
        "outer_replicate_id": TRAIN_MEMBER,
        "member_id": TRAIN_MEMBER,
        "development_panel_id": DEV_PANEL,
        "network_seed": int(SEEDS["network_seed"]),
        "learner_seed": int(SEEDS["learner_seed"]),
        "train_env_seed": int(SEEDS["train_env_seed"]),
        "train_start_case": 0,
        "evaluation_authorized": True,
    }


def resource_admission_check() -> dict:
    avail, working, peak = memory_bytes()
    disk = shutil.disk_usage(ROOT)
    checks = {
        "ram_available_ok": avail is not None and avail >= MIN_AVAIL_RAM_BYTES,
        "disk_free_ok": disk.free >= MIN_DISK_BYTES,
        "train_ceiling_ok": PLANNED_TRAIN <= INTERACTION_LIMITS["train_probe"],
        "donor_digest_ok": True,  # filled later
    }
    return {
        "checks": checks,
        "available_ram_bytes": avail,
        "working_set_bytes": working,
        "free_disk_bytes": disk.free,
        "required_ram_bytes": MIN_AVAIL_RAM_BYTES,
        "required_disk_bytes": MIN_DISK_BYTES,
        "passed": bool(checks["ram_available_ok"] and checks["disk_free_ok"] and checks["train_ceiling_ok"]),
    }


def run_mandatory_auth_path_checks(sealed: dict) -> dict:
    """Pure admission checks — fail closed before any training."""
    cases = []

    def case(name, fn):
        try:
            fn()
            cases.append({"name": name, "passed": False, "error": "expected failure"})
        except (AuthorizationImmutabilityError, LiveExecutionDenied, BudgetExceeded, ValueError, PermissionError) as exc:
            cases.append({"name": name, "passed": True, "error": str(exc)})

    verify_authorization_digest(sealed)
    cases.append({"name": "sealed_digest_ok", "passed": True, "error": None})

    case(
        "missing_digest_rejected",
        lambda: verify_authorization_digest({k: v for k, v in sealed.items() if k != "authorization_sha256"}),
    )
    # Re-sealed document with raised ceiling must not bind as the original worker auth.
    raised = seal_authorization(
        {
            **{k: v for k, v in sealed.items() if k != "authorization_sha256"},
            "interaction_limits": {**INTERACTION_LIMITS, "train_probe": 2_000_000},
        }
    )
    case(
        "replaced_auth_rejected_vs_original",
        lambda: bind_worker_authorization(
            sealed=sealed,
            worker_authorization_sha256=raised["authorization_sha256"],
            experiment_id=EXPERIMENT_ID,
        ),
    )
    case(
        "ceiling_increase_rejected",
        lambda: assert_limits_unchanged(
            sealed["interaction_limits"],
            {**INTERACTION_LIMITS, "train_probe": 2_000_000},
        ),
    )
    case("budget_extension_unsupported", refuse_budget_extension)

    # Adapter: require_immutable_digest=false with interaction_limits must deny.
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    bad_path = EVIDENCE / "_auth_bypass_attempt.json"
    bypass_body = {k: v for k, v in sealed.items() if k != "authorization_sha256"}
    bypass_body["require_immutable_digest"] = False
    write_json(bad_path, seal_authorization(bypass_body))
    state = admit_search(
        search_id="auth-bypass",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=[
            ArmSpec(
                "IV_A",
                IV_A_REWARD_ID,
                EXPECTED_COMPOSER[IV_A_REWARD_ID],
                "L",
                0,
                1,
                2,
                3,
                regime=ReplayRegime.FROZEN_SHARED_REPLAY,
                shared_ratio=0.5,
                donor_digest=EXPECTED_DONOR_DIGEST,
            )
        ],
        donor=bind_existing_frozen_donor(verify_filesystem=False),
        live_execution_enabled=False,
    )
    state.live_execution_enabled = True
    adapter = LiveExecutionAdapter(
        state,
        RUN_ROOT / "_auth_bypass",
        LiveAdapterConfig(authorization_path=bad_path, require_live_flag=True),
    )
    try:
        adapter._require_authorization()
        cases.append({"name": "adapter_rejects_immutable_flag_false", "passed": False, "error": "bypass succeeded"})
    except LiveExecutionDenied as exc:
        cases.append({"name": "adapter_rejects_immutable_flag_false", "passed": True, "error": str(exc)})

    # Missing digest field on an otherwise valid-looking auth file.
    missing_path = EVIDENCE / "_auth_missing_digest.json"
    missing = {k: v for k, v in sealed.items() if k != "authorization_sha256"}
    write_json(missing_path, missing)
    adapter2 = LiveExecutionAdapter(
        state,
        RUN_ROOT / "_auth_missing",
        LiveAdapterConfig(authorization_path=missing_path, require_live_flag=True),
    )
    try:
        adapter2._require_authorization()
        cases.append({"name": "adapter_rejects_missing_digest", "passed": False, "error": "accepted"})
    except LiveExecutionDenied as exc:
        cases.append({"name": "adapter_rejects_missing_digest", "passed": True, "error": str(exc)})

    all_ok = all(c["passed"] for c in cases)
    return {"passed": all_ok, "cases": cases}


def freeze_protocol(pre: dict) -> dict:
    return {
        "experiment_id": EXPERIMENT_ID,
        "classification": "H2_INDEPENDENT_VALIDATION_SCIENTIFIC",
        "policy": "SHARED_UNIFORM_FULL",
        "task": TaskMode.A_BEST_FEASIBLE_AT_H.value,
        "horizon_h": H,
        "fidelity_grid": list(GRID),
        "early_ranking_fidelities": list(EARLY_RANK_FIDELITIES),
        "candidate_order": [c[0] for c in CANDIDATES],
        "tie_break_ordinals_precommitted": {c[0]: c[2] for c in CANDIDATES},
        "recipients": {
            cid: {
                "reward_id": rid,
                "composer_sha256": pre["rewards"][cid]["composer_sha256"],
                "ordinal": ord_,
                "lineage": lin,
            }
            for cid, rid, ord_, lin in CANDIDATES
        },
        "panel_composition": "3 archived human-designed controls + 1 historical LLM-generated reward",
        "iv_a_iv_d_ordinary_spearman_limitation": 0.993,
        "donor_mode": "EXISTING_FROZEN_MODE_A",
        "donor_path": EXPECTED_DONOR_PATH,
        "donor_digest": EXPECTED_DONOR_DIGEST,
        "shared_ratio": SHARED_RATIO,
        "sac_profile": "legacy",
        "learning_starts": 100,
        "recovery_every": RECOVERY_EVERY,
        "checkpoint_every": CHECKPOINT_EVERY,
        "validation_episodes": DEV_EPISODES,
        "development_panel_id": DEV_PANEL,
        "seeds": dict(SEEDS),
        "scenario_contract": pre["scenario"],
        "interaction_limits": INTERACTION_LIMITS,
        "wall_ceiling_seconds": WALL_CEILING_S,
        "cpu_ceiling_seconds": CPU_CEILING_S,
        "peak_process_tree_ram_bytes": PEAK_RAM_BYTES,
        "min_available_ram_bytes": MIN_AVAIL_RAM_BYTES,
        "min_free_disk_bytes": MIN_DISK_BYTES,
        "max_failed_train_attempts": MAX_FAILED_TRAIN_ATTEMPTS,
        "workers": WORKERS,
        "device": "cpu",
        "planned_committed_train": PLANNED_TRAIN,
        "planned_evaluation_episodes": 480,
        "retrospective_policies": [
            "SHARED_UNIFORM_FULL",
            "SHARED_PPT_V1",
            "SHARED_PPT_NO_PROBE_V1",
            "SHARED_100K_TOP2_ADAPT",
        ],
        "budget_extension": "UNSUPPORTED",
        "prior_calibration_authorization_compliance": "NONCOMPLIANT",
    }


def build_authorization(protocol: dict) -> dict:
    config = build_config()
    scenario = make_scenario()
    candidate_configs = {}
    for cid, rid, _, _ in CANDIDATES:
        candidate_configs[cid] = {
            "config": asdict(config),
            "scenario": {**scenario, "member_id": TRAIN_MEMBER},
            "horizon": H,
            "reward_id": rid,
            "reward_sha256": EXPECTED_COMPOSER[rid],
            "fingerprint_steps": list(GRID),
            "recovery_every": RECOVERY_EVERY,
            "execution_id": "IV",
        }
    auth = {
        "authorized": True,
        "status": "AUTHORIZED_SCIENTIFIC_INDEPENDENT_VALIDATION",
        "scope": "H2_LIVE_OR_SMOKE",
        "execution_mode": "LIVE_SMOKE",
        "live_execution_enabled": True,
        "require_immutable_digest": True,
        "authorization_id": AUTH_ID,
        "attempt_id": "iv-001",
        "experiment_id": EXPERIMENT_ID,
        "classification": protocol["classification"],
        "researcher_authorization_scope": RESEARCHER_AUTH_SCOPE,
        "researcher_decision": "Authorized Independent H2 Validation Campaign 2026-12-14",
        "donor": {
            "mode": "EXISTING_FROZEN",
            "path": EXPECTED_DONOR_PATH,
            "expected_digest": EXPECTED_DONOR_DIGEST,
            "recharge_historical_acquisition": False,
        },
        "interaction_limits": INTERACTION_LIMITS,
        "attempted_gradient_updates_ceiling": INTERACTION_LIMITS["train_probe"],
        "total_all_role_interactions": sum(INTERACTION_LIMITS.values()),
        "wall_ceiling_seconds": WALL_CEILING_S,
        "cpu_ceiling_seconds": CPU_CEILING_S,
        "peak_process_tree_ram_bytes": PEAK_RAM_BYTES,
        "min_available_ram_bytes": MIN_AVAIL_RAM_BYTES,
        "min_free_disk_bytes": MIN_DISK_BYTES,
        "max_failed_train_attempts": MAX_FAILED_TRAIN_ATTEMPTS,
        "recovery_every": RECOVERY_EVERY,
        "candidate_configs": candidate_configs,
        "seeds": dict(SEEDS),
        "protocol_sha256": sha256_json(protocol),
        "preflight_resource_sha256": file_sha256(PREFLIGHT_RESOURCE) if PREFLIGHT_RESOURCE.is_file() else None,
        "budget_extension": "UNSUPPORTED",
    }
    return seal_authorization(auth)


def preflight(*, execute_requested: bool) -> dict:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    rewards = verify_reward_hashes()
    reg = build_registry()
    write_json(REG_PATH, reg)
    config = build_config()
    write_json(CFG_PATH, asdict(config))
    scenario = make_scenario()
    panels = study_panels(reg, scenario, config)
    bank, _ = load_frozen_donor_bank(ROOT, IV_A_REWARD_ID)
    res = resource_admission_check()
    res["checks"]["donor_digest_ok"] = bank.identity.content_digest == H1_DONOR_DIGEST == EXPECTED_DONOR_DIGEST
    res["passed"] = res["passed"] and res["checks"]["donor_digest_ok"]
    blockers = []
    if not execute_requested:
        blockers.append("PREFLIGHT_ONLY_REQUESTED")
    if not res["passed"]:
        blockers.append("RESOURCE_ADMISSION_FAILED")
        if not res["checks"]["ram_available_ok"]:
            blockers.append(
                f"INSUFFICIENT_AVAILABLE_RAM:{res['available_ram_bytes']}<{MIN_AVAIL_RAM_BYTES}"
            )
        if not res["checks"]["disk_free_ok"]:
            blockers.append(f"INSUFFICIENT_FREE_DISK:{res['free_disk_bytes']}<{MIN_DISK_BYTES}")
    live_ok = execute_requested and res["passed"] and not blockers
    return {
        "experiment_id": EXPERIMENT_ID,
        "rewards": rewards,
        "seeds": dict(SEEDS),
        "scenario": scenario,
        "resource_admission": res,
        "donor_digest": bank.identity.content_digest,
        "panels_ok": panels is not None,
        "blockers": blockers,
        "live_execution_permitted": live_ok,
        "development_panel_digest": sha256_json(reg["blocks"][DEV_PANEL]),
        "scenario_registry_sha256": sha256_json(reg),
    }


# --- execution helpers (mirrors calibration, IV-specific IDs) ---

def load_progress() -> dict:
    path = RUN_ROOT / "VALIDATION_PROGRESS.json"
    return read_json(path) if path.is_file() else {"completed": [], "metrics_by_fidelity": {}, "failed_train_attempts": 0}


def segment_done(progress: dict, fidelity: int, cid: str) -> bool:
    return f"{fidelity}:{cid}" in set(progress.get("completed") or [])


def mark_segment(progress: dict, fidelity: int, cid: str) -> None:
    progress.setdefault("completed", []).append(f"{fidelity}:{cid}")
    write_json(RUN_ROOT / "VALIDATION_PROGRESS.json", progress)


def checkpoint_step(candidate_root: Path) -> int:
    link = candidate_root / "checkpoint_link.json"
    return int(read_json(link)["cursor"]["step"]) if link.is_file() else 0


def next_attempt_id(journal: BudgetJournal, base: str) -> str:
    snap = journal.snapshot()
    taken = set(snap["settlements"]) | set(snap["unknown_reserved"])
    if base not in taken:
        return base
    n = 2
    while True:
        cand = f"{base}_r{n}"
        if cand not in taken:
            return cand
        n += 1


def ensure_arm_paused(state, candidate_id: str, reason: str) -> None:
    arm = state.arms[candidate_id]
    if arm.paused or arm.lifecycle == Lifecycle.PAUSED:
        return
    pause_candidate(state, candidate_id, reason)


def write_early_ranking(evidence_dir: Path, *, fidelity: int, metrics: dict[str, dict]) -> dict:
    ranked = []
    for cid, _, ordinal, _ in CANDIDATES:
        m = metrics[cid]
        pk = priority_key(int(m["clean_successes"]), int(m["unsafe_episodes"]), ordinal)
        ranked.append({
            "candidate_id": cid,
            "reward_id": m["reward_id"],
            "ordinal": ordinal,
            "clean_successes": m["clean_successes"],
            "unsafe_episodes": m["unsafe_episodes"],
            "feasible_task_a": m["feasible_task_a"],
            "priority_key": list(pk),
        })
    ranked.sort(key=lambda row: row["priority_key"])
    receipt = {
        "fidelity": fidelity,
        "panel_id": DEV_PANEL,
        "episodes_per_candidate": DEV_EPISODES,
        "ranking": ranked,
        "all_candidates_continue": True,
        "observation_revision": f"contemporaneous_at_{fidelity}",
    }
    write_json(evidence_dir / f"EARLY_RANKING_RECEIPTS_{fidelity:06d}.json", receipt)
    aggregate = evidence_dir / "EARLY_RANKING_RECEIPTS.json"
    agg = read_json(aggregate) if aggregate.is_file() else {"by_fidelity": {}}
    agg["by_fidelity"][str(fidelity)] = receipt
    write_json(aggregate, agg)
    return receipt


def evaluate_candidate(*, candidate_root: Path, fidelity: int, panels, guard: CalWallGuard) -> dict:
    policy = (candidate_root / "policies" / f"{fidelity:012}").resolve()
    run = read_json(candidate_root / "run.json")
    identity = run["identity"]
    manifest = verified_checkpoint(policy, identity, model_only=True)
    if manifest["training_steps"] != fidelity:
        raise ValueError(f"Policy step {manifest['training_steps']} != fidelity {fidelity}")
    binding = {
        "policy_sha256": manifest["files"]["model.zip"],
        "checkpoint_step": fidelity,
        "scenario_manifest_sha256": identity["scenario_manifest_sha256"],
    }
    receipt_path = candidate_root / "evaluation" / f"{fidelity:012}.json"
    receipt_path.parent.mkdir(parents=True, exist_ok=True)

    def capture(event):
        if event.get("episode_step") == 0:
            scene = {k: event[k] for k in (
                "scenario_case", "effective_seed", "initial_state_sha256", "initial_observation_sha256",
            )}
            save_scene_receipt(candidate_root, "development", scene)

    guard(publication=True)
    t0 = perf_counter()
    validate_checkpoint(
        candidate_root,
        policy,
        panels=panels,
        event_sink=capture,
        receipt_path=receipt_path,
        evaluation_binding=binding,
    )
    wall = perf_counter() - t0
    payload = read_json(receipt_path)
    summary = summarize_eval(payload["episodes"])
    summary["priority_key"] = list(priority_key(
        summary["clean_successes"],
        summary["unsafe_episodes"],
        next(o for c, _, o, _ in CANDIDATES if c == run["candidate_id"]),
    ))
    summary["reward_id"] = run["reward_id"]
    summary["wall_seconds"] = wall
    summary["checkpoint_step"] = fidelity
    summary["total_eval_steps"] = int(payload.get("environment_steps") or sum(
        r.get("steps", 0) for r in payload["episodes"]
    ))
    summary["evaluation_receipt"] = str(receipt_path.relative_to(ROOT)).replace("\\", "/")
    return summary


def summary_from_eval_receipt(candidate_root: Path, fidelity: int) -> dict:
    receipt_path = candidate_root / "evaluation" / f"{fidelity:012}.json"
    run = read_json(candidate_root / "run.json")
    payload = read_json(receipt_path)
    summary = summarize_eval(payload["episodes"])
    summary["priority_key"] = list(priority_key(
        summary["clean_successes"],
        summary["unsafe_episodes"],
        next(o for c, _, o, _ in CANDIDATES if c == run["candidate_id"]),
    ))
    summary["reward_id"] = run["reward_id"]
    summary["wall_seconds"] = float(payload.get("wall_seconds") or 0.0)
    summary["checkpoint_step"] = fidelity
    summary["total_eval_steps"] = int(payload.get("environment_steps") or sum(
        r.get("steps", 0) for r in payload["episodes"]
    ))
    summary["evaluation_receipt"] = str(receipt_path.relative_to(ROOT)).replace("\\", "/")
    return summary


def build_search():
    donor = bind_existing_frozen_donor(
        path=EXPECTED_DONOR_PATH,
        expected_digest=EXPECTED_DONOR_DIGEST,
        verify_filesystem=True,
    )
    arms = [
        ArmSpec(
            cid,
            rid,
            EXPECTED_COMPOSER[rid],
            lin,
            ord_,
            int(SEEDS["network_seed"]),
            int(SEEDS["learner_seed"]),
            int(SEEDS["train_env_seed"]),
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=SHARED_RATIO,
            donor_digest=donor.donor_digest,
        )
        for cid, rid, ord_, lin in CANDIDATES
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


def execute_validation(*, auth: dict, protocol: dict, state, pre: dict, continue_mode: bool) -> None:
    if not pre.get("live_execution_permitted"):
        raise RuntimeError(f"Execute refused: blockers={pre.get('blockers')}")

    auth_path = RUN_ROOT / "EXECUTION_AUTHORIZATION.json"
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    write_json(auth_path, auth)
    verify_authorization_digest(auth)
    workers = RUN_ROOT / ".workers"
    workers.mkdir(parents=True, exist_ok=True)

    reg = read_json(REG_PATH)
    config = build_config()
    scenario = make_scenario()
    panels = study_panels(reg, scenario, config)
    progress = load_progress() if continue_mode else {"completed": [], "metrics_by_fidelity": {}, "failed_train_attempts": 0}

    adapter = LiveExecutionAdapter(
        state,
        RUN_ROOT,
        LiveAdapterConfig(
            authorization_path=auth_path,
            require_live_flag=True,
            repo_root=ROOT,
            workers=WORKERS,
            device="cpu",
        ),
    )
    for cid, *_ in CANDIDATES:
        adapter.register_binding(cid, authorization_id=AUTH_ID)

    started = perf_counter()
    guard = CalWallGuard(started)
    journal = open_sealed_budget_journal(
        RUN_ROOT / "budget",
        auth,
        create=not (RUN_ROOT / "budget" / "attempts.jsonl").is_file(),
    )

    def reserve_segment(name: str, train: int, dev: int = 0, recon: int = 0):
        if train > 0 and int(progress.get("failed_train_attempts") or 0) >= MAX_FAILED_TRAIN_ATTEMPTS:
            raise BudgetExceeded("max_failed_train_attempts exhausted")
        snap0 = journal.snapshot()
        maxima = {
            "train_probe": min(train, snap0["remaining"]["train_probe"]),
            "development": min(dev, snap0["remaining"]["development"]),
            "reconstruction": min(recon, snap0["remaining"]["reconstruction"]),
        }
        if maxima["train_probe"] < train and train > 0:
            raise BudgetExceeded(f"Insufficient train_probe for {name}")
        if maxima["development"] < dev and dev > 0:
            raise BudgetExceeded(f"Insufficient development for {name}")
        if maxima["reconstruction"] < recon and recon > 0:
            raise BudgetExceeded(f"Insufficient reconstruction for {name}")
        return journal.reserve(
            name,
            maxima=maxima,
            metadata={
                "purpose": "h2_iv_train" if train else "h2_iv_eval",
                "segment": name,
                "experiment_id": EXPERIMENT_ID,
                "authorization_id": AUTH_ID,
                "authorization_sha256": auth["authorization_sha256"],
            },
            scratch=RUN_ROOT,
            runtime_guard=guard,
            durable_progress=True,
        )

    metrics_by_fidelity: dict = progress.setdefault("metrics_by_fidelity", {})

    with writer_lock(workers):
        with deterministic_cpu(WORKERS):
            for fidelity in GRID:
                fidelity_metrics: dict[str, dict] = {}
                for cid, rid, ordinal, _ in CANDIDATES:
                    if segment_done(progress, fidelity, cid):
                        cached = metrics_by_fidelity.get(str(fidelity), {}).get(cid)
                        if cached:
                            fidelity_metrics[cid] = cached
                        continue

                    cand_root = RUN_ROOT / "candidates" / cid
                    step_now = checkpoint_step(cand_root)
                    state.arms[cid].age = max(int(state.arms[cid].age), step_now)

                    if step_now < int(fidelity):
                        has_ckpt = (cand_root / "checkpoint_link.json").is_file()
                        train_delta = max(0, int(fidelity) - int(state.arms[cid].age))
                        if has_ckpt:
                            ensure_arm_paused(state, cid, "pre_restore_pause")
                            bind = SharedBindingIdentity(**read_json(cand_root / "h2_binding.json"))
                            adapter.restore_candidate(cid, expected=bind)
                        train_id = next_attempt_id(journal, f"train_{cid}_{fidelity}")
                        recon = RECON_PER_RESTORE if has_ckpt else 0
                        try:
                            with reserve_segment(train_id, train_delta, dev=0, recon=recon):
                                adapter.train_until(cid, fidelity)
                        except Exception:
                            progress["failed_train_attempts"] = int(progress.get("failed_train_attempts") or 0) + 1
                            write_json(RUN_ROOT / "VALIDATION_PROGRESS.json", progress)
                            raise
                        adapter.pause_active(f"fidelity_{fidelity}_{cid}_train_complete")
                    else:
                        state.arms[cid].age = max(int(state.arms[cid].age), step_now)
                        ensure_arm_paused(state, cid, "skip_train_already_at_fidelity")

                    receipt_path = cand_root / "evaluation" / f"{fidelity:012}.json"
                    if receipt_path.is_file():
                        summary = summary_from_eval_receipt(cand_root, fidelity)
                    else:
                        eval_id = next_attempt_id(journal, f"eval_{cid}_{fidelity}")
                        with reserve_segment(eval_id, train=0, dev=12_000):
                            summary = evaluate_candidate(
                                candidate_root=cand_root,
                                fidelity=fidelity,
                                panels=panels,
                                guard=guard,
                            )
                    apply_eval_delta(
                        state.cost,
                        episodes=DEV_EPISODES,
                        interactions=int(summary.get("total_eval_steps") or DEV_EPISODES * 300),
                        wall_delta=float(summary.get("wall_seconds") or 0.0),
                        peak_ram_bytes=sample_peak_ram_bytes(state.cost.peak_ram_bytes),
                    )
                    fidelity_metrics[cid] = summary
                    metrics_by_fidelity.setdefault(str(fidelity), {})[cid] = summary
                    mark_segment(progress, fidelity, cid)
                    metrics_dir = EVIDENCE / "METRICS" / f"fid_{fidelity:06d}"
                    metrics_dir.mkdir(parents=True, exist_ok=True)
                    write_json(metrics_dir / f"{cid}.json", summary)
                    adapter.release_active()

                if fidelity in EARLY_RANK_FIDELITIES and len(fidelity_metrics) == len(CANDIDATES):
                    write_early_ranking(EVIDENCE, fidelity=fidelity, metrics=fidelity_metrics)

        snap = journal.snapshot()
        ledger = ledger_from_journal_snapshot(
            snap,
            restore_ops=state.cost.restore_ops,
            checkpoint_persist_ops=state.cost.checkpoint_persist_ops,
            evaluation_episodes=state.cost.evaluation_episodes,
        )
        persist_ledger(
            RUN_ROOT / "search_cost_ledger.json",
            ledger,
            extra={
                "search_id": state.search_id,
                "authority": "BudgetJournal.settlements",
                "live_search_cost": get_resource_state(state),
                "authorization_sha256": auth["authorization_sha256"],
            },
        )
        write_json(RUN_ROOT / "VALIDATION_COMPLETE.json", {
            "complete": True,
            "experiment_id": EXPERIMENT_ID,
            "authorization_sha256": auth["authorization_sha256"],
            "journal_committed_train": snap["committed"]["train_probe"],
            "wall_seconds": perf_counter() - started,
            "failed_train_attempts": progress.get("failed_train_attempts"),
        })
        write_json(EVIDENCE / "VALIDATION_COMPLETE.json", read_json(RUN_ROOT / "VALIDATION_COMPLETE.json"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--continue", dest="continue_mode", action="store_true")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    execute_requested = bool(args.execute) and not args.preflight_only
    pre = preflight(execute_requested=execute_requested)
    write_json(EVIDENCE / "PREFLIGHT.json", pre)
    protocol = freeze_protocol(pre)
    write_json(EVIDENCE / "FROZEN_EXECUTION_PROTOCOL.json", protocol)

    auth_path = RUN_ROOT / "EXECUTION_AUTHORIZATION.json"
    if args.continue_mode and auth_path.is_file():
        auth = read_json(auth_path)
        verify_authorization_digest(auth)
        if auth.get("experiment_id") != EXPERIMENT_ID:
            raise RuntimeError("Sealed authorization experiment mismatch")
    else:
        auth = build_authorization(protocol)
        RUN_ROOT.mkdir(parents=True, exist_ok=True)
        write_json(auth_path, auth)
        write_json(EVIDENCE / "SEALED_EXECUTION_AUTHORIZATION.json", auth)

    auth_checks = run_mandatory_auth_path_checks(auth)
    write_json(EVIDENCE / "AUTHORIZATION_PATH_LAUNCH_CHECKS.json", auth_checks)
    if not auth_checks["passed"]:
        write_json(EVIDENCE / "LAUNCH_BLOCKED.json", {
            "reason": "AUTHORIZATION_PATH_CHECKS_FAILED",
            "auth_checks": auth_checks,
            "resource_admission": pre["resource_admission"],
        })
        print(json.dumps({"blocked": "auth_path", "auth_checks": auth_checks}, indent=2))
        return 2

    if not pre["live_execution_permitted"]:
        write_json(EVIDENCE / "LAUNCH_BLOCKED.json", {
            "reason": "RESOURCE_OR_PREFLIGHT_BLOCKER",
            "blockers": pre["blockers"],
            "resource_admission": pre["resource_admission"],
            "auth_checks_passed": True,
            "seeds_frozen": SEEDS,
            "authorization_sha256": auth["authorization_sha256"],
        })
        print(json.dumps({
            "blocked": True,
            "blockers": pre["blockers"],
            "resource_admission": pre["resource_admission"],
            "authorization_sha256": auth["authorization_sha256"],
            "seeds": SEEDS,
        }, indent=2))
        return 3

    state, _donor = build_search()
    execute_validation(
        auth=auth,
        protocol=protocol,
        state=state,
        pre=pre,
        continue_mode=args.continue_mode,
    )
    print(json.dumps({"complete": True, "run_root": str(RUN_ROOT)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
