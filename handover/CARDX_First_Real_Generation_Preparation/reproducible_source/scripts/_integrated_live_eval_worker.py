"""Fresh-process development/verification evaluation worker."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.auth_seal import verify_authorization_digest  # noqa: E402
from cardx.checkpoint import load_frozen_model  # noqa: E402
from cardx.evaluation import evaluate  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.h4.integration import make_modular_event_aware_from_artifact  # noqa: E402
from cardx.resources import BudgetJournal  # noqa: E402
from cardx.run import deterministic_cpu  # noqa: E402
from cardx.recording import checkpoint_link  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402

EPISODE_MAX_STEPS = 200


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

    auth = json.loads(args.authorization.read_text(encoding="utf-8"))
    verify_authorization_digest(auth)
    if auth.get("execution_mode") not in ("LIVE_SMOKE", "LIVE_SCIENTIFIC_PILOT"):
        raise SystemExit("eval worker requires sealed live execution_mode")

    cfg = auth["candidate_configs"][args.candidate_id]
    cand_root = args.run_root / "candidates" / args.candidate_id
    directory, cursor = checkpoint_link(cand_root)
    identity = read_json(cand_root / "run.json")["identity"]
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

    scenario = cfg.get("scenario") or {}
    if not scenario.get("development_panel_id") and args.kind == "development":
        raise SystemExit("missing development scenario registry binding")
    if args.kind == "verification" and not scenario.get("validation_seed"):
        raise SystemExit("missing verification scenario seed")

    model = load_frozen_model(directory, identity)

    limits = dict(auth["interaction_limits"])
    journal_path = args.run_root / "budget" / "attempts.jsonl"
    create_journal = not (journal_path.is_file() and journal_path.stat().st_size > 0)
    journal = BudgetJournal(
        args.run_root / "budget",
        limits,
        create=create_journal,
        sealed_authorization=auth,
    )
    # Fail closed on duplicate attempt: receipt recovery belongs to the dispatcher.
    snap = journal.snapshot()
    if args.attempt_id in snap.get("settlements", {}) or args.attempt_id in snap.get("unknown_reserved", {}):
        raise SystemExit(
            f"attempt already present in journal (no automatic retry): {args.attempt_id}"
        )

    seed = int(scenario["validation_seed"])
    start_case = 0 if args.kind == "development" else 10_000
    charged = int(args.episodes) * EPISODE_MAX_STEPS
    if charged > int(args.development_budget):
        raise SystemExit("conservative charge exceeds development budget")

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
            },
            scratch=args.run_root,
            durable_progress=True,
        ) as attempt:
            rows = evaluate(
                model,
                seed,
                int(args.episodes),
                start_case=start_case,
                frozen=True,
                event_sink=None,
            )
            if isinstance(rows, tuple):
                rows, _ = rows
            physical_steps = sum(int(r.get("steps") or 0) for r in rows)
            # Conservative budget enforcement (episode_max_steps per episode).
            attempt.used["development"] = charged
            attempt.mark_committed(development=min(charged, int(args.development_budget)))

    unsafe = sum(
        1
        for r in rows
        if r.get("unsafe_episode")
        or r.get("collision")
        or int(r.get("geometric_overlap_steps") or 0) > 0
    )
    clean = sum(
        1
        for r in rows
        if bool(r.get("success"))
        and not (
            r.get("unsafe_episode")
            or r.get("collision")
            or int(r.get("geometric_overlap_steps") or 0) > 0
        )
    )
    if len(rows) != int(args.episodes):
        raise SystemExit(f"scenario_count mismatch {len(rows)} != {args.episodes}")

    receipt = {
        "candidate_id": args.candidate_id,
        "train_age": int(args.train_age),
        "kind": args.kind,
        "clean": int(clean),
        "unsafe": int(unsafe),
        "episodes": int(args.episodes),
        "scenario_count": len(rows),
        "settlement_status": "complete",
        "checkpoint_directory": str(directory),
        "checkpoint_digest": actual_ckpt_digest,
        "model_sha256": model_sha,
        "expected_checkpoint_digest": expected or None,
        "physical_evaluation_steps": int(physical_steps),
        "charged_evaluation_interactions": int(charged),
        "rows": rows,
        "reward_id": reward.reward_id,
        "executable_sha256": expected_identity.get("composer_sha256") if expected_identity else None,
        "scenario_panel_id": scenario.get("development_panel_id"),
        "validation_seed": seed,
        "start_case": start_case,
        "attempt_id": args.attempt_id,
    }
    write_json(args.receipt, receipt)
    print(
        json.dumps(
            {
                "ok": True,
                "clean": clean,
                "unsafe": unsafe,
                "kind": args.kind,
                "physical_evaluation_steps": physical_steps,
                "charged_evaluation_interactions": charged,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
