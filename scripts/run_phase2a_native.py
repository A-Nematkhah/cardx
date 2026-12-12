"""Phase 2A Native exploratory pilot: preflight, continuous 100k train, frozen evals."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import socket
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import torch
from cardx.checkpoint import resolve_identity, verified_checkpoint
from cardx.config import Config
from cardx.files import file_sha256
from cardx.learner import resolved_sac
from cardx.recording import checkpoint_link
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes
from cardx.run import _reward_and_identity
from cardx.scenarios import CASE_SIZES, PanelRegistry, Reservation, canonical_digest
from cardx.session import LearnerSession
from cardx.transitions import load_manifest, read_json, verified_bytes, write_json

PHASE = ROOT / "handover" / "phase_02"
EVIDENCE = PHASE / "evidence"
RUN = EVIDENCE / "native_seed1"
BUDGET = EVIDENCE / "budget"
CONFIG_PATH = ROOT / "configs" / "native-phase2a.json"
SOURCE_SNAPSHOT = ROOT / "handover" / "phase_01" / "evidence" / "SOURCE_SNAPSHOT.json"
PHASE1_SAC = ROOT / "handover" / "phase_01" / "SAC_RESOLVED_CONFIG.json"
NATIVE_REWARD_SHA = "14996c6f3041fe99434b9764db28bd969d82206253e6d519fc4a86b715282ca0"
EVAL_BOUNDARIES = (10000, 25000, 50000, 100000)
LIMITS = {"train_probe": 100_000, "development": 16_000, "reconstruction": 2_000}
WALL_LIMIT_S = 100 * 60
CONTINUATION_WALL_LIMIT_S = 120 * 60  # authorized continuation wall; unchanged by recon amendment
RSS_WARN = 6 << 30
RSS_HARD = 8 << 30
ARTIFACT_SOFT = 6 << 30
DISK_FREE_MIN = 10 << 30
RAM_FREE_MIN = 2 << 30
CHUNK = 5000
CONTINUATION_CHUNK = 1000
EVAL_SEGMENTS = (25000, 50000, 100000)  # persistent segments after 21k; skip completed 10k eval
EVAL_RESERVE_PER_LOOK = 4000
WALL_MARGIN_S = 300


def migrate_reconstruction_ceiling(journal_root: Path, new_reconstruction: int) -> dict:
    """Raise journal ceiling without resetting used/committed counters."""
    path = journal_root / "attempts.jsonl"
    if not path.is_file():
        return {"migrated": False, "reason": "no_journal"}
    lines = path.read_text(encoding="utf-8").splitlines()
    updated = []
    changed = 0
    for line in lines:
        event = json.loads(line)
        if event.get("kind") == "reserve" and "limits" in event:
            old = event["limits"].get("reconstruction")
            if old != new_reconstruction:
                event["limits"] = {**event["limits"], "reconstruction": new_reconstruction}
                changed += 1
        updated.append(json.dumps(event, allow_nan=False, sort_keys=True))
    path.write_text("\n".join(updated) + "\n", encoding="utf-8")
    return {"migrated": True, "reserve_events_updated": changed, "new_reconstruction_ceiling": new_reconstruction}


def block_network():
    def refuse(*_a, **_k):
        raise AssertionError("External network is prohibited during Phase 2A")

    socket.socket.connect = refuse
    socket.socket.connect_ex = refuse


def disk_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def host_snapshot():
    available, working, peak = memory_bytes()
    usage = shutil.disk_usage(ROOT)
    return {
        "available_ram_bytes": available,
        "working_set_bytes": working,
        "peak_working_set_bytes": peak,
        "free_disk_bytes": usage.free,
        "total_disk_bytes": usage.total,
        "run_bytes": disk_bytes(RUN),
        "phase02_bytes": disk_bytes(PHASE),
    }


def enforce_resources(*, wall_started: float, label: str):
    snap = host_snapshot()
    elapsed = time.perf_counter() - wall_started
    if elapsed >= WALL_LIMIT_S:
        raise BudgetExceeded(f"Active wall-time limit reached at {label}: {elapsed:.1f}s")
    if snap["available_ram_bytes"] is not None and snap["available_ram_bytes"] < RAM_FREE_MIN:
        raise BudgetExceeded(f"Available RAM below 2 GiB at {label}")
    if snap["working_set_bytes"] is not None and snap["working_set_bytes"] >= RSS_HARD:
        raise BudgetExceeded(f"Process RSS hard stop at {label}")
    if snap["free_disk_bytes"] < DISK_FREE_MIN:
        raise BudgetExceeded(f"Free disk below 10 GiB at {label}")
    if snap["run_bytes"] >= ARTIFACT_SOFT:
        raise BudgetExceeded(f"Run artifact soft cap (~6 GiB) reached at {label}")
    return {"label": label, "elapsed_wall_seconds": elapsed, **snap,
            "rss_warning": bool(snap["working_set_bytes"] and snap["working_set_bytes"] >= RSS_WARN)}


def reconcile_source_snapshot():
    snap = json.loads(SOURCE_SNAPSHOT.read_text(encoding="utf-8"))
    mismatches, missing = [], []
    for rel, expect in snap["working_tree_sha256_by_path"].items():
        path = ROOT / rel
        if not path.is_file():
            missing.append(rel)
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != expect:
            mismatches.append(rel)
    return {
        "snapshot": str(SOURCE_SNAPSHOT.relative_to(ROOT).as_posix()),
        "files_checked": len(snap["working_tree_sha256_by_path"]),
        "matches": len(snap["working_tree_sha256_by_path"]) - len(mismatches) - len(missing),
        "mismatches": mismatches,
        "missing": missing,
        "ok": not mismatches and not missing,
    }


def build_panels(config: Config) -> PanelRegistry:
    return PanelRegistry({
        "train": [Reservation("train", config.seed, 0, config.steps + 1, CASE_SIZES["train"])],
        "development": [Reservation(
            "val", config.validation_seed, config.validation_start_case,
            config.validation_episodes, CASE_SIZES["val"])],
    })


def preflight() -> dict:
    block_network()
    assert torch.version.cuda is None, "Phase 2A requires CPU torch build"
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    config = Config.load(CONFIG_PATH)
    assert config.sac_profile == "explicit-sb3-2.9"
    assert config.seed == 1 and config.steps == 100_000
    assert config.validation_seed == 983117 and config.validation_episodes == 20
    assert config.validation_start_case == 0
    max_eval_interactions = config.validation_episodes * 200 * len(EVAL_BOUNDARIES)
    assert max_eval_interactions <= LIMITS["development"]

    source = reconcile_source_snapshot()
    reward, identity, _, _ = _reward_and_identity(config, None)
    assert reward is None
    assert identity["reward_sha256"] == NATIVE_REWARD_SHA
    sac = resolved_sac(config)
    phase1_sac = json.loads(PHASE1_SAC.read_text(encoding="utf-8"))

    def normalize(value):
        if isinstance(value, dict):
            return {key: normalize(entry) for key, entry in value.items()}
        if isinstance(value, tuple):
            return [normalize(entry) for entry in value]
        if isinstance(value, list):
            return [normalize(entry) for entry in value]
        return value

    # Horizon differs by design; tuple/list JSON encoding is not a scientific change.
    sac_match = {
        "profile": sac["profile"] == phase1_sac["profile"],
        "stable_baselines3": sac["stable_baselines3"] == phase1_sac["stable_baselines3"],
        "torch": sac["torch"] == phase1_sac["torch"],
        "device": sac["device"] == phase1_sac["device"],
        "kwargs": normalize(sac["kwargs"]) == normalize(phase1_sac["kwargs"]),
        "target_entropy_resolved": sac["target_entropy_resolved"] == phase1_sac["target_entropy_resolved"],
        "fixed_horizon_note": "phase2a_horizon_100000_vs_phase1_probe_224",
    }
    host = host_snapshot()
    blockers = []
    if not source["ok"]:
        blockers.append("executable source digests diverge from Phase 1 SOURCE_SNAPSHOT")
    if not all(value is True for key, value in sac_match.items() if key != "fixed_horizon_note"):
        blockers.append("SAC effective hyperparameters diverge from Phase 1 resolved config")
    if host["available_ram_bytes"] is None or host["available_ram_bytes"] < RAM_FREE_MIN:
        blockers.append("available RAM below 2 GiB")
    if host["free_disk_bytes"] < DISK_FREE_MIN:
        blockers.append("free disk below 10 GiB")
    # Estimated peak: ~3.5 GiB final checkpoint + transitions + policy copies.
    estimated_artifact = int(3.8 * (1 << 30))
    if host["free_disk_bytes"] < estimated_artifact + DISK_FREE_MIN:
        blockers.append("insufficient free disk for estimated artifacts plus 10 GiB reserve")

    report = {
        "phase": "2A",
        "mode": "preflight",
        "git_head": (ROOT / ".git").exists() and os.popen(f'git -C "{ROOT}" rev-parse HEAD').read().strip(),
        "python": sys.version,
        "torch": torch.__version__,
        "cuda_build": torch.version.cuda,
        "config": asdict(config),
        "config_sha256": file_sha256(CONFIG_PATH),
        "identity_preview": {k: identity[k] for k in (
            "reward_sha256", "configuration_sha256", "scenario_manifest_sha256",
            "runtime_source_sha256", "checkpoint_implementation_sha256", "rvo2_binary_sha256")},
        "runtime": identity["runtime"],
        "source_reconcile": source,
        "sac_resolved": sac,
        "sac_match_phase1": sac_match,
        "eval_boundaries": list(EVAL_BOUNDARIES),
        "max_eval_interactions": max_eval_interactions,
        "limits": LIMITS,
        "host": host,
        "estimated_artifact_bytes": estimated_artifact,
        "blockers": blockers,
        "pass": not blockers,
    }
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    write_json(EVIDENCE / "PREFLIGHT.json", report)
    return report


def append_csv(path: Path, fieldnames, row: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        if fresh:
            writer.writeheader()
        writer.writerow({key: row.get(key) for key in fieldnames})


def summarize_episodes(boundary: int, result: dict) -> dict:
    rows = result["episodes"]
    n = len(rows)
    def rate(key):
        return sum(bool(r[key]) for r in rows) / n
    return {
        "training_steps": boundary,
        "episodes": n,
        "success_rate": rate("success"),
        "native_collision_rate": rate("collision"),
        "timeout_rate": rate("timeout"),
        "unsafe_event_rate": rate("unsafe_episode"),
        "clean_success_rate": rate("clean_success"),
        "geometric_overlap_episode_rate": sum(r["geometric_overlap_steps"] > 0 for r in rows) / n,
        "mean_minimum_clearance_m": sum(r["minimum_clearance_m"] for r in rows) / n,
        "mean_discomfort_seconds": sum(r["discomfort_seconds"] for r in rows) / n,
        "mean_normalized_goal_progress": sum(r["normalized_goal_progress"] for r in rows) / n,
        "mean_navigation_seconds_success_only": (
            sum(r["navigation_seconds"] for r in rows if r["navigation_seconds"] is not None)
            / max(1, sum(r["success"] for r in rows))
            if any(r["success"] for r in rows) else None),
        "mean_path_efficiency_success_only": (
            sum(r["path_efficiency"] for r in rows if r["path_efficiency"] is not None)
            / max(1, sum(r["success"] for r in rows))
            if any(r["success"] for r in rows) else None),
        "environment_steps": result["environment_steps"],
        "rollout_seconds": result.get("rollout_seconds"),
        "wall_seconds": result["wall_seconds"],
        "checkpoint_step": result["checkpoint_step"],
        "evaluation_mode": result.get("evaluation_mode"),
    }


def retain_checkpoints():
    """Keep only the current linked full bundle; policy evidence lives under evidence/policies/."""
    link = RUN / "checkpoint_link.json"
    if not link.is_file():
        return []
    current_path, _ = checkpoint_link(RUN)
    identity = read_json(RUN / "run.json")["identity"]
    removed = []
    for directory in sorted((RUN / "checkpoints").glob("step_*")):
        if not directory.is_dir():
            continue
        verified_checkpoint(directory, identity)
        if directory.resolve() == current_path.resolve():
            continue
        shutil.rmtree(directory)
        removed.append(directory.name)
    return removed


def archive_policy_artifact(boundary: int):
    path, cursor = checkpoint_link(RUN)
    assert cursor["step"] == boundary
    dest = EVIDENCE / "policies" / f"step_{boundary:012d}"
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("model.zip", "checkpoint.json"):
        target = dest / name
        if not target.exists():
            shutil.copy2(path / name, target)
    meta = {
        "training_steps": boundary,
        "source_checkpoint": path.relative_to(RUN).as_posix(),
        "model_sha256": file_sha256(dest / "model.zip"),
        "checkpoint_json_sha256": file_sha256(dest / "checkpoint.json"),
        "cursor": cursor,
    }
    write_json(dest / "policy_artifact.json", meta)
    return meta


def write_svg_line(path: Path, title: str, xs, ys, xlabel: str, ylabel: str):
    width, height = 720, 420
    pad = 60
    path.parent.mkdir(parents=True, exist_ok=True)
    if not xs:
        path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
                        f'<text x="20" y="40">{title}: no data</text></svg>\n', encoding="utf-8")
        return
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    if max_x == min_x:
        max_x += 1
    if max_y == min_y:
        max_y += 1.0

    def sx(x):
        return pad + (x - min_x) / (max_x - min_x) * (width - 2 * pad)

    def sy(y):
        return height - pad - (y - min_y) / (max_y - min_y) * (height - 2 * pad)

    points = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in zip(xs, ys))
    circles = "".join(
        f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="3.5" fill="#1f4e79"/>' for x, y in zip(xs, ys)
    )
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">
  <rect width="100%" height="100%" fill="#ffffff"/>
  <text x="{width/2}" y="28" text-anchor="middle" font-family="Segoe UI, Arial" font-size="16">{title}</text>
  <line x1="{pad}" y1="{height-pad}" x2="{width-pad}" y2="{height-pad}" stroke="#333"/>
  <line x1="{pad}" y1="{pad}" x2="{pad}" y2="{height-pad}" stroke="#333"/>
  <polyline fill="none" stroke="#1f4e79" stroke-width="2" points="{points}"/>
  {circles}
  <text x="{width/2}" y="{height-18}" text-anchor="middle" font-family="Segoe UI, Arial" font-size="12">{xlabel}</text>
  <text x="18" y="{height/2}" transform="rotate(-90 18,{height/2})" text-anchor="middle" font-family="Segoe UI, Arial" font-size="12">{ylabel}</text>
</svg>
'''
    path.write_text(svg, encoding="utf-8")


def execute(preflight_report: dict, *, continuation: bool = False) -> dict:
    global WALL_LIMIT_S, CHUNK
    block_network()
    if not preflight_report["pass"]:
        raise RuntimeError(f"Preflight failed: {preflight_report['blockers']}")
    config = Config.load(CONFIG_PATH)
    panels = build_panels(config)
    # Do not create RUN itself: train() requires a nonexistent root for a fresh start.
    RUN.parent.mkdir(parents=True, exist_ok=True)
    if RUN.exists() and not (RUN / "run.json").is_file():
        raise RuntimeError(f"Incomplete run directory without run.json: {RUN}")
    if continuation and not (RUN / "checkpoint_link.json").is_file():
        raise RuntimeError("Continuation requires a verified checkpoint_link.json")
    BUDGET.mkdir(parents=True, exist_ok=True)
    resume_operations = 0
    checkpoint_publications = 0
    process_restarts = 1
    if continuation:
        WALL_LIMIT_S = CONTINUATION_WALL_LIMIT_S
        CHUNK = CONTINUATION_CHUNK
        migration = migrate_reconstruction_ceiling(BUDGET, LIMITS["reconstruction"])
        write_json(EVIDENCE / "RECONSTRUCTION_CEILING_AMENDMENT.json", {
            "authorized_by": "user Phase 2A exact continuation from 21k",
            "previous_ceiling": 1000,
            "new_ceiling": 2000,
            "no_counter_reset": True,
            "journal_migration": migration,
        })
        write_json(EVIDENCE / "CONTINUATION_AUTHORIZATION.json", {
            "authorized_by": "user Phase 2A exact continuation from 21k",
            "from_checkpoint_steps": checkpoint_link(RUN)[1]["step"],
            "remaining_interaction_caps_from_journal": True,
            "new_active_wall_seconds": CONTINUATION_WALL_LIMIT_S,
            "segment_targets": list(EVAL_SEGMENTS),
            "skip_completed_eval": [10000],
            "wall_margin_seconds": WALL_MARGIN_S,
            "protocol_unchanged": "phase-02a-native-exploratory-v1",
            "reconstruction_ceiling": LIMITS["reconstruction"],
            "no_budget_reset": True,
            "strategy": "eval-boundary segments; one restore per train_until; in-segment checkpoint publish without restore",
        })
    journal = BudgetJournal(BUDGET, LIMITS)
    config_file = EVIDENCE / "native-phase2a.resolved.json"
    write_json(config_file, asdict(config))
    if not continuation:
        write_json(EVIDENCE / "NATIVE_PROTOCOL_FREEZE.json", {
            "freeze_id": "phase-02a-native-exploratory-v1",
            "authorized_by": "user Phase 2A instruction",
            "reward": "native",
            "environment": "CrowdNav H10",
            "sac_profile": "explicit-sb3-2.9",
            "training_seed": 1,
            "horizon": 100000,
            "device": "cpu",
            "threads": 1,
            "evaluation": {
                "boundaries": list(EVAL_BOUNDARIES),
                "episodes_per_boundary": 20,
                "panel_seed": 983117,
                "start_case": 0,
                "cases": list(range(20)),
                "mode": "policy_only",
                "max_interactions": 16000,
            },
            "independent_unsafe_event": "native_collision OR post_overlap",
            "event_contract": "cardx-endpoint-events-v1",
            "limits": LIMITS,
            "wall_seconds": WALL_LIMIT_S,
            "rss_warn_bytes": RSS_WARN,
            "rss_hard_bytes": RSS_HARD,
            "config_sha256": file_sha256(CONFIG_PATH),
            "preflight_identity": preflight_report["identity_preview"],
            "confirmatory_thresholds_frozen": False,
        })

    session = LearnerSession(RUN, config_file, panels)
    wall_started = time.perf_counter()
    resource_rows = []
    learning_rows = []
    episode_fields = [
        "training_steps", "episode_index", "scenario_case", "effective_seed",
        "initial_state_sha256", "initial_observation_sha256", "success", "collision", "timeout",
        "unsafe_episode", "clean_success", "geometric_overlap_steps", "minimum_clearance_m",
        "discomfort_seconds", "normalized_goal_progress", "navigation_seconds", "path_efficiency",
        "steps", "simulator_return",
    ]
    curve_path = PHASE / "NATIVE_LEARNING_CURVE.csv"
    episode_path = PHASE / "NATIVE_EPISODE_RESULTS.csv"
    resource_path = PHASE / "NATIVE_RESOURCE_PROFILE.csv"
    checkpoint_register = PHASE / "CHECKPOINT_REGISTER.csv"
    stop_reason = None
    completed_boundary = 0
    events_path = EVIDENCE / "eval_events.jsonl"
    if events_path.exists() and not continuation:
        events_path.unlink()

    budget_state = journal.snapshot()
    remaining = budget_state["remaining"]
    if min(remaining.values()) < 0:
        raise RuntimeError(f"Phase 2A budget journal is inconsistent: {budget_state}")
    attempt_id = f"P02A-native-seed1-{len(budget_state['settlements']) + len(budget_state['unknown_reserved']) + 1:02d}"
    # Single reservation for this process, capped by remaining authorized budget.
    with journal.reserve(
        attempt_id,
        maxima=remaining,
        metadata={
            "device": "cpu", "seed": 1, "reward": "native",
            "config_sha256": file_sha256(CONFIG_PATH),
            "protocol": "phase-02a-native-exploratory-v1",
            "attempt_id": attempt_id,
            "prior_attempted": budget_state["attempted"],
            "continuation": continuation,
            "wall_seconds_authorized": WALL_LIMIT_S,
            "chunk_steps": CHUNK,
        },
        scratch=None,
    ) as attempt:
        current = 0
        if (RUN / "checkpoint_link.json").is_file():
            path, cursor = checkpoint_link(RUN)
            verified_checkpoint(path, read_json(RUN / "run.json")["identity"])
            current = cursor["step"]
            completed_boundary = current

        def run_eval(boundary: int):
            nonlocal completed_boundary
            enforce_resources(wall_started=wall_started, label=f"before_eval_{boundary}")
            events = []
            result = session.evaluate_fixed(
                frozen=True,
                event_sink=lambda event: events.append(event),
            )
            with events_path.open("a", encoding="utf-8", newline="\n") as handle:
                for event in events:
                    handle.write(json.dumps({"training_steps": boundary, **event}, allow_nan=False) + "\n")
            summary = summarize_episodes(boundary, result)
            learning_rows.append(summary)
            append_csv(curve_path, list(summary.keys()), summary)
            for index, row in enumerate(result["episodes"]):
                append_csv(episode_path, episode_fields, {
                    "training_steps": boundary, "episode_index": index, **row,
                })
            policy_meta = archive_policy_artifact(boundary)
            path, cursor = session.save()
            removed = retain_checkpoints()
            if removed:
                write_json(EVIDENCE / f"pruned_after_{boundary}.json", {"removed": removed})
            append_csv(checkpoint_register, [
                "training_steps", "checkpoint_dir", "cursor_head", "policy_model_sha256",
                "status",
            ], {
                "training_steps": boundary,
                "checkpoint_dir": path.relative_to(RUN).as_posix(),
                "cursor_head": cursor["head"],
                "policy_model_sha256": policy_meta["model_sha256"],
                "status": "eval_boundary_verified",
            })
            completed_boundary = boundary
            snap = enforce_resources(wall_started=wall_started, label=f"after_eval_{boundary}")
            row = {
                "event": "eval", "training_steps": boundary,
                "environment_steps": result["environment_steps"],
                "optimizer_updates": 0,
                "checkpoint_seconds": 0.0,
                "wall_seconds": result["wall_seconds"],
                "cpu_seconds": result["process_cpu_seconds"],
                "peak_working_set_bytes": snap["peak_working_set_bytes"],
                "working_set_bytes": snap["working_set_bytes"],
                "available_ram_bytes": snap["available_ram_bytes"],
                "run_bytes": snap["run_bytes"],
                "free_disk_bytes": snap["free_disk_bytes"],
                "rss_warning": snap["rss_warning"],
            }
            resource_rows.append(row)
            append_csv(resource_path, list(row.keys()), row)
            write_json(EVIDENCE / f"eval_{boundary:012d}.json", {
                "summary": summary, "receipt": {k: v for k, v in result.items() if k != "episodes"},
                "policy": policy_meta,
            })

        try:
            while True:
                evaluated = {b for b in EVAL_BOUNDARIES if (EVIDENCE / f"eval_{b:012d}.json").is_file()}
                if current in EVAL_BOUNDARIES and current not in evaluated:
                    run_eval(current)
                    evaluated.add(current)
                if current >= config.steps:
                    break
                if continuation:
                    upcoming = [b for b in EVAL_SEGMENTS if b > current]
                    if not upcoming:
                        break
                    target = upcoming[0]
                else:
                    target = min(config.steps, current + CHUNK)
                    next_eval = next((b for b in EVAL_BOUNDARIES if b > current), config.steps)
                    target = min(target, next_eval)
                enforce_resources(wall_started=wall_started, label=f"before_train_{target}")
                wall_remaining = WALL_LIMIT_S - (time.perf_counter() - wall_started)
                if wall_remaining < WALL_MARGIN_S:
                    stop_reason = "insufficient_wall_margin_before_chunk"
                    break
                if current > 0:
                    resume_operations += 1
                recon_at_resume = attempt.used["reconstruction"]
                train_receipt = session.train_until(target)
                recon_this_resume = attempt.used["reconstruction"] - recon_at_resume
                start_step = train_receipt["start_step"]
                end_step = train_receipt["end_step"]
                pubs = 0
                step = start_step
                while step < end_step:
                    step = min(end_step, (step // config.checkpoint_every + 1) * config.checkpoint_every)
                    pubs += 1
                checkpoint_publications += pubs
                current = end_step
                completed_boundary = current
                removed = retain_checkpoints()
                if removed:
                    write_json(EVIDENCE / f"pruned_after_{current}.json", {"removed": removed})
                snap = enforce_resources(wall_started=wall_started, label=f"after_prune_{current}")
                row = {
                    "event": "train_segment" if continuation else "train_chunk",
                    "training_steps": current,
                    "environment_steps": train_receipt["environment_steps"],
                    "optimizer_updates": train_receipt["optimizer_updates"],
                    "checkpoint_seconds": train_receipt["checkpoint_seconds"],
                    "wall_seconds": train_receipt["wall_seconds"],
                    "cpu_seconds": train_receipt["process_cpu_seconds"],
                    "peak_working_set_bytes": snap["peak_working_set_bytes"],
                    "working_set_bytes": snap["working_set_bytes"],
                    "available_ram_bytes": snap["available_ram_bytes"],
                    "run_bytes": snap["run_bytes"],
                    "free_disk_bytes": snap["free_disk_bytes"],
                    "rss_warning": snap["rss_warning"],
                    "resume_operations_cumulative": resume_operations,
                    "reconstruction_steps_this_resume": recon_this_resume,
                    "checkpoint_publications_this_segment": pubs,
                }
                resource_rows.append(row)
                append_csv(resource_path, list(row.keys()), row)
        except BudgetExceeded as error:
            stop_reason = str(error)
            # Publish whatever is already linked; do not invent a new boundary.
            if (RUN / "checkpoint_link.json").is_file():
                path, cursor = checkpoint_link(RUN)
                verified_checkpoint(path, read_json(RUN / "run.json")["identity"])
                current = cursor["step"]
                completed_boundary = current
                retain_checkpoints()

    write_json(EVIDENCE / "PANEL_REGISTER.json", panels.document())
    if learning_rows:
        write_svg_line(
            PHASE / "figures" / "native_learning_success.svg",
            "Native exploratory success rate",
            [r["training_steps"] for r in learning_rows],
            [r["success_rate"] for r in learning_rows],
            "Training steps", "Success rate",
        )
        write_svg_line(
            PHASE / "figures" / "native_learning_unsafe.svg",
            "Native exploratory unsafe-event rate",
            [r["training_steps"] for r in learning_rows],
            [r["unsafe_event_rate"] for r in learning_rows],
            "Training steps", "Unsafe-event rate",
        )
    if resource_rows:
        write_svg_line(
            PHASE / "figures" / "native_resource_rss.svg",
            "Phase 2A working set",
            [r["training_steps"] for r in resource_rows],
            [(r["working_set_bytes"] or 0) / (1 << 30) for r in resource_rows],
            "Training steps", "Working set (GiB)",
        )
        write_svg_line(
            PHASE / "figures" / "native_resource_run_bytes.svg",
            "Phase 2A run artifact growth",
            [r["training_steps"] for r in resource_rows],
            [r["run_bytes"] / (1 << 30) for r in resource_rows],
            "Training steps", "Run bytes (GiB)",
        )

    final_host = host_snapshot()
    evaluated = {b for b in EVAL_BOUNDARIES if (EVIDENCE / f"eval_{b:012d}.json").is_file()}
    if (RUN / "checkpoint_link.json").is_file():
        current = checkpoint_link(RUN)[1]["step"]
        completed_boundary = max(completed_boundary, current)
    recon_after = 0
    if (BUDGET / "attempts.jsonl").is_file():
        recon_after = journal.snapshot()["attempted"]["reconstruction"]
    outcome = {
        "phase": "2A",
        "continuation": continuation,
        "status": "completed_horizon" if completed_boundary >= config.steps and stop_reason is None
        and set(EVAL_BOUNDARIES) <= evaluated else "stopped_partial",
        "completed_training_steps": completed_boundary,
        "target_training_steps": config.steps,
        "stop_reason": stop_reason,
        "eval_boundaries_completed": sorted(evaluated),
        "learning_curve_rows": learning_rows,
        "budget_snapshot": journal.snapshot(),
        "host_final": final_host,
        "active_wall_seconds": time.perf_counter() - wall_started,
        "wall_limit_seconds": WALL_LIMIT_S,
        "chunk_steps": CHUNK,
        "process_restarts": process_restarts,
        "resume_operations": resume_operations,
        "checkpoint_publications": checkpoint_publications,
        "reconstruction_attempted_total": recon_after,
        "reconstruction_ceiling": LIMITS["reconstruction"],
        "git_head": preflight_report["git_head"],
        "identity": read_json(RUN / "run.json")["identity"] if (RUN / "run.json").is_file() else None,
    }
    write_json(EVIDENCE / "EXECUTION_SUMMARY.json", outcome)
    return outcome


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("preflight", "execute", "continue", "all"))
    args = parser.parse_args()
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    if args.command in {"preflight", "all"}:
        report = preflight()
        print(json.dumps({"preflight_pass": report["pass"], "blockers": report["blockers"]}, indent=2))
        if args.command == "preflight":
            raise SystemExit(0 if report["pass"] else 2)
    else:
        report = json.loads((EVIDENCE / "PREFLIGHT.json").read_text(encoding="utf-8"))
    if args.command in {"execute", "continue", "all"}:
        if args.command == "continue":
            # Re-validate source/runtime before consuming more budget.
            report = preflight()
            if not report["pass"]:
                print(json.dumps({"preflight_pass": False, "blockers": report["blockers"]}, indent=2))
                raise SystemExit(2)
        outcome = execute(report, continuation=(args.command == "continue"))
        print(json.dumps({
            "status": outcome["status"],
            "continuation": outcome.get("continuation"),
            "completed_training_steps": outcome["completed_training_steps"],
            "eval_boundaries_completed": outcome["eval_boundaries_completed"],
            "stop_reason": outcome["stop_reason"],
            "active_wall_seconds": outcome["active_wall_seconds"],
        }, indent=2))
        raise SystemExit(0 if outcome["status"] == "completed_horizon" else 3)


if __name__ == "__main__":
    main()
