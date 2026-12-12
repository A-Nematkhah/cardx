"""Authorize-and-run Shared SAC final runtime qualification (user-authorized).

S1: continuous Shared SAC 0→128.
S2: Shared SAC 0→112 publish (production path) → new process restore → 128.
Durable AuthorizationLedger + BudgetJournal live outside wipeable evidence trees.
Does not start H1 scientific 300k execution.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import traceback
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]

from cardx.event_reward import CANDIDATE_B_REWARD_ID, REWARD_ABI  # noqa: E402
from cardx.experience.bank import ExperienceBank  # noqa: E402
from cardx.experience import checkpoint_ext as shared  # noqa: E402
from cardx.experience.relabel import RelabelCache, event_aware_candidate_b_spec  # noqa: E402
from cardx.experience.sb3_adapter import SharedReplayBuffer  # noqa: E402
from cardx.files import file_sha256  # noqa: E402
from cardx.resources import AuthorizationLedger, BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.transitions import SCHEMA, open_recorder, read_json, write_json  # noqa: E402
from gymnasium import spaces  # noqa: E402
from types import SimpleNamespace  # noqa: E402

OUT = ROOT / "handover" / "phase_h1_runtime"
EVIDENCE = OUT / "evidence"
DURABLE_BUDGET = OUT / "durable_budget"
AUTH_LEDGER = OUT / "authorization_ledger" / "seals.jsonl"
AUTH_KEY = "h1-shared-runtime-qualification-v0"
WORKER = ROOT / "scripts" / "_shared_runtime_qual_worker.py"
DONOR_ARCH = ROOT / "runs/rq2/scout/attempt-fresh-postfrq/transitions"
RQ2_RUN = ROOT / "runs/rq2/scout/attempt-fresh-postfrq/run.json"
LIMITS = {"train_probe": 256, "development": 0, "reconstruction": 200}
WALL_LIMIT_S = 20 * 60
RSS_WARN = 6 * (1 << 30)
RSS_HARD = 8 * (1 << 30)
MIN_RAM = 2 * (1 << 30)
ENV = "crowdnav-h10-obs116-act2"
EXPECTED_DONOR_DIGEST = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
EXPECTED_B_SHA = "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3"
TZ = timezone(timedelta(hours=3, minutes=30))

SCI_KEYS = [
    "num_timesteps", "n_updates", "parameters", "actor_parameters", "critic_parameters",
    "log_ent_coef", "optimizers", "replay", "replay_pos", "replay_full",
    "replay_timeouts_sha", "replay_dones_sha", "rng", "last_obs", "simulator",
    "scenario_rng", "space_rng", "prefix_len", "start_case", "scenario_seed",
    "bank_content_digest", "reward_sha256", "shared_ratio", "sampler_state_sha",
    "gradient_batches_with_shared", "last_batch_n_own", "last_batch_n_shared",
    "last_shared_transition_ids", "last_own_indices", "last_shared_indices",
    "env_contract", "consumer_replicate_id", "allowed_replicate_ids",
]


def now_iso():
    return datetime.now(TZ).isoformat()


def auth_binding() -> dict:
    return {
        "authorized_by": "user Authorize Final Shared SAC Runtime Qualification",
        "key": AUTH_KEY,
        "ceilings": LIMITS,
        "wall_minutes": 20,
        "reward_id": CANDIDATE_B_REWARD_ID,
        "reward_sha256": EXPECTED_B_SHA,
        "donor_archive": str(DONOR_ARCH.relative_to(ROOT)).replace("\\", "/"),
        "donor_content_digest": EXPECTED_DONOR_DIGEST,
        "shared_ratio": 0.5,
        "horizon": 128,
        "mid": 112,
        "worker": "scripts/_shared_runtime_qual_worker.py",
        "orchestrator": "scripts/run_shared_runtime_qualification.py",
        "source_commit_hint": "feature/vanilla-reward-discovery",
    }


def auth_digest() -> str:
    return hashlib.sha256(json.dumps(auth_binding(), sort_keys=True).encode()).hexdigest()


def update_project_state(**patch):
    path = ROOT / "research/master_plan/PROJECT_STATE.json"
    state = read_json(path)
    state.update(patch)
    state["updated_at"] = now_iso()
    write_json(path, state)
    return state


def seal_authorization():
    binding = auth_binding()
    digest = auth_digest()
    write_json(OUT / "AUTHORIZATION.json", {**binding, "authorization_sha256": digest, "sealed_at": now_iso()})
    ledger = AuthorizationLedger(AUTH_LEDGER)
    ledger.require_unused(authorization_sha256=digest, attempt_key=AUTH_KEY)
    ledger.seal_open(
        authorization_sha256=digest,
        attempt_key=AUTH_KEY,
        interactions=LIMITS,
        metadata={"entry": "run_shared_runtime_qualification.py", "binding": binding},
    )
    return digest


def run_child(role: str, wall0: float, *, attempt_id: str | None = None) -> dict:
    if perf_counter() - wall0 >= WALL_LIMIT_S:
        raise BudgetExceeded("Active wall ceiling reached before child launch")
    available, working, _ = memory_bytes()
    if available is not None and available < MIN_RAM:
        raise BudgetExceeded(f"Available RAM below 2 GiB: {available}")
    if working is not None and working >= RSS_HARD:
        raise BudgetExceeded(f"Working set already at hard RSS stop: {working}")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    cmd = [
        sys.executable, "-B", "-u", str(WORKER),
        role, str(EVIDENCE), str(DURABLE_BUDGET),
    ]
    if attempt_id:
        cmd.append(attempt_id)
    started = perf_counter()
    proc = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
    receipt = {
        "role": role,
        "returncode": proc.returncode,
        "wall_seconds": perf_counter() - started,
        "stdout_tail": proc.stdout[-4000:],
        "stderr_tail": proc.stderr[-6000:],
        "pid_note": "child process exited; see role receipt for child pid",
    }
    write_json(EVIDENCE / f"subprocess_{role}.json", receipt)
    if proc.returncode != 0:
        raise RuntimeError(f"{role} failed rc={proc.returncode}: {proc.stderr[-2000:]}")
    if perf_counter() - wall0 >= WALL_LIMIT_S:
        raise BudgetExceeded("Active wall ceiling reached after child")
    return receipt


def compare_snapshots(s1: dict, s2: dict) -> dict:
    fields = {
        k: {"s1": s1.get(k), "s2": s2.get(k), "equal": s1.get(k) == s2.get(k)}
        for k in SCI_KEYS
    }
    archive_keys = ["n", "sac_reward_sha256", "transitions_sha256", "sac_reward_sum"]
    return {
        "all_equal": all(v["equal"] for v in fields.values()),
        "fields": fields,
        "unequal": [k for k, v in fields.items() if not v["equal"]],
        "archive_keys_compared_separately": archive_keys,
    }


def offline_checkpoint_faults() -> dict:
    """Synthetic fault injection; no simulator spend."""
    from cardx.recording import publish_checkpoint, checkpoint_link

    spec = event_aware_candidate_b_spec()
    pre = np.zeros((2, 116), np.float32)
    bank = ExperienceBank.from_arrays(
        bank_id="fault-bank", replicate_id="rq2-fresh-outer", partition="training",
        env_contract=ENV,
        pre_obs=pre, next_obs=pre, actions=np.zeros((2, 2), np.float32),
        terminated=np.array([False, False]), truncated=np.array([False, False]),
        timeout=np.array([False, False]), success=np.array([False, False]),
        sim_collision=np.array([False, False]), geometric_overlap=np.array([False, False]),
        minimum_clearance=np.array([1.0, 1.0]),
    )
    cache = RelabelCache(spec)
    cache.label_batch(bank, np.array([0, 1]))
    buffer = SharedReplayBuffer(
        8, spaces.Box(-10, 10, (116,), np.float32), spaces.Box(-1, 1, (2,), np.float32),
        device="cpu", shared_bank=bank, shared_ratio=0.5, relabel_cache=cache,
        allowed_replicate_ids=["rq2-fresh-outer", "h1-runtime-qual"],
        consumer_replicate_id="h1-runtime-qual", sampler_seed=7,
    )
    identity = {"reward_sha256": spec.source_sha256}
    tmp = EVIDENCE / "fault_fixtures"
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    results = {}

    # Monkeypatch save_checkpoint to a minimal bundle for publication path test
    from cardx import recording
    from cardx.checkpoint import SCHEMA_VERSION
    def fake_save(model, directory, identity):
        directory = Path(directory)
        directory.mkdir(parents=True)
        for name in ("model.zip", "replay.pkl.gz", "state.pkl"):
            (directory / name).write_bytes(b"fixture")
        files = {name: file_sha256(directory / name) for name in ("model.zip", "replay.pkl.gz", "state.pkl")}
        manifest = {
            "version": SCHEMA_VERSION, "identity": identity,
            "training_steps": model.num_timesteps, "updates": 0, "schedule_horizon": 128,
            "files": files,
        }
        (directory / "checkpoint.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return manifest

    recording_save = recording.save_checkpoint
    recording.save_checkpoint = fake_save
    try:
        cursor_row = {k: np.zeros(shape, dtype=dtype) for k, (dtype, shape) in SCHEMA.items()}
        with open_recorder(tmp / "transitions", identity, shard_size=1) as recorder:
            recorder.append(**{**cursor_row, "training_step": 1})
            model = SimpleNamespace(num_timesteps=1, replay_buffer=buffer)
            first = publish_checkpoint(model, tmp, identity, recorder)
        meta = shared.verify_shared_checkpoint(first, identity=identity)
        results["production_publish_verify"] = {
            "ok": True,
            "version": meta["version"],
            "bank_content_digest": meta["bank_content_digest"],
            "reward_id": meta.get("reward_id"),
            "has_complete_marker": True,
        }
        # Corrupt sidecar digest → reject
        digest_path = first / "shared_experience.pkl.sha256"
        digest_path.write_text("0" * 64 + "\n", encoding="utf-8")
        rejected = False
        try:
            shared.verify_shared_checkpoint(first, identity=identity)
        except ValueError:
            rejected = True
        results["corrupt_sidecar_digest_rejected"] = rejected
        # Restore digest and wipe complete marker → incomplete
        digest_path.write_text(file_sha256(first / "shared_experience.pkl") + "\n", encoding="utf-8")
        (first / "shared_checkpoint_complete.json").unlink()
        results["missing_complete_marker_incomplete"] = not shared.shared_checkpoint_is_complete(first)
        # Wrong donor reject before restore
        wrong = ExperienceBank.from_arrays(
            bank_id="fault-bank-2", replicate_id="rq2-fresh-outer", partition="training",
            env_contract=ENV,
            pre_obs=pre[:1], next_obs=pre[:1], actions=np.zeros((1, 2), np.float32),
            terminated=np.array([True]), truncated=np.array([False]),
            timeout=np.array([False]), success=np.array([False]),
            sim_collision=np.array([True]), geometric_overlap=np.array([False]),
            minimum_clearance=np.array([0.0]),
        )
        # Rebuild a valid complete checkpoint for donor mismatch test
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True)
        with open_recorder(tmp / "transitions", identity, shard_size=1) as recorder:
            recorder.append(**{**cursor_row, "training_step": 1})
            model = SimpleNamespace(num_timesteps=1, replay_buffer=buffer)
            good = publish_checkpoint(model, tmp, identity, recorder)
        donor_rejected = False
        try:
            shared.restore_shared_checkpoint(
                good, None, identity, bank=wrong, reward_spec=spec,
            )
        except ValueError as exc:
            donor_rejected = "donor or reward" in str(exc) or "incompatible" in str(exc).lower()
            results["wrong_donor_error"] = str(exc)
        results["wrong_donor_rejected"] = donor_rejected
        results["checkpoint_link_exists"] = (tmp / "checkpoint_link.json").is_file()
        link_path, _ = checkpoint_link(tmp)
        results["link_points_at_complete_only_when_valid"] = shared.shared_checkpoint_is_complete(link_path)
    finally:
        recording.save_checkpoint = recording_save
    results["pass"] = all([
        results.get("production_publish_verify", {}).get("ok"),
        results.get("corrupt_sidecar_digest_rejected"),
        results.get("missing_complete_marker_incomplete"),
        results.get("wrong_donor_rejected"),
    ])
    return results


def sha_manifest(paths: list[Path]) -> dict:
    rows = []
    for path in paths:
        if path.is_file():
            try:
                rel = str(path.relative_to(OUT)).replace("\\", "/")
            except ValueError:
                rel = str(path.relative_to(ROOT)).replace("\\", "/")
            rows.append({"path": rel, "sha256": file_sha256(path)})
    return {"generated_at": now_iso(), "files": rows}


def write_h1_proposals(decisions: dict):
    protocol = {
        "status": "PROPOSAL_NOT_AUTHORIZED",
        "stop_condition": "WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION",
        "hypothesis": (
            "H1: factual donor experience from Reward A, relabeled to Reward B, "
            "reduces the cost of learning Reward B relative to an independent matched control"
        ),
        "comparison_kind": "matched_paired_block_exploratory_single_block",
        "do_not_redefine_rq3_as_control": True,
        "do_not_execute_under_this_file": True,
        "runtime_qualification_prerequisite": decisions,
        "rewards": {
            "donor_source": {
                "id": "fixed_task_v0__progress_clip025_v0",
                "sha256": "7544cdd475c4d77610938a0ba862e5820045e7157cc52a5b55b73bd5ce351809",
                "archive": "runs/rq2/scout/attempt-fresh-postfrq/transitions",
                "status": "FROZEN_REFERENCE",
            },
            "recipient": {
                "id": CANDIDATE_B_REWARD_ID,
                "sha256": EXPECTED_B_SHA,
                "status": "FROZEN_REFERENCE",
            },
        },
        "arms": {
            "control": {
                "learner": "fresh_ordinary_SAC",
                "reward": "Reward B frozen",
                "shared_ratio": 0.0,
                "donor": None,
                "max_fresh_interactions": 300_000,
            },
            "treatment": {
                "learner": "fresh_Shared_SAC",
                "reward": "Reward B frozen",
                "shared_ratio": 0.5,
                "mixture": "50% donor / 50% online",
                "donor_bank": "complete RQ-2 Reward A archive relabeled with Reward B",
                "adaptive_allocation": False,
                "actor_critic_transfer": False,
                "optimizer_transfer": False,
                "max_fresh_interactions": 300_000,
            },
        },
        "matching": {
            "experimental_block_id": "h1-matched-block-v0",
            "network_seed": 61001,
            "learner_seed": 61002,
            "environment_reservation": "h1-matched-train-v0 (new; not RQ-3)",
            "development_panel": "same_frozen_scientific_dev_panel_as_rq2_rq3",
            "sac_profile": "legacy",
            "require_identical_effective_sac_settings": True,
            "matched_initialization": True,
        },
        "horizon": {
            "max_train_probe_per_arm": 300_000,
            "scientific_boundaries": [50000, 100000, 150000, 200000, 250000, 300000],
            "recovery_every": 10000,
        },
        "predeclared_quality_targets": {
            "note": "Chosen before seeing H1 outcomes; RQ-3 9/20 clean / 3/20 unsafe is descriptive reference only",
            "promising_screen_exploratory": {
                "min_clean_successes_per_20": 5,
                "max_unsafe_episodes_per_20": 4,
            },
            "comparable_quality_definition_for_cost_to_quality": {
                "primary": "first boundary where clean_successes>=5 and unsafe<=4",
                "secondary_report": "clean_success and unsafe trajectories at all boundaries",
                "policies_never_reaching_target": "report full-horizon cost; do not invent post-hoc softer threshold",
                "not_safety_certification": True,
                "not_statistically_established_equivalence_margin": True,
            },
            "fixed_budget_comparisons": [
                "clean_success_and_unsafe_at_each_boundary",
                "learning_curves_under_identical_eval_schedule",
            ],
        },
        "cost_accounting_design": {
            "incremental_conditional_on_existing_donor": [
                "fresh_interactions_to_comparable_quality",
                "gradient_updates_to_comparable_quality",
                "active_wall_and_cpu",
                "evaluation_costs",
                "checkpoint_and_cache_overhead",
                "failed_attempt_costs",
            ],
            "full_sequential_reward_discovery": [
                "donor_construction_and_relabel_costs",
                "control_arm_full_cost",
                "treatment_arm_full_cost",
                "shared_runtime_qualification_cost",
                "all_failed_attempts",
            ],
            "do_not_assume_savings_from_fewer_fresh_samples_alone": True,
            "computational_savings_claim_requires": "complete_cost_accounting_and_predeclared_quality_match",
        },
        "resource_ceilings_proposed_separate_authorization": {
            "h1_matched_block_both_arms": {
                "train_probe_total": 600_000,
                "development_total": 48_000,
                "reconstruction_total": 4_000,
                "wall_minutes_total": 480,
                "device": "cpu",
                "llm": 0,
                "financial_expenditure_usd": 0,
                "calibration_and_held_out": False,
            }
        },
        "scientific_limits": [
            "One fixed-donor matched block is exploratory evidence only",
            "H1 and computational savings remain NOT_VERIFIED until executed under separate authorization",
            "RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED preserved",
            "Historical Phase 3C.1 Shared checkpoints remain incomplete historical artifacts",
        ],
    }
    md = """# H1 Matched Protocol Proposal

