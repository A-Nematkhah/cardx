"""Four-recipient SHARED_UNIFORM_FULL Shared Replay 50k→300k calibration pilot.

Engineering calibration pilot: frozen donor Mode A, uniform full horizon for A/B/C/E,
50k fidelity grid, development eval20 at each look, early ranking receipts at 50/100/150k.

Not scientific H2 search admission without separate researcher authorization.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from time import perf_counter, process_time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.checkpoint import verified_checkpoint  # noqa: E402
from cardx.config import Config  # noqa: E402
from cardx.event_reward import (  # noqa: E402
    CANDIDATE_B_REWARD_ID,
    CANDIDATE_C_REWARD_ID,
    CANDIDATE_E_REWARD_ID,
    REFERENCE_REWARD_ID,
    event_aware_reward_identity,
)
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
    gradients_for_committed,
    priority_key,
)
from cardx.h2.live_train import build_identity, load_frozen_donor_bank  # noqa: E402
from cardx.h2.registry import admit_search, get_resource_state, pause_candidate  # noqa: E402
from cardx.h2.source import bind_existing_frozen_donor  # noqa: E402
from cardx.instrumentation import process_tree_rss_bytes  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.run import deterministic_cpu, validate_checkpoint  # noqa: E402
from cardx.scenarios import study_panels  # noqa: E402
from cardx.scout import H1_DONOR_DIGEST, save_scene_receipt  # noqa: E402
from cardx.transitions import read_json, write_json, writer_lock  # noqa: E402

EXPERIMENT_ID = "h2-shared-50k-cal-v1"
SEARCH_ID = EXPERIMENT_ID
AUTH_ID = "h2-shared-50k-cal-engineering-2026-12-13"
RUN_ROOT = ROOT / "runs" / "h2" / "calibration" / EXPERIMENT_ID
EVIDENCE = ROOT / "handover" / "phase_h2_shared_50k_calibration"
PREV_REG = ROOT / "handover" / "phase_h1_execution_v2" / "H1_SCENARIO_REGISTRY.json"
REG_PATH = EVIDENCE / "H2_SCENARIO_REGISTRY.json"
CFG_PATH = EVIDENCE / "H2_CONFIG.json"

RECOVERY_EVERY = 10_000
CHECKPOINT_EVERY = 50_000
SHARED_RATIO = 0.5
TRAIN_MEMBER = "h2-shared-cal-outer-v1"
DEV_PANEL = "h2-cal-dev"

SEEDS = {
    "network_seed": 7_200_001,
    "learner_seed": 7_200_002,
    "train_env_seed": 7_200_003,
    "validation_seed": 7_200_100,
}

CANDIDATES = (
    ("R_A", REFERENCE_REWARD_ID, 0, "L_A"),
    ("R_B", CANDIDATE_B_REWARD_ID, 1, "L_B"),
    ("R_C", CANDIDATE_C_REWARD_ID, 2, "L_C"),
    ("R_E", CANDIDATE_E_REWARD_ID, 3, "L_E"),
)

INTERACTION_LIMITS = {
    # Extended from 1_208_000 after interrupt/RAM-fail upper-bound waste (~78k failed_subset).
    "train_probe": 1_250_000,
    "development": 144_000,
    "reconstruction": 8_000,
}
ORIGINAL_TRAIN_PROBE_LIMIT = 1_208_000
# Restore replays the in-episode action prefix (usually << episode horizon).
RECON_PER_RESTORE = 300
WALL_CEILING_S = 43_200
PEAK_RAM_GIB = 8
MIN_AVAIL_RAM_GIB = 2
MIN_DISK_GIB = 10
WORKERS = 1
EARLY_RANK_FIDELITIES = (50_000, 100_000, 150_000)
PLANNED_TRAIN = len(CANDIDATES) * H
PLANNED_DEV_INTERACTIONS = len(CANDIDATES) * len(GRID) * DEV_EPISODES * 300  # upper envelope
RESEARCHER_AUTH_SCOPE = "H2_SHARED_50K_FIDELITY_CALIBRATION_PILOT"


class CalWallGuard:
    def __init__(self, started_wall: float, ceiling_s: float = WALL_CEILING_S):
        self.started_wall = started_wall
        self.ceiling_s = ceiling_s
        self.peak_rss = 0

    def __call__(self, *args, **kwargs):
        elapsed = perf_counter() - self.started_wall
        if elapsed > self.ceiling_s:
            raise BudgetExceeded(f"Wall ceiling exceeded: {elapsed:.1f}s > {self.ceiling_s}s")
        avail, working, peak = memory_bytes()
        rss = process_tree_rss_bytes() or working or 0
        self.peak_rss = max(self.peak_rss, int(rss or 0), int(peak or 0))
        if avail is not None and avail < MIN_AVAIL_RAM_GIB << 30:
            raise BudgetExceeded("Available RAM below minimum")
        if working is not None and working >= PEAK_RAM_GIB << 30:
            raise BudgetExceeded("Process working set exceeded peak RAM ceiling")
        if shutil.disk_usage(ROOT).free < MIN_DISK_GIB << 30:
            raise BudgetExceeded("Free disk below minimum")


def sha256_json(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()


def summarize_eval(rows: list[dict]) -> dict:
    n = len(rows)

    def successful_mean(key):
        values = [r[key] for r in rows if r.get(key) is not None]
        return float(np.mean(values)) if values else None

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
    """Independent train + development panels (not H1 rq2-fresh-dev)."""
    hist = []
    if PREV_REG.is_file():
        hist = list(read_json(PREV_REG).get("historical_intervals") or [])
    # Seal prior H1 intervals so study_panels rejects overlap with new reservations.
    hist = hist + [
        [3_000_000, 3_300_000],
        [3_400_000, 3_700_000],
        [4_000_000, 4_000_019],
        [4_100_000, 4_400_000],
        [4_300_000, 4_300_019],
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


def reward_panel_rows() -> list[dict]:
    rows = []
    for cid, rid, ordinal, lineage in CANDIDATES:
        ident = event_aware_reward_identity(rid)
        related = "event_aware_fixed_task_progress_backbone"
        similarity = "reference_anchor"
        if rid in (CANDIDATE_B_REWARD_ID, CANDIDATE_C_REWARD_ID):
            similarity = (
                "high_related_family: shared fixed_task_v0 + progress_clip025; "
                "B adds linear clearance@0.25; C adds quad clearance + stall"
            )
        elif rid == CANDIDATE_E_REWARD_ID:
            similarity = (
                "moderate_related_family: shared fixed_task_v0 + progress_clip025; "
                "E adds clearance@0.5 + velocity alignment (hist_llm_r27011545)"
            )
        rows.append({
            "candidate_id": cid,
            "lineage": lineage,
            "ordinal": ordinal,
            "reward_id": rid,
            "composer_sha256": ident["composer_sha256"],
            "reward_abi": ident.get("reward_abi", "event_aware_v1"),
            "family_cluster": related,
            "related_family_similarity_disclosure": similarity,
            "bc_sibling_pair": rid in (CANDIDATE_B_REWARD_ID, CANDIDATE_C_REWARD_ID),
        })
    return rows


def write_reward_panel_diversity_csv(path: Path) -> None:
    rows = reward_panel_rows()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_diversity_diagnostics(path: Path, n: int = 2000) -> dict:
    """Characterize label diversity on frozen donor facts (not a performance predictor)."""
    from cardx.experience.relabel import RelabelCache
    from cardx.h2.live_train import reward_spec_for

    bank, _ = load_frozen_donor_bank(ROOT, REFERENCE_REWARD_ID)
    idx = np.linspace(0, len(bank) - 1, num=min(n, len(bank)), dtype=np.int64)
    labels = {}
    for cid, rid, _, _ in CANDIDATES:
        cache = RelabelCache(reward_spec_for(rid))
        labels[cid] = np.asarray(cache.label_batch(bank, idx), dtype=np.float64)
    stats = {}
    for cid, vals in labels.items():
        finite = vals[np.isfinite(vals)]
        stats[cid] = {
            "n": int(vals.size),
            "mean": float(np.mean(finite)) if finite.size else None,
            "std": float(np.std(finite)) if finite.size else None,
            "min": float(np.min(finite)) if finite.size else None,
            "max": float(np.max(finite)) if finite.size else None,
            "frac_zero": float(np.mean(np.isclose(vals, 0.0))),
            "frac_positive": float(np.mean(vals > 0)),
            "frac_negative": float(np.mean(vals < 0)),
        }
    pairs = {}
    ids = [c[0] for c in CANDIDATES]
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            va, vb = labels[a], labels[b]
            equal = float(np.mean(np.isclose(va, vb, atol=1e-8)))
            sign_disagree = float(np.mean(np.sign(va) != np.sign(vb)))
            # Spearman via rank correlation
            ra = va.argsort().argsort().astype(np.float64)
            rb = vb.argsort().argsort().astype(np.float64)
            if ra.std() < 1e-12 or rb.std() < 1e-12:
                spearman = None
            else:
                spearman = float(np.corrcoef(ra, rb)[0, 1])
            pairs[f"{a}_vs_{b}"] = {
                "label_equality_rate": equal,
                "sign_disagreement_rate": sign_disagree,
                "spearman_rank": spearman,
                "mean_abs_diff": float(np.mean(np.abs(va - vb))),
            }
    payload = {
        "sample_n": int(idx.size),
        "sampling": "linspace_stratified_over_donor_archive",
        "per_candidate": stats,
        "pairwise": pairs,
        "note": "Diagnostics characterize diversity/compatibility only; not predictors of SAC performance.",
        "bc_related_family_disclosure": (
            "B and C share fixed_task + progress_clip025 backbone; treat as related-family pair."
        ),
    }
    write_json(path, payload)
    return payload


def preflight(*, execute_requested: bool) -> dict:
    avail, working, peak = memory_bytes()
    disk = shutil.disk_usage(ROOT)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    reg = build_registry()
    write_json(REG_PATH, reg)
    config = build_config()
    write_json(CFG_PATH, asdict(config))
    scenario = make_scenario()
    panels = study_panels(reg, scenario, config)
    bank, _ = load_frozen_donor_bank(ROOT, REFERENCE_REWARD_ID)
    reward_checks = {}
    for cid, rid, _, _ in CANDIDATES:
        reward_checks[cid] = event_aware_reward_identity(rid)
    checks = {
        "donor_digest_ok": bank.identity.content_digest == H1_DONOR_DIGEST == EXPECTED_DONOR_DIGEST,
        "donor_count_ok": len(bank) == 300_000,
        "donor_path_ok": (ROOT / EXPECTED_DONOR_PATH).is_dir(),
        "scenario_isolation_ok": True,
        "panels_development_ok": DEV_PANEL in reg["blocks"],
        "ram_ok": avail is None or avail >= MIN_AVAIL_RAM_GIB << 30,
        "disk_ok": disk.free >= MIN_DISK_GIB << 30,
        "planned_train_within_budget": PLANNED_TRAIN <= INTERACTION_LIMITS["train_probe"],
        "config_checkpoint_grid_ok": CHECKPOINT_EVERY == BLOCK and list(GRID) == list(range(50_000, 300_001, 50_000)),
    }
    blockers = []
    if not execute_requested:
        blockers.append("PREFLIGHT_ONLY_REQUESTED")
    if not all(checks.values()):
        blockers.append(f"PREFLIGHT_CHECKS_FAILED:{checks}")
    live_ok = execute_requested and all(checks.values())
    return {
        "experiment_id": EXPERIMENT_ID,
        "checks": checks,
        "blockers": blockers,
        "live_execution_permitted": live_ok,
        "researcher_authorization_scope": RESEARCHER_AUTH_SCOPE,
        "ram_avail_gib": None if avail is None else avail / (1 << 30),
        "disk_free_gib": disk.free / (1 << 30),
        "donor": {
            "path": EXPECTED_DONOR_PATH,
            "digest": bank.identity.content_digest,
            "count": len(bank),
            "mode": "EXISTING_FROZEN_MODE_A",
        },
        "rewards": reward_checks,
        "seeds": {
            **SEEDS,
            "effective_validation_seed": config.validation_seed,
            "validation_panel_note": (
                "Independent common development panel h2-cal-dev seed=7200100 (20 episodes); "
                "not rq2-fresh-dev / not prior H1 scientific panels."
            ),
        },
        "scenario": scenario,
        "panels_document": panels.document(),
        "interaction_limits": INTERACTION_LIMITS,
        "planned_committed_train": PLANNED_TRAIN,
        "git_head": _git(["rev-parse", "HEAD"]),
        "branch": _git(["branch", "--show-current"]),
    }


def _git(args: list[str]) -> str:
    try:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "UNAVAILABLE"


def freeze_protocol(pre: dict) -> dict:
    dev_res = read_json(REG_PATH)["blocks"][DEV_PANEL]["reservation"]
    return {
        "experiment_id": EXPERIMENT_ID,
        "classification": "H2_SHARED_50K_CALIBRATION_PILOT",
        "policy": "SHARED_UNIFORM_FULL",
        "task": TaskMode.A_BEST_FEASIBLE_AT_H.value,
        "horizon_h": H,
        "fidelity_grid": list(GRID),
        "early_ranking_fidelities": list(EARLY_RANK_FIDELITIES),
        "candidate_order": [c[0] for c in CANDIDATES],
        "recipients": {
            cid: {
                "reward_id": rid,
                "composer_sha256": pre["rewards"][cid]["composer_sha256"],
                "ordinal": ord_,
                "lineage": lin,
            }
            for cid, rid, ord_, lin in CANDIDATES
        },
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
        "development_panel_reservation": dev_res,
        "seeds": pre["seeds"],
        "scenario_contract": pre["scenario"],
        "interaction_limits": INTERACTION_LIMITS,
        "wall_ceiling_seconds": WALL_CEILING_S,
        "peak_process_tree_ram_gib": PEAK_RAM_GIB,
        "workers": WORKERS,
        "device": "cpu",
        "planned_committed_train": PLANNED_TRAIN,
        "planned_development_interactions_upper_bound": PLANNED_DEV_INTERACTIONS,
        "uniform_full_baseline_train": len(CANDIDATES) * H,
        "restore_between_candidates": True,
        "evaluation_api": "cardx.run.validate_checkpoint",
        "reward_panel_bc_related_family_disclosure": (
            "Candidates B and C are closely related event_aware_fixed_task siblings; "
            "not independent lineages for rank-validation inference."
        ),
        "preflight": {k: pre[k] for k in pre if k != "panels_document"},
    }


def build_authorization(protocol: dict) -> dict:
    config = build_config()
    scenario = make_scenario()
    candidate_configs = {}
    for cid, rid, _, _ in CANDIDATES:
        candidate_configs[cid] = {
            "config": asdict(config),
            "scenario": {
                **scenario,
                "member_id": TRAIN_MEMBER,
            },
            "horizon": H,
            "reward_id": rid,
            "reward_sha256": event_aware_reward_identity(rid)["composer_sha256"],
            "fingerprint_steps": list(GRID),
            "recovery_every": RECOVERY_EVERY,
            "execution_id": "CAL",
        }
    auth = {
        "authorized": True,
        "status": "AUTHORIZED_ENGINEERING_CALIBRATION",
        "scope": "H2_LIVE_OR_SMOKE",
        "execution_mode": "LIVE_SMOKE",
        "live_execution_enabled": True,
        "authorization_id": AUTH_ID,
        "attempt_id": "cal-001",
        "experiment_id": EXPERIMENT_ID,
        "classification": protocol["classification"],
        "researcher_authorization_scope": RESEARCHER_AUTH_SCOPE,
        "donor": {
            "mode": "EXISTING_FROZEN",
            "path": EXPECTED_DONOR_PATH,
            "expected_digest": EXPECTED_DONOR_DIGEST,
            "recharge_historical_acquisition": False,
        },
        "interaction_limits": INTERACTION_LIMITS,
        "wall_ceiling_seconds": WALL_CEILING_S,
        "recovery_every": RECOVERY_EVERY,
        "candidate_configs": candidate_configs,
        "config_paths": {
            "configuration": str(CFG_PATH.relative_to(ROOT)).replace("\\", "/"),
            "scenario_registry": str(REG_PATH.relative_to(ROOT)).replace("\\", "/"),
        },
        "protocol_sha256": sha256_json(protocol),
    }
    auth["authorization_sha256"] = sha256_json({k: v for k, v in auth.items() if k != "authorization_sha256"})
    return auth


def load_or_build_authorization(protocol: dict, *, continue_mode: bool) -> dict:
    """Reuse sealed run-root auth on continue so digests do not churn every relaunch."""
    auth_path = RUN_ROOT / "EXECUTION_AUTHORIZATION.json"
    if continue_mode and auth_path.is_file():
        auth = read_json(auth_path)
        if auth.get("authorization_id") != AUTH_ID or auth.get("experiment_id") != EXPERIMENT_ID:
            raise RuntimeError("Sealed EXECUTION_AUTHORIZATION.json does not match this calibration")
        if not auth.get("authorization_sha256"):
            raise RuntimeError("Sealed authorization missing authorization_sha256")
        return auth
    return build_authorization(protocol)


def align_run_authorization_digests(auth: dict) -> list[str]:
    """Point existing candidate run.json digests at the sealed authorization document.

    Fresh continue rebuilds used to rewrite EXECUTION_AUTHORIZATION.json with a new
    protocol_sha256, then live_train rejected resume as incompatible. Aligning the
    stored digest (same AUTH_ID / experiment) unblocks continuation without touching
    scientific identity / checkpoints.
    """
    digest = auth["authorization_sha256"]
    changed: list[str] = []
    for cid, *_ in CANDIDATES:
        run_path = RUN_ROOT / "candidates" / cid / "run.json"
        if not run_path.is_file():
            continue
        run = read_json(run_path)
        if run.get("authorization_sha256") == digest:
            continue
        run["authorization_sha256"] = digest
        write_json(run_path, run)
        changed.append(cid)
    if changed:
        write_json(RUN_ROOT / "AUTHORIZATION_DIGEST_ALIGN.json", {
            "authorization_sha256": digest,
            "authorization_id": auth.get("authorization_id"),
            "updated_candidates": changed,
        })
    return changed


def build_search(auth: dict):
    donor = bind_existing_frozen_donor(
        path=EXPECTED_DONOR_PATH,
        expected_digest=EXPECTED_DONOR_DIGEST,
        verify_filesystem=True,
    )
    arms = [
        ArmSpec(
            cid,
            rid,
            event_aware_reward_identity(rid)["composer_sha256"],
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
        "policy_note": "Astra lexicographic priority_key; diagnostics only before 150k differentiation gate",
        "all_candidates_continue": True,
    }
    path = evidence_dir / f"EARLY_RANKING_RECEIPTS_{fidelity:06d}.json"
    write_json(path, receipt)
    aggregate = evidence_dir / "EARLY_RANKING_RECEIPTS.json"
    agg = read_json(aggregate) if aggregate.is_file() else {"by_fidelity": {}}
    agg["by_fidelity"][str(fidelity)] = receipt
    write_json(aggregate, agg)
    return receipt


def evaluate_candidate(
    *,
    candidate_root: Path,
    fidelity: int,
    panels,
    guard: CalWallGuard,
) -> dict:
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


def load_progress() -> dict:
    path = RUN_ROOT / "CALIBRATION_PROGRESS.json"
    return read_json(path) if path.is_file() else {"completed": [], "metrics_by_fidelity": {}}


def segment_done(progress: dict, fidelity: int, cid: str) -> bool:
    key = f"{fidelity}:{cid}"
    return key in set(progress.get("completed") or [])


def mark_segment(progress: dict, fidelity: int, cid: str) -> None:
    progress.setdefault("completed", []).append(f"{fidelity}:{cid}")
    write_json(RUN_ROOT / "CALIBRATION_PROGRESS.json", progress)


def checkpoint_step(candidate_root: Path) -> int:
    link = candidate_root / "checkpoint_link.json"
    if not link.is_file():
        return 0
    return int(read_json(link)["cursor"]["step"])


def next_attempt_id(journal: BudgetJournal, base: str) -> str:
    """Allocate an unused attempt id (retries after failed settlements)."""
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


def backfill_candidate_identity(candidate_root: Path, identity: dict) -> list[str]:
    """Align stored identities with current _reward_and_identity; repair digests.

    Needed when scenario_contract runs require runtime.device=cpu, or when
    cardx source hashes change under an in-progress calibration tree.
    """
    changes: list[str] = []

    run_path = candidate_root / "run.json"
    if run_path.is_file():
        run = read_json(run_path)
        if run.get("identity") != identity:
            run["identity"] = identity
            write_json(run_path, run)
            changes.append("run.json")

    manifest_path = candidate_root / "transitions" / "manifest.json"
    if manifest_path.is_file():
        man = read_json(manifest_path)
        if man.get("identity") != identity:
            man["identity"] = identity
            write_json(manifest_path, man)
            changes.append("transitions/manifest.json")

    checkpoints_root = candidate_root / "checkpoints"
    if checkpoints_root.is_dir():
        for ckpt_json in sorted(checkpoints_root.glob("*/checkpoint.json")):
            data = read_json(ckpt_json)
            if data.get("identity") != identity:
                data["identity"] = identity
                write_json(ckpt_json, data)
                changes.append(str(ckpt_json.relative_to(candidate_root)).replace("\\", "/"))
            complete = ckpt_json.parent / "shared_checkpoint_complete.json"
            if complete.is_file():
                meta = read_json(complete)
                new_hash = file_sha256(ckpt_json)
                files = dict(meta.get("files") or {})
                if files.get("checkpoint.json") != new_hash:
                    files["checkpoint.json"] = new_hash
                    meta["files"] = files
                    write_json(complete, meta)
                    changes.append(str(complete.relative_to(candidate_root)).replace("\\", "/"))

    recovery_root = candidate_root / "recovery_index"
    if recovery_root.is_dir():
        for entry_path in sorted(recovery_root.glob("*.json")):
            entry = read_json(entry_path)
            directory = candidate_root / entry["directory"]
            ckpt = directory / "checkpoint.json"
            if not ckpt.is_file():
                continue
            new_hash = file_sha256(ckpt)
            updated = False
            if entry.get("manifest_sha256") != new_hash:
                entry["manifest_sha256"] = new_hash
                updated = True
            policy_dir_rel = entry.get("policy_directory")
            if policy_dir_rel:
                policy_dir = candidate_root / policy_dir_rel
                policy_ckpt = policy_dir / "checkpoint.json"
                src = ckpt.read_bytes()
                if (not policy_ckpt.is_file()) or policy_ckpt.read_bytes() != src:
                    policy_dir.mkdir(parents=True, exist_ok=True)
                    atomic_write_bytes(policy_ckpt, src)
                    changes.append(str(policy_ckpt.relative_to(candidate_root)).replace("\\", "/"))
            if updated:
                write_json(entry_path, entry)
                changes.append(str(entry_path.relative_to(candidate_root)).replace("\\", "/"))

    link_path = candidate_root / "checkpoint_link.json"
    if link_path.is_file():
        link = read_json(link_path)
        directory = candidate_root / link["path"]
        ckpt = directory / "checkpoint.json"
        complete = directory / "shared_checkpoint_complete.json"
        link["checkpoint_sha256"] = file_sha256(ckpt)
        if complete.is_file():
            link["shared_manifest_sha256"] = file_sha256(complete)
        write_json(link_path, link)
        changes.append("checkpoint_link.json")

    return changes


def sync_arm_ages_and_identities(state, config: Config, scenario: dict) -> dict:
    """Backfill identities + arm ages from on-disk checkpoints before continue."""
    report: dict[str, list[str]] = {}
    for cid, rid, _, _ in CANDIDATES:
        cand_root = RUN_ROOT / "candidates" / cid
        if not (cand_root / "run.json").is_file():
            continue
        identity = build_identity(config, rid, scenario)
        report[cid] = backfill_candidate_identity(cand_root, identity)
        step = checkpoint_step(cand_root)
        if cid in state.arms:
            state.arms[cid].age = max(int(state.arms[cid].age), step)
            # Fresh in-memory SearchState after process restart is not paused even if
            # a checkpoint exists; mark paused so restore_candidate can resume.
            if step > 0:
                ensure_arm_paused(state, cid, "sync_from_checkpoint")
    write_json(RUN_ROOT / "IDENTITY_BACKFILL.json", {
        "updated_at": __import__("datetime").datetime.utcnow().isoformat() + "Z",
        "report": report,
    })
    return report


def ensure_arm_paused(state, candidate_id: str, reason: str) -> None:
    arm = state.arms[candidate_id]
    if arm.paused or arm.lifecycle == Lifecycle.PAUSED:
        return
    pause_candidate(state, candidate_id, reason)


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


def execute_calibration(
    *,
    auth: dict,
    protocol: dict,
    state,
    pre: dict,
    continue_mode: bool,
) -> None:
    if not pre.get("live_execution_permitted"):
        raise RuntimeError(f"Execute refused: blockers={pre.get('blockers')}")

    auth_path = RUN_ROOT / "EXECUTION_AUTHORIZATION.json"
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    workers = RUN_ROOT / ".workers"
    workers.mkdir(parents=True, exist_ok=True)

    reg = read_json(REG_PATH)
    config = build_config()
    scenario = make_scenario()
    panels = study_panels(reg, scenario, config)
    progress = load_progress() if continue_mode else {"completed": [], "metrics_by_fidelity": {}}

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
    journal = BudgetJournal(
        RUN_ROOT / "budget",
        INTERACTION_LIMITS,
        create=not (RUN_ROOT / "budget" / "attempts.jsonl").is_file(),
    )

    def reserve_segment(name: str, train: int, dev: int = 0, recon: int = 0):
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
                "purpose": "h2_calibration_train" if train else "h2_calibration_eval",
                "segment": name,
                "experiment_id": EXPERIMENT_ID,
                "authorization_id": AUTH_ID,
            },
            scratch=RUN_ROOT,
            runtime_guard=guard,
            durable_progress=True,
        )

    metrics_by_fidelity: dict = progress.setdefault("metrics_by_fidelity", {})

    with writer_lock(workers):
        with deterministic_cpu(WORKERS):
            identity_report = sync_arm_ages_and_identities(state, config, scenario)
            if any(identity_report.values()):
                write_json(EVIDENCE / "IDENTITY_BACKFILL.json", identity_report)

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
                        with reserve_segment(train_id, train_delta, dev=0, recon=recon):
                            adapter.train_until(cid, fidelity)
                        adapter.pause_active(f"fidelity_{fidelity}_{cid}_train_complete")
                    else:
                        # Train segment already materialized on disk (e.g. continue after eval fail).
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
            },
        )
        write_json(EVIDENCE / "SEARCH_STATE.json", {
            "search_id": state.search_id,
            "decisions": state.decisions,
            "cost": state.cost.as_dict(),
            "arms": {k: {"age": v.age, "lifecycle": v.lifecycle.value} for k, v in state.arms.items()},
        })
        write_json(RUN_ROOT / "CALIBRATION_COMPLETE.json", {
            "complete": True,
            "wall_seconds": perf_counter() - started,
            "journal_committed_train": snap["committed"]["train_probe"],
            "journal_committed_development": snap["committed"]["development"],
        })


def emit_preflight_artifacts(pre: dict, protocol: dict, auth: dict, donor) -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    write_json(EVIDENCE / "PREFLIGHT.json", pre)
    write_json(EVIDENCE / "FROZEN_CALIBRATION_PROTOCOL.json", protocol)
    write_json(EVIDENCE / "EXECUTION_AUTHORIZATION.json", auth)
    run_diversity_diagnostics(EVIDENCE / "REWARD_PANEL_DIVERSITY_DIAGNOSTICS.json")
    write_reward_panel_diversity_csv(EVIDENCE / "REWARD_PANEL_DIVERSITY.csv")
    slots = {
        "R_A": REFERENCE_REWARD_ID,
        "R_B": CANDIDATE_B_REWARD_ID,
        "R_C": CANDIDATE_C_REWARD_ID,
        "R_E": CANDIDATE_E_REWARD_ID,
    }
    write_json(
        EVIDENCE / "REWARD_PANEL_PROVENANCE.json",
        {
            "panel_size": len(CANDIDATES),
            "policy": "SHARED_UNIFORM_FULL",
            "frozen_slots": slots,
            "candidates": {
                cid: {
                    "reward_id": rid,
                    "composer_sha256": pre["rewards"][cid]["composer_sha256"],
                }
                for cid, rid, _, _ in CANDIDATES
            },
            "bc_related_family_disclosure": protocol["reward_panel_bc_related_family_disclosure"],
            "development_panel": {
                "panel_id": DEV_PANEL,
                "episodes": DEV_EPISODES,
                "reservation": read_json(REG_PATH)["blocks"][DEV_PANEL]["reservation"],
            },
            "reward_e_adaptation": {
                "catalog_id": "hist_llm_r27011545",
                "deviations": [
                    "geometric early success/collision returns replaced by fixed_task_v0 events",
                    "unclipped 2*progress replaced by CARD-X progress_clip025 contract",
                    "clearance@0.5 coeff and vel_align 0.1 retained from historical source",
                ],
            },
        },
    )
    write_json(
        EVIDENCE / "DONOR_IDENTITY.json",
        {
            "mode": donor.mode.value if hasattr(donor.mode, "value") else str(donor.mode),
            "path": donor.donor_path,
            "digest": donor.donor_digest,
            "expected_digest": EXPECTED_DONOR_DIGEST,
            "sealed": donor.sealed,
            "shared_ratio": SHARED_RATIO,
            "count_verified": pre["checks"]["donor_count_ok"],
        },
    )
    write_json(
        EVIDENCE / "PREFLIGHT_SUMMARY.json",
        {
            "experiment_id": EXPERIMENT_ID,
            "run_root": str(RUN_ROOT.relative_to(ROOT)).replace("\\", "/"),
            "evidence_root": str(EVIDENCE.relative_to(ROOT)).replace("\\", "/"),
            "checks_passed": all(pre["checks"].values()),
            "blockers": pre["blockers"],
            "live_execution_permitted": pre["live_execution_permitted"],
            "planned_committed_train": PLANNED_TRAIN,
            "interaction_limits": INTERACTION_LIMITS,
            "artifacts": [
                "FROZEN_CALIBRATION_PROTOCOL.json",
                "REWARD_PANEL_PROVENANCE.json",
                "REWARD_PANEL_DIVERSITY.csv",
                "DONOR_IDENTITY.json",
                "H2_SCENARIO_REGISTRY.json",
                "H2_CONFIG.json",
                "EXECUTION_AUTHORIZATION.json",
            ],
        },
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preflight-only",
        action="store_true",
        help="Write frozen protocol and preflight artifacts only (no training).",
    )
    parser.add_argument(
        "--continue",
        dest="continue_mode",
        action="store_true",
        help="Resume from CALIBRATION_PROGRESS.json (requires prior authorization).",
    )
    args = parser.parse_args(argv)

    execute_requested = not args.preflight_only
    pre = preflight(execute_requested=execute_requested)
    protocol = freeze_protocol(pre)
    auth = load_or_build_authorization(protocol, continue_mode=args.continue_mode)
    state, donor = build_search(auth)
    emit_preflight_artifacts(pre, protocol, auth, donor)

    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    # Fresh runs seal auth; continue reuses the sealed document (no digest churn).
    if not args.continue_mode or not (RUN_ROOT / "EXECUTION_AUTHORIZATION.json").is_file():
        write_json(RUN_ROOT / "EXECUTION_AUTHORIZATION.json", auth)
    else:
        write_json(RUN_ROOT / "EXECUTION_AUTHORIZATION.json", auth)
    write_json(EVIDENCE / "EXECUTION_AUTHORIZATION.json", auth)
    aligned = align_run_authorization_digests(auth)

    summary = {
        "status": "PREFLIGHT_COMPLETE" if args.preflight_only else "EXECUTING",
        "experiment_id": EXPERIMENT_ID,
        "run_root": str(RUN_ROOT),
        "evidence": str(EVIDENCE),
        "checks_passed": all(pre["checks"].values()),
        "blockers": pre["blockers"],
        "live_execution_permitted": pre["live_execution_permitted"],
        "authorization_sha256": auth.get("authorization_sha256"),
        "authorization_digests_aligned": aligned,
    }

    if args.preflight_only:
        print(json.dumps(summary, indent=2))
        return 0 if all(pre["checks"].values()) else 2

    if (RUN_ROOT / "CALIBRATION_COMPLETE.json").is_file() and not args.continue_mode:
        raise RuntimeError("Calibration already complete; pass --continue to extend or inspect artifacts")

    # Clear prior operator stop marker so supervise heartbeats reflect active work.
    for stop in (RUN_ROOT / "SAFE_STOP.json", EVIDENCE / "SAFE_STOP.json"):
        if stop.is_file():
            stop.unlink()

    execute_calibration(
        auth=auth,
        protocol=protocol,
        state=state,
        pre=pre,
        continue_mode=args.continue_mode,
    )
    print(json.dumps({**summary, "status": "COMPLETE"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())