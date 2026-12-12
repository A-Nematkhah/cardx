"""Phase 3B engineering smoke: Condition A vs B under hard resource limits (not scientific H1)."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import time
from pathlib import Path

import torch
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.checkpoint import PilotEnvironment, advance  # noqa: E402
from cardx.config import Config  # noqa: E402
from cardx.experience.bank import ExperienceBank  # noqa: E402
from cardx.experience.relabel import RelabelCache, RewardSpec  # noqa: E402
from cardx.experience.sb3_adapter import adapter_manifest, attach_shared_replay  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.learner import make_sac  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.reward import compile_numeric_reward  # noqa: E402
from cardx.transitions import write_json  # noqa: E402

PHASE = ROOT / "handover" / "phase_03b"
EVIDENCE = PHASE / "evidence"
BUDGET = EVIDENCE / "budget"
CONFIG_PATH = ROOT / "configs" / "phase3b-smoke.json"
ENV_CONTRACT = "crowdnav-h10-obs116-act2"


def _cfg():
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _simple_config(seed: int, steps: int) -> Config:
    return Config(
        seed=seed,
        steps=steps,
        checkpoint_every=max(steps, 1),
        shard_size=256,
        threads=1,
        validation_seed=983117,
        validation_episodes=1,
        validation_start_case=0,
        sac_profile="explicit-sb3-2.9",
    )


def _preflight(cfg: dict) -> dict:
    available, working, peak = memory_bytes()
    import shutil

    free_disk = shutil.disk_usage(ROOT).free
    blockers = []
    if available is not None and available < 2 << 30:
        blockers.append("available RAM < 2 GiB")
    if free_disk < 10 << 30:
        blockers.append("free disk < 10 GiB")
    donor = ROOT / cfg["donor_archive"]
    if not (donor / "manifest.json").is_file():
        blockers.append(f"missing donor archive {donor}")
    reward = ROOT / cfg["reward_file"]
    if not reward.is_file():
        blockers.append(f"missing reward {reward}")
    report = {
        "pass": not blockers,
        "blockers": blockers,
        "available_ram_bytes": available,
        "working_set_bytes": working,
        "peak_working_set_bytes": peak,
        "free_disk_bytes": free_disk,
        "limits": cfg["limits"],
        "config_sha256": file_sha256(CONFIG_PATH),
    }
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    write_json(EVIDENCE / "PREFLIGHT.json", report)
    return report


def _run_arm(name: str, cfg: dict, arm: dict, bank, spec: RewardSpec, reward_source: str, journal: BudgetJournal, rows: list):
    seed = int(arm["seed"])
    steps = int(arm["steps"])
    ratio = float(arm["shared_ratio"])
    reward_fn = compile_numeric_reward(reward_source)
    cache = RelabelCache(spec)
    attempt_id = f"P03B-smoke-{name}"
    # Reserve headroom for episode boundary bookkeeping; hard total still journal-limited.
    reserve_train = min(steps + 128, cfg["limits"]["train_probe"])
    wall0 = time.perf_counter()
    scratch = EVIDENCE / f"scratch_{name}"
    scratch.mkdir(parents=True, exist_ok=True)
    with journal.reserve(
        attempt_id,
        maxima={"train_probe": reserve_train, "development": 0, "reconstruction": 0},
        metadata={"arm": name, "seed": seed, "shared_ratio": ratio, "kind": "engineering_smoke"},
        scratch=scratch,
    ) as attempt:
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)

        def _factory():
            return Monitor(PilotEnvironment("train", seed, reward_fn))

        vec = DummyVecEnv([_factory])
        model = make_sac(vec, _simple_config(seed, steps))
        shared_meta = None
        if ratio > 0.0:
            attach_shared_replay(
                model,
                shared_ratio=ratio,
                bank=bank,
                relabel_cache=cache,
                sampler_seed=seed,
                env_contract=ENV_CONTRACT,
                consumer_replicate_id=f"smoke-{seed}",
                allowed_replicate_ids=[bank.identity.replicate_id, f"smoke-{seed}"],
            )
        advance(model, steps, horizon=steps)
        if ratio > 0.0:
            shared_meta = adapter_manifest(model.replay_buffer)
        attempt.mark_committed(train_probe=min(attempt.used["train_probe"], reserve_train))
        row = {
            "arm": name,
            "seed": seed,
            "steps": steps,
            "shared_ratio_configured": ratio,
            "num_timesteps": int(model.num_timesteps),
            "n_updates": int(model._n_updates),
            "train_probe_used": attempt.used["train_probe"],
            "reconstruction_used": attempt.used["reconstruction"],
            "wall_seconds": time.perf_counter() - wall0,
            "peak_rss_bytes": memory_bytes()[2],
            "gradient_batches_with_shared": None if shared_meta is None else shared_meta.get("gradient_batches_with_shared"),
            "actual_shared_ratio": None if shared_meta is None else (shared_meta.get("sampler_stats") or {}).get("actual_shared_ratio"),
            "shared_samples": None if shared_meta is None else (shared_meta.get("sampler_stats") or {}).get("shared_samples"),
            "own_samples": None if shared_meta is None else (shared_meta.get("sampler_stats") or {}).get("own_samples"),
        }
        rows.append(row)
        write_json(EVIDENCE / f"arm_{name}.json", {**row, "adapter": shared_meta, "bank": bank.export_sidecar()})
        return row


def main():
    cfg = _cfg()
    # Keep smoke arms short: checkpoint_at is unit-tested offline; CrowdNav restore not required for 3B smoke.
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    BUDGET.mkdir(parents=True, exist_ok=True)
    pre = _preflight(cfg)
    print(json.dumps({"preflight_pass": pre["pass"], "blockers": pre["blockers"]}, indent=2))
    if not pre["pass"]:
        raise SystemExit(2)

    reward_source = (ROOT / cfg["reward_file"]).read_text(encoding="utf-8")
    spec = RewardSpec(
        reward_id=cfg["reward_id"],
        source=reward_source,
        family="dense_progress_control",
        relabelable=True,
    )
    bank = ExperienceBank.from_transition_archive(
        ROOT / cfg["donor_archive"],
        bank_id="p03b-donor-seed2-cap256",
        replicate_id=cfg["donor_replicate_id"],
        capacity=int(cfg["donor_capacity"]),
        env_contract=ENV_CONTRACT,
    )
    write_json(EVIDENCE / "donor_bank.json", bank.export_sidecar())
    write_json(EVIDENCE / "reward_spec.json", {
        "reward_id": spec.reward_id,
        "family": spec.family,
        "relabelable": spec.relabelable,
        "source_sha256": spec.source_sha256,
    })

    journal = BudgetJournal(BUDGET, cfg["limits"])
    rows: list[dict] = []
    started = time.perf_counter()
    wall_limit = float(cfg["wall_minutes"]) * 60.0
    try:
        _run_arm("A", cfg, cfg["condition_a"], bank, spec, reward_source, journal, rows)
        if time.perf_counter() - started > wall_limit:
            raise BudgetExceeded("Wall time exhausted after arm A")
        _run_arm("B", cfg, cfg["condition_b"], bank, spec, reward_source, journal, rows)
    except BudgetExceeded as exc:
        write_json(EVIDENCE / "SMOKE_STOP.json", {"reason": str(exc), "rows": rows})
        print(json.dumps({"status": "budget_stop", "error": str(exc), "rows": rows}, indent=2))
        raise SystemExit(3)

    csv_path = PHASE / "ENGINEERING_SMOKE_RESULTS.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    snap = journal.snapshot()
    resource_rows = []
    for aid, event in snap["settlements"].items():
        resource_rows.append({
            "attempt_id": aid,
            "status": event["status"],
            "train_probe": event["used"]["train_probe"],
            "development": event["used"]["development"],
            "reconstruction": event["used"]["reconstruction"],
            "updates_completed": event["updates_completed"],
            "wall_seconds": event["wall_seconds"],
            "cpu_seconds": event["cpu_seconds"],
            "peak_working_set_bytes": event["peak_working_set_bytes"],
        })
    with (PHASE / "RESOURCE_PROFILE.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(resource_rows[0].keys()))
        writer.writeheader()
        writer.writerows(resource_rows)

    summary = {
        "status": "completed",
        "scientific_h1": "NOT_VERIFIED",
        "computational_savings_claim": "FORBIDDEN_FROM_SMOKE",
        "arms": rows,
        "budget": snap,
        "wall_seconds_total": time.perf_counter() - started,
        "donor_bank_id": bank.identity.bank_id,
        "donor_count": len(bank),
        "donor_content_digest": bank.identity.content_digest,
        "reward_sha256": spec.source_sha256,
        "config_sha256": file_sha256(CONFIG_PATH),
        "note": "Checkpoint/recovery verified in unit tests; CrowdNav mid-run restore omitted to conserve reconstruction budget.",
    }
    write_json(EVIDENCE / "SMOKE_SUMMARY.json", summary)
    print(json.dumps({"status": "ok", "arms": rows, "budget_attempted": snap["attempted"]}, indent=2, default=str))


if __name__ == "__main__":
    main()