**Status:** PROPOSAL_NOT_AUTHORIZED  
**Stop:** WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION

Do **not** execute under this file. Do not redefine RQ-3 as the matched control.

## Arms

| Arm | Learner | Reward | Shared |
|---|---|---|---|
| Control | Fresh ordinary SAC | Frozen Reward B | 0.0 (no donor) |
| Treatment | Fresh Shared SAC | Frozen Reward B | 0.5 (RQ-2 A bank) |

Both arms: matched init, learner seed 61002, network seed 61001, new block `h1-matched-block-v0`, legacy SAC, max 300k fresh interactions, shared eval boundaries.

## Predeclared quality (before outcomes)

- Promising screen: ≥5/20 clean and ≤4/20 unsafe (exploratory).
- Cost-to-quality primary: first boundary meeting that screen.
- Policies that never reach target: report full-horizon cost; no post-hoc softer threshold.
- RQ-3 9/20 clean / 3/20 unsafe is a descriptive reference only — not an equivalence margin or safety certificate.

## Cost views

1. Incremental conditional on existing donor.
2. Full sequential reward-discovery including donor creation.

Computational savings remain NOT_VERIFIED until complete accounting under separate authorization.
"""
    (OUT / "H1_MATCHED_PROTOCOL_PROPOSAL.md").write_text(md, encoding="utf-8")
    write_json(OUT / "H1_MATCHED_PROTOCOL_PROPOSAL.json", protocol)
    auth_prop = {
        "status": "UNAPPROVED_PROPOSAL",
        "proposal_id": "H1-MATCHED-BLOCK-V0",
        "generated_at": now_iso(),
        "requires": "WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION cleared by explicit user authorization",
        "do_not_execute": True,
        "protocol": "H1_MATCHED_PROTOCOL_PROPOSAL.json",
        "runtime_qualification": decisions,
        "requested_ceilings": protocol["resource_ceilings_proposed_separate_authorization"]["h1_matched_block_both_arms"],
        "bindings": {
            "reward_b": EXPECTED_B_SHA,
            "donor_digest": EXPECTED_DONOR_DIGEST,
            "shared_ratio_treatment": 0.5,
            "control_shared_ratio": 0.0,
            "experimental_block_id": "h1-matched-block-v0",
            "network_seed": 61001,
            "learner_seed": 61002,
        },
        "explicitly_forbidden_until_authorized": [
            "300k scientific comparison",
            "Reward C",
            "Actor/Critic transfer",
            "Phase 4",
            "held-out/calibration",
            "LLM",
        ],
    }
    write_json(OUT / "H1_AUTHORIZATION_PROPOSAL.json", auth_prop)


def write_report_fa(payload: dict):
    d = payload["decisions"]
    lines = [
        "# گزارش صلاحیت Runtime مسیر Shared SAC",
        "",
        '<div dir="rtl" lang="fa">',
        "",
        f"**زمان:** <code dir=\"ltr\">{payload['generated_at']}</code>",
        f"**مرز توقف:** <code dir=\"ltr\">WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION</code>",
        f"**وضعیت اجرای صلاحیت:** <code dir=\"ltr\">{payload['status']}</code>",
        "",
        "## تصمیم‌های GO/NO_GO",
        "",
        f"- مسیر گرادیان Shared واقعی: **{d['shared_gradient_path']}**",
        f"- ادامهٔ دقیق Shared: **{d['exact_shared_continuation']}**",
        f"- سازگاری donor: **{d['donor_compatibility']}**",
        f"- یکپارچگی چک‌پوینت Shared تولیدی: **{d['production_shared_checkpoint']}**",
        f"- حسابداری فرآیند فرزند: **{d['child_process_accounting']}**",
        f"- اعمال بودجهٔ تجمعی: **{d['cumulative_budget_enforcement']}**",
        f"- آمادگی اجرای علمی H1: **{d['h1_execution_readiness']}**",
        "",
        "## نکات الزامی",
        "",
        "- H1 و صرفه‌جویی محاسباتی همچنان <code dir=\"ltr\">NOT_VERIFIED</code> هستند.",
        "- مقایسهٔ ۳۰۰k علمی شروع نشده است.",
        "- <code dir=\"ltr\">RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED</code> حفظ شده است.",
        "- چک‌پوینت‌های تاریخی ۳C.1 بدون sidecar کامل دست‌نخورده مانده‌اند.",
        "- ژورنال بودجه و <code dir=\"ltr\">AuthorizationLedger</code> بیرون از درخت evidence هستند و پاک نشده‌اند.",
        "",
        "## خلاصهٔ فنی",
        "",
        f"- donor: ۳۰۰٬۰۰۰ انتقال Reward A؛ digest <code dir=\"ltr\">{payload.get('donor_digest')}</code>",
        f"- Reward B: <code dir=\"ltr\">{CANDIDATE_B_REWARD_ID}</code>",
        f"- S1/S2 افق ۱۲۸؛ مرز mid=۱۱۲؛ نسبت Shared=۰٫۵؛ batch=۲۵۶ (۱۲۸/۱۲۸)",
        f"- برابری علمی S1≡S2: <code dir=\"ltr\">{payload.get('exact_equal')}</code>",
        f"- مصرف train/recon: <code dir=\"ltr\">{json.dumps(payload.get('budget_totals'), ensure_ascii=False)}</code>",
        "",
        "</div>",
        "",
    ]
    (OUT / "SHARED_RUNTIME_QUALIFICATION_REPORT_FA.md").write_text("\n".join(lines), encoding="utf-8")


def package_zip(extra_files: list[Path]):
    zpath = OUT / "CARDX_H1_Shared_Runtime_Review.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in extra_files:
            if path.is_file():
                zf.write(path, arcname=str(path.relative_to(OUT)).replace("\\", "/"))
        # Include representative evidence (not entire 1e6 replay dumps beyond receipts)
        for pattern in (
            "evidence/*.json",
            "evidence/s1_continuous/*.json",
            "evidence/s2_interrupted/*.json",
            "evidence/s1_continuous/checkpoint_link.json",
            "evidence/s2_interrupted/checkpoint_link.json",
            "evidence/fault_fixtures/checkpoint_link.json",
            "AUTHORIZATION.json",
            "authorization_ledger/seals.jsonl",
            "durable_budget/attempts.jsonl",
        ):
            for path in OUT.glob(pattern):
                if path.is_file():
                    zf.write(path, arcname=str(path.relative_to(OUT)).replace("\\", "/"))
        # Include one shared completeness marker if present
        for arm in ("s1_continuous", "s2_interrupted"):
            link = EVIDENCE / arm / "checkpoint_link.json"
            if link.is_file():
                entry = read_json(link)
                cdir = EVIDENCE / arm / entry["path"]
                for name in (
                    "checkpoint.json",
                    "shared_checkpoint_complete.json",
                    "shared_experience.pkl.sha256",
                ):
                    f = cdir / name
                    if f.is_file():
                        zf.write(f, arcname=str(f.relative_to(OUT)).replace("\\", "/"))
    return zpath


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    digest = auth_digest()
    continue_only = False
    if AUTH_LEDGER.exists() or DURABLE_BUDGET.exists():
        ledger = AuthorizationLedger(AUTH_LEDGER)
        if not (ledger.find(authorization_sha256=digest) or ledger.find(attempt_key=AUTH_KEY)):
            raise PermissionError("Durable budget/ledger present but authorization digest mismatch")
        journal = BudgetJournal(DURABLE_BUDGET, LIMITS, create=False)
        remaining = journal.snapshot()["remaining"]
        s2_final = EVIDENCE / "s2_interrupted" / "final_snapshot.json"
        s2_done = s2_final.is_file() and read_json(s2_final).get("num_timesteps") == 128
        s1_ok = (EVIDENCE / "s1_continuous" / "final_snapshot.json").is_file()
        s2p_ok = (EVIDENCE / "s2_publish_receipt.json").is_file()
        s2c_ok = (EVIDENCE / "s2_continue_receipt.json").is_file() and s2_done
        if s1_ok and s2p_ok and s2c_ok and not (OUT / "CARDX_H1_Shared_Runtime_Review.zip").is_file():
            # Arms finished; packaging / re-finalize under the sealed authorization.
            continue_only = "finalize"
        elif not (s1_ok and s2p_ok) or s2_done:
            raise PermissionError(
                "Prior Shared runtime qualification seal exists; fresh full retry denied. "
                f"continuation_eligible={s1_ok and s2p_ok and not s2_done} remaining={remaining}"
            )
        else:
            if remaining["train_probe"] < 16 or remaining["reconstruction"] < 112:
                raise BudgetExceeded(f"Insufficient remaining budget for s2_continue: {remaining}")
            continue_only = True
    else:
        digest = seal_authorization()
        update_project_state(
            phase_status="H1_SHARED_RUNTIME_QUALIFICATION_IN_PROGRESS",
            next_action="H1_SHARED_RUNTIME_QUALIFICATION_IN_PROGRESS",
            h1_shared_runtime_qualification={
                "status": "AUTHORIZED_IN_PROGRESS",
                "authorized_by": "user Authorize Final Shared SAC Runtime Qualification",
                "authorization_sha256": digest,
                "ceilings": LIMITS,
                "wall_minutes": 20,
                "output": str(OUT.relative_to(ROOT)).replace("\\", "/"),
            },
            acceptance={
                **read_json(ROOT / "research/master_plan/PROJECT_STATE.json").get("acceptance", {}),
                "h1_shared_prep": "OFFLINE_COMPLETE_RUNTIME_AUTHORIZED_IN_PROGRESS",
            },
        )
        if EVIDENCE.exists():
            shutil.rmtree(EVIDENCE)
        EVIDENCE.mkdir(parents=True)

    wall0 = perf_counter()
    raw = {
        "generated_at": now_iso(),
        "authorization_sha256": digest,
        "limits": LIMITS,
        "wall_limit_s": WALL_LIMIT_S,
        "status": "running",
        "continue_only": continue_only,
    }
    write_json(EVIDENCE / "RAW_PROGRESS.json", raw)
    try:
        if continue_only == "finalize":
            faults = read_json(EVIDENCE / "offline_checkpoint_faults.json")
            subprocess_receipts = {
                "s1": read_json(EVIDENCE / "subprocess_s1.json"),
                "s2_publish": read_json(EVIDENCE / "subprocess_s2_publish.json"),
                "s2_continue": read_json(EVIDENCE / "subprocess_s2_continue.json"),
            }
        elif continue_only:
            faults = read_json(EVIDENCE / "offline_checkpoint_faults.json")
            subprocess_receipts = {
                "s1": read_json(EVIDENCE / "subprocess_s1.json"),
                "s2_publish": read_json(EVIDENCE / "subprocess_s2_publish.json"),
            }
            # Pick next unused continue attempt id under the sealed cumulative journal.
            journal = BudgetJournal(DURABLE_BUDGET, LIMITS, create=False)
            settled = journal.snapshot()["settlements"]
            n = 1
            while f"s2-continue-{n:04d}" in settled:
                n += 1
            cont_id = f"s2-continue-{n:04d}"
            subprocess_receipts["s2_continue"] = run_child(
                "s2_continue", wall0, attempt_id=cont_id,
            )
            write_json(EVIDENCE / "CONTINUATION_NOTE.json", {
                "reason": (
                    "Prior continue attempts hit default available-RAM mid-restore guard after "
                    "legacy 1e6 buffer residency; continued with AuthorizedRuntimeGuard "
                    "(RSS hard 8GiB; available checked at launch only)"
                ),
                "attempt_id": cont_id,
                "journal_preserved": True,
                "no_full_requalification_wipe": True,
                "prior_failed_continue_attempts_charged_used0": [
                    k for k in settled if k.startswith("s2-continue-")
                ],
            })
        else:
            faults = offline_checkpoint_faults()
            write_json(EVIDENCE / "offline_checkpoint_faults.json", faults)
            subprocess_receipts = {}
            for role in ("s1", "s2_publish", "s2_continue"):
                subprocess_receipts[role] = run_child(role, wall0)

        journal = BudgetJournal(DURABLE_BUDGET, LIMITS, create=False)
        budget_snap = journal.snapshot()
        s1_snap = read_json(EVIDENCE / "s1_continuous" / "final_snapshot.json")
        s2_snap = read_json(EVIDENCE / "s2_interrupted" / "final_snapshot.json")
        s1_arch = read_json(EVIDENCE / "s1_continuous" / "archive_digest.json")
        s2_arch = read_json(EVIDENCE / "s2_interrupted" / "archive_digest.json")
        comparison = compare_snapshots(s1_snap, s2_snap)
        archive_equal = s1_arch == s2_arch
        comparison["archive_equal"] = archive_equal
        comparison["all_equal_including_archive"] = comparison["all_equal"] and archive_equal

        donor = read_json(EVIDENCE / "donor_bank_receipt.json")
        g1 = read_json(EVIDENCE / "s1_continuous" / "shared_gradient_receipt.json")
        g2 = read_json(EVIDENCE / "s2_interrupted" / "shared_gradient_receipt.json")
        c1 = read_json(EVIDENCE / "s1_continuous" / "shared_checkpoint_meta.json")
        c2 = read_json(EVIDENCE / "s2_interrupted" / "shared_checkpoint_meta.json")
        s1_receipt = read_json(EVIDENCE / "s1_receipt.json")
        s2p = read_json(EVIDENCE / "s2_publish_receipt.json")
        s2c = read_json(EVIDENCE / "s2_continue_receipt.json")

        gradient_ok = (
            g1.get("shared_batches_delta", 0) > 0
            and g1.get("mix_ok") is True
            and g2.get("shared_batches_delta", 0) > 0
            and (g2.get("last_batch_meta") or {}).get("n_shared") == 128
        )
        donor_ok = (
            donor.get("count") == 300_000
            and donor.get("content_digest") == EXPECTED_DONOR_DIGEST
            and donor.get("b_finite") is True
            and donor.get("reward_sha256") == EXPECTED_B_SHA
            and donor.get("immutable") is True
        )
        ckpt_ok = (
            faults.get("pass") is True
            and c1.get("version") == 2
            and c2.get("version") == 2
            and c1.get("bank_content_digest") == EXPECTED_DONOR_DIGEST
            and c2.get("bank_content_digest") == EXPECTED_DONOR_DIGEST
        )
        child_ok = all(
            subprocess_receipts[r]["returncode"] == 0 for r in ("s1", "s2_publish", "s2_continue")
        ) and all(r.get("pid") for r in (s1_receipt, s2p, s2c))
        attempted = budget_snap["attempted"]
        budget_ok = (
            attempted["train_probe"] <= 256
            and attempted["reconstruction"] <= 200
            and attempted["development"] == 0
            and not budget_snap["unknown_reserved"]
            and AUTH_LEDGER.is_file()
        )
        exact_ok = comparison["all_equal_including_archive"]
        h1_ready = all([gradient_ok, exact_ok, donor_ok, ckpt_ok, child_ok, budget_ok])

        decisions = {
            "shared_gradient_path": "GO" if gradient_ok else "NO_GO",
            "exact_shared_continuation": "GO" if exact_ok else "NO_GO",
            "donor_compatibility": "GO" if donor_ok else "NO_GO",
            "production_shared_checkpoint": "GO" if ckpt_ok else "NO_GO",
            "child_process_accounting": "GO" if child_ok else "NO_GO",
            "cumulative_budget_enforcement": "GO" if budget_ok else "NO_GO",
            "h1_execution_readiness": "GO_RUNTIME_ONLY" if h1_ready else "NO_GO",
            "h1_scientific": "NOT_VERIFIED",
            "computational_savings": "NOT_VERIFIED",
        }

        write_json(OUT / "SHARED_EXACT_CONTINUATION.json", {
            "generated_at": now_iso(),
            "all_equal": exact_ok,
            "comparison": comparison,
            "s1_snapshot": s1_snap,
            "s2_snapshot": s2_snap,
            "s1_archive": s1_arch,
            "s2_archive": s2_arch,
        })
        write_json(OUT / "SHARED_GRADIENT_VERIFICATION.json", {
            "generated_at": now_iso(),
            "pass": gradient_ok,
            "s1": g1,
            "s2": g2,
            "expected_full_mix": {"n_own": 128, "n_shared": 128, "batch_size": 256},
            "note": "Shared Replay claimed only when shared samples appear in SAC gradient batches",
        })
        write_json(OUT / "SHARED_CHECKPOINT_VERIFICATION.json", {
            "generated_at": now_iso(),
            "pass": ckpt_ok,
            "s1_meta": c1,
            "s2_meta": c2,
            "offline_faults": faults,
            "production_path": "cardx.recording.publish_checkpoint → publish_shared_sidecar → verify → link",
            "historical_3c1": "PRESERVED_INCOMPLETE_DO_NOT_FABRICATE",
        })
        write_json(OUT / "DONOR_BANK_VERIFICATION.json", {
            "generated_at": now_iso(),
            "pass": donor_ok,
            "receipt": donor,
            "expected_content_digest": EXPECTED_DONOR_DIGEST,
            "expected_reward_b_sha256": EXPECTED_B_SHA,
            "no_new_donor_transitions_generated": True,
        })
        write_json(OUT / "SUBPROCESS_RESOURCE_RECEIPTS.json", {
            "generated_at": now_iso(),
            "pass": child_ok,
            "subprocesses": subprocess_receipts,
            "s1_receipt": s1_receipt,
            "s2_publish_receipt": s2p,
            "s2_continue_receipt": s2c,
        })
        write_json(OUT / "RESOURCE_ACCOUNTING_VERIFICATION.json", {
            "generated_at": now_iso(),
            "pass": budget_ok,
            "authorization_sha256": digest,
            "authorization_ledger": str(AUTH_LEDGER.relative_to(ROOT)).replace("\\", "/"),
            "durable_budget": str(DURABLE_BUDGET.relative_to(ROOT)).replace("\\", "/"),
            "limits": LIMITS,
            "snapshot": budget_snap,
            "wall_seconds_total": perf_counter() - wall0,
            "wall_limit_s": WALL_LIMIT_S,
            "rss_warn_bytes": RSS_WARN,
            "rss_hard_bytes": RSS_HARD,
            "never_deleted_journal": True,
            "no_automatic_retry_of_failed_full_qualification": True,
            "rq3_physical_cost_status": "RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED",
        })
        readiness_md = f"""# H1 Readiness Decision

