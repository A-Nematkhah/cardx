"""Fresh-process development/verification evaluation worker."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from time import perf_counter, process_time, time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.checkpoint import load_frozen_model  # noqa: E402
from cardx.evaluation import NORMALIZED_GOAL_PROGRESS_UNITS, evaluate  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.h4.integration import make_modular_event_aware_from_artifact  # noqa: E402
from cardx.resources import BudgetJournal  # noqa: E402
from cardx.scenarios import CASE_SIZES, MAX_SEED, OFFSETS  # noqa: E402
from cardx.run import deterministic_cpu  # noqa: E402
from cardx.recording import checkpoint_link  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

EPISODE_MAX_STEPS = 200
RECEIPT_SCHEMA = "cardx-integrated-evaluation-v1"


def canonical_episode_rows(rows, scenario_ids):
    """Keep actual reset identities and distinguish native and clean outcomes."""
    episodes = []
    seen = set()
    if scenario_ids is not None and len(scenario_ids) != len(rows):
        raise ValueError("scenario registry count does not match evaluation rows")
    for index, row in enumerate(rows):
        identity = (row["scenario_case"], row["effective_seed"])
        if identity in seen:
            raise ValueError("repeated actual evaluation case and seed")
        seen.add(identity)
        if any(len(row[key]) != 64 for key in ("initial_state_sha256", "initial_observation_sha256")):
            raise ValueError("missing evaluation reset digest")
        unsafe = bool(row["unsafe_episode"] or row["collision"] or row["geometric_overlap_steps"] > 0)
        episodes.append({
            **row, "registry_index": index,
            "registry_scenario_id": scenario_ids[index] if scenario_ids is not None else None,
            "native_success": bool(row["success"]), "native_collision": bool(row["collision"]),
            "geometric_unsafe": row["geometric_overlap_steps"] > 0,
            "unsafe_episode": unsafe, "clean_success": bool(row["success"]) and not unsafe,
            "episode_clean_success": bool(row["success"]) and not unsafe,
        })
    return episodes


def resolve_eval_scenario(auth: dict, cfg: dict, *, kind: str) -> dict:
    """Resolve development vs verification seeds/registries from sealed authorization."""
    scenario = dict(cfg.get("scenario") or {})
    if kind == "development":
        registry = auth.get("development_scenario_registry") or {}
        seed = int(
            scenario.get("validation_seed")
            or registry.get("seed")
            or 0
        )
        start_case = int(scenario.get("development_start_case") or registry.get("start_case") or 0)
        panel_id = scenario.get("development_panel_id") or registry.get("panel_id")
        scenario_ids = scenario.get("development_scenario_ids") or registry.get("scenario_ids")
        if not panel_id:
            raise SystemExit("missing development scenario registry binding")
        if seed <= 0:
            raise SystemExit("missing development validation_seed")
        return {
            "seed": seed,
            "start_case": start_case,
            "panel_id": panel_id,
            "scenario_ids": scenario_ids,
            "kind": kind,
        }
    if kind == "verification":
        registry = auth.get("verification_scenario_registry") or {}
        seed = int(
            scenario.get("verification_seed")
            or registry.get("seed")
            or 0
        )
        start_case = int(
            scenario.get("verification_start_case", registry.get("start_case", 0))
        )
        panel_id = scenario.get("verification_panel_id") or registry.get("panel_id")
        scenario_ids = scenario.get("verification_scenario_ids") or registry.get("scenario_ids")
        if not panel_id:
            raise SystemExit("missing verification scenario registry binding")
        if seed <= 0:
            raise SystemExit("missing verification_seed")
        # Must not silently reuse development seed.
        dev_seed = int(scenario.get("validation_seed") or (auth.get("development_scenario_registry") or {}).get("seed") or 0)
        if seed == dev_seed:
            raise SystemExit("verification_seed must differ from development validation_seed")
        return {
            "seed": seed,
            "start_case": start_case,
            "panel_id": panel_id,
            "scenario_ids": scenario_ids,
            "kind": kind,
        }
    raise SystemExit(f"unknown eval kind {kind}")


def require_reserved_panel(auth, cfg, selected, episodes):
    from cardx.h2.contracts import DEV_EPISODES, VERIFY_EPISODES
    from cardx.integrated.h15_qualification_contract import development_episodes_for_child
    from cardx.scenarios import Reservation, check_isolation

    panels = {}
    dev_count = development_episodes_for_child(auth, DEV_EPISODES)
    for kind, role, count in (("development", "development", dev_count), ("verification", "validation", VERIFY_EPISODES)):
        panel = selected if selected["kind"] == kind else resolve_eval_scenario(auth, cfg, kind=kind)
        if not 0 <= panel["start_case"] < panel["start_case"] + count <= CASE_SIZES["val"]:
            raise ValueError(f"{kind} panel wraps simulator cases")
        if selected["kind"] == kind and episodes != count:
            raise ValueError(f"{kind} requires {count} episodes")
        panels[role] = [Reservation("val", panel["seed"], panel["start_case"], count, CASE_SIZES["val"])]
    panels["train"] = []
    for candidate in auth["candidate_configs"].values():
        scenario = candidate["scenario"]
        first = int(scenario.get("train_start_case", 0))
        seed, resets = int(scenario["train_env_seed"]), int(candidate["horizon"]) + 1
        if not 0 <= first < first + resets <= CASE_SIZES["train"] or seed + first + resets + OFFSETS["train"] - 1 > MAX_SEED:
            raise ValueError("training panel may wrap or exceed the effective seed range")
        panels["train"].append(Reservation("train", seed, first, resets, CASE_SIZES["train"]))
    check_isolation(panels)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--train-age", type=int, required=True)
    parser.add_argument("--episodes", type=int, required=True)
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument("--development-budget", type=int, required=True)
    parser.add_argument("--kind", choices=("development", "verification"), required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--checkpoint-digest", default="")
    args = parser.parse_args(argv)

    t0 = perf_counter()
    cpu0 = process_time()
    auth = json.loads(args.authorization.read_text(encoding="utf-8"))
    from cardx.integrated.live_driver import claim_worker_dispatch, require_gen1_worker_launch

    require_gen1_worker_launch(auth, args.run_root)
    if args.kind == "verification" and auth.get("independent_verification_authorized") is False:
        raise SystemExit("Independent verification is outside the authorized scope")
    expected_dispatch = {
        "candidate_id": args.candidate_id, "train_age": args.train_age,
        "episodes": args.episodes, "kind": args.kind,
    }
    if args.checkpoint_digest:
        expected_dispatch["checkpoint_digest"] = args.checkpoint_digest
    claim_worker_dispatch(args.run_root, args.attempt_id, expected_dispatch, {
        "train_probe": 0, "development": args.development_budget, "reconstruction": 0,
    })

    cfg = auth["candidate_configs"][args.candidate_id]
    cand_root = args.run_root / "candidates" / args.candidate_id
    directory, cursor = checkpoint_link(cand_root)
    identity = read_json(cand_root / "run.json")["identity"]
    from cardx.environment_profile import H10, environment_contract

    profile = cfg["config"].get("environment_profile", H10)
    if identity.get("environment_contract") != (None if profile == H10 else environment_contract(profile)):
        raise SystemExit("Authorized evaluation environment disagrees with checkpoint")
    if int(cursor["step"]) != int(args.train_age):
        raise SystemExit(f"checkpoint age mismatch {cursor['step']} != {args.train_age}")

    link = read_json(cand_root / "checkpoint_link.json")
    actual_ckpt_digest = link["checkpoint_sha256"]
    if file_sha256(directory / "checkpoint.json") != actual_ckpt_digest:
        raise SystemExit("loaded checkpoint digest mismatch vs link")
    model_sha = file_sha256(directory / "model.zip")
    expected = str(args.checkpoint_digest or "").strip()
    if args.kind == "verification":
        if not expected or len(expected) != 64:
            raise SystemExit("verification requires --checkpoint-digest bound to finalist")
        if expected != actual_ckpt_digest:
            raise SystemExit(
                f"checkpoint digest mismatch expected={expected} actual={actual_ckpt_digest}"
            )
    elif expected and expected != actual_ckpt_digest:
        raise SystemExit(
            f"checkpoint digest mismatch expected={expected} actual={actual_ckpt_digest}"
        )

    art = cfg.get("modular_artifact") or auth.get("modular_artifact")
    by = (auth.get("modular_by_candidate") or {}).get(args.candidate_id) or {}
    expected_identity = by.get("identity") or auth.get("modular_reward_identity")
    if not expected_identity:
        raise SystemExit("missing reward identity binding")
    reward = make_modular_event_aware_from_artifact(
        art, expected_identity=expected_identity, allow_archive_only=True
    )
    if reward.reward_id != cfg.get("reward_id") and cfg.get("reward_id") is not None:
        raise SystemExit("reward_id mismatch vs candidate config")
    if expected_identity.get("composer_sha256") != cfg.get("reward_sha256") and cfg.get("reward_sha256"):
        raise SystemExit("reward_sha256 mismatch vs candidate config")

    resolved = resolve_eval_scenario(auth, cfg, kind=args.kind)
    require_reserved_panel(auth, cfg, resolved, args.episodes)
    if __package__:
        from ._integrated_live_segment_worker import WallGuard
    else:
        from _integrated_live_segment_worker import WallGuard

    guard = WallGuard(t0, auth, args.run_root)
    guard()
    model = load_frozen_model(directory, identity)
    guard()

    limits = dict(auth["interaction_limits"])
    journal_path = args.run_root / "budget" / "attempts.jsonl"
    create_journal = not (journal_path.is_file() and journal_path.stat().st_size > 0)
    journal = BudgetJournal(
        args.run_root / "budget",
        limits,
        create=create_journal,
        sealed_authorization=auth,
    )
    snap = journal.snapshot()
    if args.attempt_id in snap.get("settlements", {}) or args.attempt_id in snap.get("unknown_reserved", {}):
        raise SystemExit(
            f"attempt already present in journal (no automatic retry): {args.attempt_id}"
        )

    seed = int(resolved["seed"])
    start_case = int(resolved["start_case"])
    charged = int(args.episodes) * EPISODE_MAX_STEPS
    if charged != args.development_budget:
        raise SystemExit("development budget must match the conservative panel charge")

    with deterministic_cpu(1):
        with journal.reserve(
            args.attempt_id,
            maxima={
                "train_probe": 0,
                "development": int(args.development_budget),
                "reconstruction": 0,
            },
            metadata={
                "purpose": f"integrated_live_{args.kind}",
                "candidate": args.candidate_id,
                "kind": args.kind,
                "checkpoint_digest": actual_ckpt_digest,
                "model_sha256": model_sha,
                "panel_id": resolved["panel_id"],
                "eval_seed": seed,
                "start_case": start_case,
            },
            scratch=args.run_root,
            runtime_guard=guard,
            startup_wall=perf_counter() - t0,
            startup_cpu=process_time() - cpu0,
            durable_progress=True,
            charge_full=("development",),
        ) as attempt:
            rows = evaluate(
                model,
                seed,
                int(args.episodes),
                start_case=start_case,
                frozen=True,
                capture_events=True,
                **({"environment_profile": profile} if profile != H10 else {}),
                **({"development_spec": reward.spec}
                   if args.kind == "development" and auth.get("evolution_contract") else {}),
            )
            if isinstance(rows, tuple):
                rows, _ = rows
            if len(rows) != int(args.episodes):
                raise SystemExit(f"scenario_count mismatch {len(rows)} != {args.episodes}")

            physical_steps = sum(row["steps"] for row in rows)
            if physical_steps != attempt.used["development"]:
                raise ValueError("Evaluation rows disagree with metered physical steps")
            attempt.mark_committed(development=physical_steps)
            rows = canonical_episode_rows(rows, resolved.get("scenario_ids"))
            if any((row["scenario_case"], row["effective_seed"]) != (start_case + i, seed + start_case + i)
                   for i, row in enumerate(rows)):
                raise SystemExit("actual reset identity differs from the authorized panel")
            unsafe = sum(row["unsafe_episode"] for row in rows)
            clean = sum(row["clean_success"] for row in rows)
            guard()
            guard.check_disk()

            receipt = {
                "receipt_schema": RECEIPT_SCHEMA,
                "candidate_id": args.candidate_id,
                "train_age": int(args.train_age),
                "kind": args.kind,
                "clean": int(clean),
                "unsafe": int(unsafe),
                "episodes": int(args.episodes),
                "scenario_count": len(rows),
                "checkpoint_directory": str(directory),
                "checkpoint_digest": actual_ckpt_digest,
                "model_sha256": model_sha,
                "expected_checkpoint_digest": expected or None,
                "physical_evaluation_steps": int(physical_steps),
                "charged_evaluation_interactions": int(charged),
                "peak_rss_bytes": guard.peak_rss,
                "disk_bytes": guard.peak_disk,
                "rows": rows,
                "progress_units": NORMALIZED_GOAL_PROGRESS_UNITS,
                "authorization_sha256": auth["authorization_sha256"],
                "evaluated_epoch_seconds": time(),
                "reward_id": reward.reward_id,
                "executable_sha256": expected_identity.get("composer_sha256") if expected_identity else None,
                "reward_spec_sha256": by.get("spec_sha256") or expected_identity.get("spec_sha256"),
                "scenario_panel_id": resolved["panel_id"],
                "eval_seed": seed,
                "start_case": start_case,
                "attempt_id": args.attempt_id,
            }
            write_json(args.receipt, receipt)
            attempt.receipt_sha256 = file_sha256(args.receipt)
    print(
        json.dumps(
            {
                "ok": True,
                "clean": clean,
                "unsafe": unsafe,
                "kind": args.kind,
                "eval_seed": seed,
                "start_case": start_case,
                "physical_evaluation_steps": physical_steps,
                "charged_evaluation_interactions": charged,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
