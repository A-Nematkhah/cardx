"""Restore rejection checks for shared checkpoints (remaining Phase 3B budget)."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.checkpoint import PilotEnvironment, restore_checkpoint  # noqa: E402
from cardx.experience.bank import ExperienceBank  # noqa: E402
from cardx.experience.checkpoint_ext import restore_shared_checkpoint, restore_shared_sidecar  # noqa: E402
from cardx.experience.relabel import RelabelCache, RewardSpec  # noqa: E402
from cardx.experience.sb3_adapter import SharedReplayBuffer  # noqa: E402
from cardx.resources import BudgetJournal  # noqa: E402
from cardx.reward import compile_numeric_reward  # noqa: E402
from cardx.transitions import write_json  # noqa: E402

PHASE = ROOT / "handover" / "phase_03b"
EVIDENCE = PHASE / "evidence" / "checkpoint_e2e"
BUDGET = PHASE / "evidence" / "budget"
CKPT = EVIDENCE / "ckpt_v3_step_24"
REWARD_PATH = ROOT / "handover" / "phase_02b" / "candidates" / "ctrl_dense_progress.py"
DONOR = ROOT / "handover" / "phase_02a2" / "evidence" / "native_seed2" / "transitions"
SEED = 32011
LIMITS = {"train_probe": 2048, "development": 0, "reconstruction": 1000}
ENV_CONTRACT = "crowdnav-h10-obs116-act2"
ATTEMPT = "P03B-e2e-rejections-v6"


def main():
    if not CKPT.is_dir():
        raise SystemExit("missing e2e checkpoint")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    reward_source = REWARD_PATH.read_text(encoding="utf-8")
    spec = RewardSpec("ctrl_dense_progress", reward_source, "dense_progress_control", True)
    reward_fn = compile_numeric_reward(reward_source)
    bank = ExperienceBank.from_transition_archive(
        DONOR, bank_id="p03b-e2e-donor-seed2-cap64", replicate_id="native_seed2",
        capacity=64, env_contract=ENV_CONTRACT,
    )
    identity = json.loads((CKPT / "checkpoint.json").read_text(encoding="utf-8"))["identity"]

    journal = BudgetJournal(BUDGET, LIMITS)
    scratch = EVIDENCE / "scratch_reject_v6"
    scratch.mkdir(parents=True, exist_ok=True)
    envs = []
    out = {}

    def make_env():
        e = PilotEnvironment("train", SEED, reward_fn)
        e.env.max_episode_steps = 9
        envs.append(e)
        return e

    with journal.reserve(
        ATTEMPT,
        maxima={"train_probe": 0, "development": 0, "reconstruction": 120},
        metadata={"kind": "e2e_rejection_v5"},
        scratch=scratch,
    ) as attempt:
        try:
            restore_shared_sidecar(EVIDENCE / "no_such_ckpt", object(), reward_spec=spec)
            out["missing_sidecar"] = "FAILED_TO_REJECT"
        except Exception as exc:
            out["missing_sidecar"] = f"PASS:{type(exc).__name__}"

        corrupt = EVIDENCE / "ckpt_corrupt_sidecar_v6"
        if corrupt.exists():
            shutil.rmtree(corrupt)
        shutil.copytree(CKPT, corrupt)
        side = corrupt / "shared_experience.pkl"
        side.write_bytes(side.read_bytes() + b"\x00CORRUPT")
        # Keep stale digest so SHA check fails (or create digest of original if missing).
        digest = corrupt / "shared_experience.pkl.sha256"
        if not digest.is_file():
            import hashlib
            # Digest of uncorrupted bytes unavailable; write wrong digest intentionally.
            digest.write_text("0" * 64 + "\n", encoding="utf-8")
        try:
            restore_shared_checkpoint(corrupt, make_env(), identity, bank=bank, reward_spec=spec)
            out["corrupt_sidecar"] = "FAILED_TO_REJECT"
        except Exception as exc:
            out["corrupt_sidecar"] = f"PASS:{type(exc).__name__}"

        try:
            model = restore_checkpoint(CKPT, make_env(), identity)
            other = ExperienceBank.from_transition_archive(
                DONOR, bank_id="wrong", replicate_id="native_seed2", capacity=32, env_contract=ENV_CONTRACT,
            )
            assert isinstance(model.replay_buffer, SharedReplayBuffer)
            model.replay_buffer.rebind_donor(other, relabel_cache=RelabelCache(spec))
            out["incompatible_donor"] = "FAILED_TO_REJECT"
        except Exception as exc:
            out["incompatible_donor"] = f"PASS:{type(exc).__name__}"

        try:
            model = restore_checkpoint(CKPT, make_env(), identity)
            assert isinstance(model.replay_buffer, SharedReplayBuffer)
            model.replay_buffer.shared_bank = None
            model.replay_buffer.sample(8)
            out["unbound_bank_silent_fallback"] = "FAILED_TO_REJECT"
        except Exception as exc:
            out["unbound_bank_silent_fallback"] = f"PASS:{type(exc).__name__}"

        attempt.mark_committed(reconstruction=min(attempt.used["reconstruction"], 120))

    for e in envs:
        e.close()
    snap = journal.snapshot()
    payload = {
        "status": "PASS" if all(str(v).startswith("PASS") for v in out.values()) else "FAIL",
        "rejections": out,
        "budget_attempted": snap["attempted"],
        "budget_remaining": snap["remaining"],
    }
    write_json(EVIDENCE / "E2E_REJECTION_RESULT.json", payload)
    main_path = EVIDENCE / "E2E_CHECKPOINT_RESULT.json"
    if main_path.is_file():
        main = json.loads(main_path.read_text(encoding="utf-8"))
        main["rejections"] = out
        main["rejection_resource"] = {"attempted": snap["attempted"], "remaining": snap["remaining"]}
        ok = bool(main.get("comparisons", {}).get("final_equal")) and payload["status"] == "PASS"
        main["status"] = "PASS" if ok else "FAIL"
        write_json(main_path, main)
    print(json.dumps(payload, indent=2))
    raise SystemExit(0 if payload["status"] == "PASS" else 5)


if __name__ == "__main__":
    main()
