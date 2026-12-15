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
from cardx.h4.integration import make_modular_event_aware_from_artifact  # noqa: E402
from cardx.resources import BudgetJournal  # noqa: E402
from cardx.run import deterministic_cpu  # noqa: E402
from cardx.recording import checkpoint_link  # noqa: E402
from cardx.transitions import read_json, write_json  # noqa: E402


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
    if auth.get("execution_mode") != "LIVE_SMOKE":
        raise SystemExit("eval worker requires LIVE_SMOKE")

    cfg = auth["candidate_configs"][args.candidate_id]
    cand_root = args.run_root / "candidates" / args.candidate_id
    directory, cursor = checkpoint_link(cand_root)
    identity = read_json(cand_root / "run.json")["identity"]
    if int(cursor["step"]) != int(args.train_age):
        raise SystemExit(f"checkpoint age mismatch {cursor['step']} != {args.train_age}")

    art = cfg.get("modular_artifact") or auth.get("modular_artifact")
    by = (auth.get("modular_by_candidate") or {}).get(args.candidate_id) or {}
    expected_identity = by.get("identity") or auth.get("modular_reward_identity")
    reward = make_modular_event_aware_from_artifact(
        art, expected_identity=expected_identity, allow_archive_only=True
    )
    model = load_frozen_model(directory, identity)
    from cardx.files import file_sha256

    model_sha = file_sha256(directory / "model.zip")

    limits = dict(auth["interaction_limits"])
    journal_path = args.run_root / "budget" / "attempts.jsonl"
    create_journal = not (journal_path.is_file() and journal_path.stat().st_size > 0)
    journal = BudgetJournal(
        args.run_root / "budget",
        limits,
        create=create_journal,
        sealed_authorization=auth,
    )
    seed = int(cfg["scenario"]["validation_seed"])
    start_case = 0 if args.kind == "development" else 10_000
    with deterministic_cpu(1):
        with journal.reserve(
            args.attempt_id,
            maxima={
                "train_probe": 0,
                "development": int(args.development_budget),
                "reconstruction": 0,
            },
            metadata={
                "purpose": f"integrated_live_smoke_{args.kind}",
                "candidate": args.candidate_id,
                "kind": args.kind,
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
            # evaluate with frozen=True returns (rows, seconds)
            if isinstance(rows, tuple):
                rows, _ = rows
            attempt.used["development"] = int(args.episodes) * 200
            attempt.mark_committed(development=min(attempt.used["development"], int(args.development_budget)))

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
        "model_sha256": model_sha,
        "rows": rows,
        "reward_id": reward.reward_id,
        "executable_sha256": expected_identity.get("composer_sha256") if expected_identity else None,
    }
    write_json(args.receipt, receipt)
    print(json.dumps({"ok": True, "clean": clean, "unsafe": unsafe, "kind": args.kind}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