**Generated:** {now_iso()}  
**Stop:** WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION

## Decisions

| Gate | Decision |
|---|---|
| Shared gradient path | {decisions['shared_gradient_path']} |
| Exact Shared continuation | {decisions['exact_shared_continuation']} |
| Donor compatibility | {decisions['donor_compatibility']} |
| Production Shared checkpoint | {decisions['production_shared_checkpoint']} |
| Child-process accounting | {decisions['child_process_accounting']} |
| Cumulative budget enforcement | {decisions['cumulative_budget_enforcement']} |
| H1 execution readiness (runtime) | {decisions['h1_execution_readiness']} |
| H1 scientific | NOT_VERIFIED |
| Computational savings | NOT_VERIFIED |

H1 matched 300k execution is **not** started. Separate user authorization is required.
"""
        (OUT / "H1_READINESS_DECISION.md").write_text(readiness_md, encoding="utf-8")
        write_h1_proposals(decisions)

        report_payload = {
            "generated_at": now_iso(),
            "status": "complete" if h1_ready else "complete_with_failures",
            "decisions": decisions,
            "donor_digest": donor.get("content_digest"),
            "exact_equal": exact_ok,
            "budget_totals": attempted,
        }
        write_report_fa(report_payload)
        write_json(EVIDENCE / "RAW_COMPLETE.json", {
            **raw,
            "status": report_payload["status"],
            "decisions": decisions,
            "comparison_all_equal": exact_ok,
            "wall_seconds": perf_counter() - wall0,
        })

        deliverables = [
            OUT / "SHARED_RUNTIME_QUALIFICATION_REPORT_FA.md",
            OUT / "SHARED_EXACT_CONTINUATION.json",
            OUT / "SHARED_GRADIENT_VERIFICATION.json",
            OUT / "SHARED_CHECKPOINT_VERIFICATION.json",
            OUT / "DONOR_BANK_VERIFICATION.json",
            OUT / "SUBPROCESS_RESOURCE_RECEIPTS.json",
            OUT / "RESOURCE_ACCOUNTING_VERIFICATION.json",
            OUT / "H1_READINESS_DECISION.md",
            OUT / "H1_MATCHED_PROTOCOL_PROPOSAL.md",
            OUT / "H1_MATCHED_PROTOCOL_PROPOSAL.json",
            OUT / "H1_AUTHORIZATION_PROPOSAL.json",
            OUT / "AUTHORIZATION.json",
        ]
        manifest = sha_manifest(deliverables + [
            AUTH_LEDGER,
            DURABLE_BUDGET / "attempts.jsonl",
            EVIDENCE / "donor_bank_receipt.json",
            EVIDENCE / "s1_receipt.json",
            EVIDENCE / "s2_publish_receipt.json",
            EVIDENCE / "s2_continue_receipt.json",
            WORKER,
            ROOT / "scripts/run_shared_runtime_qualification.py",
        ])
        write_json(OUT / "SHA256_MANIFEST.json", manifest)
        zpath = package_zip(deliverables + [OUT / "SHA256_MANIFEST.json"])

        update_project_state(
            phase_status="WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION",
            next_action="WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION",
            report="handover/phase_h1_runtime/SHARED_RUNTIME_QUALIFICATION_REPORT_FA.md",
            review_zip=str(zpath.relative_to(ROOT)).replace("\\", "/"),
            h1_shared_runtime_qualification={
                "status": report_payload["status"],
                "authorized_by": "user Authorize Final Shared SAC Runtime Qualification",
                "authorization_sha256": digest,
                "decisions": decisions,
                "output": str(OUT.relative_to(ROOT)).replace("\\", "/"),
                "wall_seconds": perf_counter() - wall0,
            },
            acceptance={
                **read_json(ROOT / "research/master_plan/PROJECT_STATE.json").get("acceptance", {}),
                "h1_shared_prep": "OFFLINE_COMPLETE",
                "h1_shared_runtime_qualification": (
                    "GO_RUNTIME_H1_NOT_VERIFIED" if h1_ready else "NO_GO_SEE_DECISIONS"
                ),
                "scientific_h1": "NOT_VERIFIED",
                "computational_savings_qualification": "NO_GO",
            },
            recommended_next=(
                "Authorize H1 matched scientific execution only if runtime gates are GO; "
                "do not start 300k automatically"
            ),
        )
        # NEXT_ACTION
        (ROOT / "research/master_plan/NEXT_ACTION.md").write_text(
            "# اقدام بعدی CARD-X\n\n"
            '<div dir="rtl" lang="fa">\n\n'
            "**مرز:** <code dir=\"ltr\">WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION</code>\n\n"
            "صلاحیت runtime مسیر Shared تمام شد. اجرای علمی H1 (۳۰۰k جفت‌شده) شروع نشود مگر با مجوز صریح جدید.\n\n"
            "- گزارش: <code dir=\"ltr\">handover/phase_h1_runtime/SHARED_RUNTIME_QUALIFICATION_REPORT_FA.md</code>\n"
            "- آمادگی: <code dir=\"ltr\">handover/phase_h1_runtime/H1_READINESS_DECISION.md</code>\n"
            "- پیشنهاد مجوز: <code dir=\"ltr\">handover/phase_h1_runtime/H1_AUTHORIZATION_PROPOSAL.json</code>\n\n"
            "</div>\n",
            encoding="utf-8",
        )
        print(json.dumps({
            "ok": h1_ready,
            "decisions": decisions,
            "wall_seconds": perf_counter() - wall0,
            "zip": str(zpath),
        }, indent=2))
        return 0 if h1_ready else 2
    except Exception as exc:
        write_json(EVIDENCE / "FAILURE.json", {
            "error": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(),
            "wall_seconds": perf_counter() - wall0,
        })
        # Preserve durable journal/ledger; do not auto-retry.
        update_project_state(
            phase_status="WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION",
            next_action="WAIT_AT_H1_SCIENTIFIC_EXECUTION_AUTHORIZATION",
            h1_shared_runtime_qualification={
                "status": "FAILED_PRESERVE_EVIDENCE",
                "authorization_sha256": digest,
                "error": f"{type(exc).__name__}: {exc}",
            },
        )
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
