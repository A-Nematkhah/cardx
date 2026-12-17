"""CARD-X integrated live smoke entrypoint.

Usage:
  python -m cardx.integrated.live_smoke --authorization PATH --run-root PATH [--offline-gates-only]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from typing import Any, Mapping

from cardx.auth_seal import seal_authorization, verify_authorization_digest
from cardx.config import Config
from cardx.files import file_sha256
from cardx.h2.contracts import (
    EXPECTED_DONOR_DIGEST,
    EXPECTED_DONOR_PATH,
    ArmSpec,
    ReplayRegime,
)
from cardx.h2.source import bind_existing_frozen_donor
from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec, SCHEMA_VERSION, TermSpec
from cardx.h5.contracts import H5Error
from cardx.integrated.execution import IntegratedExecutionOwner
from cardx.integrated.live_driver import (
    EPISODE_MAX_STEPS,
    DeterministicTestBackend,
    LiveThinDriver,
    admit_and_seal_accepted_only,
    gen1_launch_ledger,
    verify_campaign_grant,
    verify_campaign_runtime,
    verify_external_authorization,
)
from cardx.integrated.verification import FinalistStatus
from cardx.resources import AuthorizationLedger, BudgetExceeded, BudgetJournal, memory_bytes
from cardx.transitions import write_json, writer_lock

ROOT = Path(__file__).resolve().parents[3]

def verify_episode_bound() -> int:
    from cardx.crowdnav import CROWDNAV_TASKS

    task = CROWDNAV_TASKS["circle-crossing-v0"]
    bound = int(float(task["time_limit"]) / float(task["time_step"]))
    if bound != EPISODE_MAX_STEPS:
        raise H5Error(f"episode bound mismatch: {bound} != {EPISODE_MAX_STEPS}")
    return bound


def mock_proposals() -> dict[str, ModularRewardSpec]:
    maps = archived_modular_specs()
    return {"slot_0": maps["A"], "slot_1": maps["B"], "slot_2": maps["C"]}


def no_goal_parent() -> ModularRewardSpec:
    return ModularRewardSpec(
        schema_version=SCHEMA_VERSION,
        components=(
            TermSpec("clearance_normalized@1", {"margin_m": 0.3}, 1.0),
            TermSpec("stall@1", {"speed_m_s": 0.05, "goal_distance_m": 1.0}, 0.05),
        ),
    )


def build_sealed_authorization(
    *,
    run_root: Path,
    sealed: Mapping[str, Any],
    generation_slots: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Researcher-facing sealed authorization for the bounded integrated smoke."""
    verify_episode_bound()
    cfg = Config(
        seed=9_100_001,
        steps=2_000,
        checkpoint_every=500,
        shard_size=500,
        threads=1,
        validation_seed=9_200_001,
        validation_episodes=20,
        validation_start_case=0,
        sac_profile="legacy",
    )
    candidate_configs: dict[str, Any] = {}
    modular_by_candidate: dict[str, Any] = {}
    modular_ids: list[str] = []
    for gen_name, slots in generation_slots.items():
        for slot, meta in slots.items():
            cid = f"{gen_name}_{slot}"
            identity = meta["identity"]
            modular_ids.append(cid)
            modular_by_candidate[cid] = {
                "artifact": meta["path"],
                "identity": identity,
                "spec_sha256": meta["spec_digest"],
            }
            candidate_configs[cid] = {
                "config": asdict(cfg),
                "scenario": {
                    "member_id": cid,
                    "network_seed": 9_100_001 + len(candidate_configs),
                    "learner_seed": 9_100_101 + len(candidate_configs),
                    "train_env_seed": 9_100_201 + len(candidate_configs),
                    "train_start_case": 0,
                    "validation_seed": 9_200_001,
                    "development_panel_id": "integrated-live-smoke-dev",
                    "evaluation_authorized": True,
                },
                "horizon": 2_000,
                "reward_id": identity["reward_id"],
                "reward_sha256": identity["composer_sha256"],
                "modular_artifact": meta["path"],
                "fingerprint_steps": [500, 1000, 2000],
                "recovery_every": 500,
                "execution_id": cid,
            }
    first = next(iter(modular_by_candidate.values()))
    body = {
        "authorized": True,
        "status": "AUTHORIZED_CARDX_INTEGRATED_LIVE_SMOKE",
        "scope": "H2_LIVE_OR_SMOKE",
        "h4_qualification": "H4_LIVE_ENGINEERING_QUALIFICATION",
        "execution_mode": "LIVE_SMOKE",
        "live_execution_enabled": True,
        "require_immutable_digest": True,
        "authorization_id": "cardx-integrated-live-smoke-2026-12-15",
        "experiment_id": "cardx-integrated-live-smoke-v1",
        "policy": "SHARED_THIN_3_SMOKE_V1",
        "generations_authorized": 2,
        "slots_per_generation": 3,
        "h3_enabled": False,
        "component_cache": "OFF",
        "authorizes_policy_release": False,
        "scientific_qualification_claimed": False,
        "modular_live_enabled": True,
        "modular_candidate_ids": modular_ids,
        "modular_by_candidate": modular_by_candidate,
        "modular_artifact": first["artifact"],
        "modular_reward_identity": first["identity"],
        "modular_spec_sha256": first["spec_sha256"],
        "donor": {
            "mode": "EXISTING_FROZEN",
            "path": EXPECTED_DONOR_PATH,
            "expected_digest": EXPECTED_DONOR_DIGEST,
            "shared_ratio": 0.5,
            "recharge_historical_acquisition": False,
        },
        "interaction_limits": {
            "train_probe": 9_000,
            "development": 48_000 + 40_000,
            "reconstruction": 2_000,
        },
        "development_episode_ceiling": 240,
        "verification_episode_ceiling": 200,
        "committed_training_ceiling": 7_000,
        "attempted_gradient_update_ceiling": 8_800,
        "wall_ceiling_seconds": 7_200,
        "elapsed_ceiling_seconds": 14_400,
        "cpu_ceiling_seconds": 7_200,
        "peak_process_tree_ram_bytes": 8 << 30,
        "min_available_ram_bytes": 3 << 30,
        "min_free_disk_bytes": 50 << 30,
        "max_additional_disk_bytes": 5 << 30,
        "provider_calls": 0,
        "allow_physical_operation_retries": False,
        "episode_max_steps": EPISODE_MAX_STEPS,
        "verification_scenario_registry": {"panel_id": "integrated-smoke-verification", "seed": 9_300_001, "start_case": 0},
        "candidate_configs": candidate_configs,
        "run_root": str(run_root.resolve()),
    }
    return seal_authorization(body)


def arms_from_sealed(gen_prefix: str, sealed: Mapping[str, Any]) -> list[ArmSpec]:
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    arms = []
    for i, slot in enumerate(("slot_0", "slot_1", "slot_2")):
        if slot not in sealed:
            continue
        meta = sealed[slot]
        cid = f"{gen_prefix}_{slot}"
        arms.append(
            ArmSpec(
                candidate_id=cid,
                reward_id=meta["identity"]["reward_id"],
                reward_sha256=meta["identity"]["composer_sha256"],
                lineage=f"L_{cid}",
                ordinal=i,
                network_seed=9_100_001 + i,
                learner_seed=9_100_101 + i,
                train_env_seed=9_100_201 + i,
                regime=ReplayRegime.FROZEN_SHARED_REPLAY,
                shared_ratio=0.5,
                donor_digest=donor.donor_digest,
            )
        )
    if len(arms) != 3:
        raise H5Error("live smoke requires exactly three admitted candidates")
    return arms


class CampaignPaused(RuntimeError):
    """A requested stop was observed at a dispatch boundary."""


class SubprocessLiveBackend:
    """Dispatches train/eval to fresh-process workers under sealed authorization."""

    def __init__(self, *, authorization_path: Path, run_root: Path, search_id: str):
        self.authorization_path = Path(authorization_path)
        self.run_root = Path(run_root).resolve()
        self.search_id = search_id
        self.worker = ROOT / "scripts" / "_integrated_live_segment_worker.py"
        self.eval_worker = ROOT / "scripts" / "_integrated_live_eval_worker.py"
        self.pending_replay: list[str] = []

    def prepare_recovery(self) -> None:
        """Check the durable operation sequence and each candidate's latest frontier."""
        from cardx.experience.checkpoint_ext import verify_shared_checkpoint
        from cardx.integrated.external_llm_interface import load_json_strict
        from cardx.recording import checkpoint_link

        auth = load_json_strict(self.authorization_path)
        report = self.accounting_snapshot(auth)
        if report["unresolved_dispatch"] or report["failed_attempts"] or report["unknown_reserved"]:
            raise H5Error("ambiguous or failed worker operation requires researcher reconciliation")
        latest = {}
        for claim in AuthorizationLedger(self.run_root / ".dispatch" / "claims.jsonl").entries():
            attempt_id, expected = claim["attempt_key"], claim["metadata"]
            payload = self._settled_receipt(self.run_root / "receipts" / f"{attempt_id}.json", attempt_id, expected)
            if "step" in expected:
                latest[expected["candidate_id"]] = payload
        candidates = self.run_root / "candidates"
        seen = {p.name for p in candidates.iterdir() if p.is_dir()} if candidates.is_dir() else set()
        if seen != set(latest):
            raise H5Error("candidate directories disagree with settled training frontiers")
        for cid, receipt in latest.items():
            root = candidates / cid
            directory, cursor = checkpoint_link(root)
            if (root / "checkpoint_pending.json").exists() or (
                cursor["step"] != receipt["step"]
                or load_json_strict(root / "h2_binding.json").get("absolute_committed_fidelity") != receipt["step"]
                or directory != Path(receipt["checkpoint_directory"]).resolve()
                or file_sha256(directory / "checkpoint.json") != receipt["checkpoint_digest"]
                or file_sha256(directory / "shared_checkpoint_complete.json") != receipt["shared_manifest_sha256"]
            ):
                raise H5Error(f"unverified checkpoint frontier for {cid}")
            verify_shared_checkpoint(directory)
        self.pending_replay = report["settled_dispatch_order"]

    def accounting_snapshot(self, auth: Mapping[str, Any]) -> dict[str, Any]:
        from cardx.integrated.campaign_ledger import summarize_worker_journal

        return summarize_worker_journal(self.run_root, auth)

    def _run(self, cmd: list[str]) -> None:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
        log_path = self.run_root / "worker.log"
        with log_path.open("ab") as log:
            with subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT) as proc:
                while True:
                    publish_heartbeat(self.run_root, "WORKER_ACTIVE", worker_pid=proc.pid)
                    try:
                        code = proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        continue
                    break
        if code != 0:
            raise RuntimeError(f"worker failed rc={code}; see {log_path}")

    def _settled_receipt(self, receipt: Path, attempt_id: str, expected: Mapping[str, Any]) -> dict[str, Any]:
        from cardx.integrated.external_llm_interface import load_json_strict

        payload = load_json_strict(receipt)
        auth = load_json_strict(self.authorization_path)
        journal = BudgetJournal(
            self.run_root / "budget", auth["interaction_limits"], create=False,
            sealed_authorization=auth,
        )
        settlement = journal.snapshot()["settlements"].get(attempt_id)
        if (
            payload.get("attempt_id") != attempt_id
            or any(payload.get(key) != value for key, value in expected.items())
            or not settlement or settlement.get("status") != "complete"
            or settlement.get("receipt_sha256") != file_sha256(receipt)
        ):
            raise H5Error(f"unbound receipt or incomplete journal settlement: {attempt_id}")
        used = settlement["used"]
        if "step" in expected:
            if (payload.get("train_charged") != used["train_probe"]
                    or payload.get("train_committed") != settlement["committed"]["train_probe"]
                    or payload.get("recon_charged") != used["reconstruction"]):
                raise H5Error(f"training receipt disagrees with journal cost: {attempt_id}")
        elif (
            payload.get("charged_evaluation_interactions") != used["development"]
            or payload.get("physical_evaluation_steps") != settlement["physical"]["development"]
        ):
            raise H5Error(f"evaluation receipt disagrees with journal cost: {attempt_id}")
        return {
            **payload, "settlement_status": "complete", "journal_settlement": settlement,
            **{key: settlement[key] for key in ("wall_seconds", "cpu_seconds", "updates_started", "updates_completed")},
        }

    def recovery_receipt(self, attempt_id: str, expected: Mapping[str, Any]) -> dict[str, Any] | None:
        if self.pending_replay and self.pending_replay[0] != attempt_id:
            raise H5Error(f"scheduler replay diverged at {attempt_id}")
        receipt = self.run_root / "receipts" / f"{attempt_id}.json"
        if not receipt.is_file():
            if self.pending_replay:
                raise H5Error(f"missing settled receipt during replay: {attempt_id}")
            return None
        payload = self._settled_receipt(receipt, attempt_id, expected)
        if self.pending_replay:
            self.pending_replay.pop(0)
        return {**payload, "recovered_receipt": True}

    def _claim_dispatch(self, attempt_id: str, expected: Mapping[str, Any],
                        budgets: Mapping[str, int] | None = None) -> None:
        if (self.run_root / "STOP").is_file():
            raise CampaignPaused(f"paused before {attempt_id}")
        # A crash before a receipt leaves an ambiguous dispatch. Keep the claim durable.
        AuthorizationLedger(self.run_root / ".dispatch" / "claims.jsonl").seal_open(
            authorization_sha256=attempt_id, attempt_key=attempt_id, interactions=budgets or {}, metadata=dict(expected),
        )

    def train_until(self, **kwargs) -> dict[str, Any]:
        attempt_id = str(kwargs["attempt_id"])
        receipt = self.run_root / "receipts" / f"{attempt_id}.json"
        receipt.parent.mkdir(parents=True, exist_ok=True)
        expected = {"candidate_id": kwargs["candidate_id"], "step": int(kwargs["target"])}
        if receipt.is_file() or self.pending_replay:
            raise H5Error(f"existing operation must be replayed before training: {attempt_id}")
        cand = kwargs["candidate_id"]
        link = self.run_root / "candidates" / cand / "checkpoint_link.json"
        resume = bool(kwargs.get("resume"))
        if resume != link.is_file():
            raise H5Error(f"training dispatch disagrees with durable frontier: {attempt_id}")
        cmd = [
            sys.executable,
            "-B",
            str(self.worker),
            "--authorization",
            str(self.authorization_path),
            "--run-root",
            str(self.run_root),
            "--search-id",
            self.search_id,
            "--candidate-id",
            cand,
            "--target",
            str(kwargs["target"]),
            "--attempt-id",
            attempt_id,
            "--train-budget",
            str(max(1, int(kwargs["train_budget"]))),
            "--recon-budget",
            str(kwargs["recon_budget"] if resume else 0),
            "--receipt",
            str(receipt),
        ]
        if resume:
            cmd.append("--resume")
        self._claim_dispatch(attempt_id, expected, {
            "train_probe": int(kwargs["train_budget"]), "development": 0,
            "reconstruction": int(kwargs["recon_budget"]) if resume else 0,
        })
        self._run(cmd)
        return self._settled_receipt(receipt, attempt_id, expected)

    def evaluate_development(self, **kwargs) -> dict[str, Any]:
        return self._eval(kind="development", **kwargs)

    def evaluate_verification(self, **kwargs) -> dict[str, Any]:
        return self._eval(kind="verification", **kwargs)

    def _eval(self, *, kind: str, **kwargs) -> dict[str, Any]:
        attempt_id = str(kwargs["attempt_id"])
        receipt = self.run_root / "receipts" / f"{attempt_id}.json"
        receipt.parent.mkdir(parents=True, exist_ok=True)
        expected = {
            "candidate_id": kwargs["candidate_id"], "train_age": int(kwargs["train_age"]),
            "episodes": int(kwargs["episodes"]), "kind": kind,
        }
        if kwargs.get("checkpoint_digest"):
            expected["checkpoint_digest"] = kwargs["checkpoint_digest"]
        if receipt.is_file() or self.pending_replay:
            raise H5Error(f"existing operation must be replayed before evaluation: {attempt_id}")
        cmd = [
            sys.executable,
            "-B",
            str(self.eval_worker),
            "--authorization",
            str(self.authorization_path),
            "--run-root",
            str(self.run_root),
            "--candidate-id",
            kwargs["candidate_id"],
            "--train-age",
            str(kwargs["train_age"]),
            "--episodes",
            str(kwargs["episodes"]),
            "--attempt-id",
            attempt_id,
            "--development-budget",
            str(kwargs["development_budget"]),
            "--kind",
            kind,
            "--receipt",
            str(receipt),
        ]
        if kwargs.get("checkpoint_digest"):
            cmd.extend(["--checkpoint-digest", str(kwargs["checkpoint_digest"])])
        self._claim_dispatch(attempt_id, expected, {
            "train_probe": 0, "development": int(kwargs["development_budget"]), "reconstruction": 0,
        })
        self._run(cmd)
        return self._settled_receipt(receipt, attempt_id, expected)


def publish_heartbeat(root: Path, phase: str, **fields: Any) -> None:
    from time import time

    write_json(root / "HEARTBEAT.json", {
        "phase": phase, "controller_pid": os.getpid(), "epoch_seconds": time(), **fields,
    })


def run_offline_gates(evidence: Path) -> dict[str, Any]:
    """Mandatory offline gates through the live entrypoint with deterministic workers."""
    evidence.mkdir(parents=True, exist_ok=True)
    verify_episode_bound()
    results: dict[str, Any] = {"episode_max_steps": EPISODE_MAX_STEPS}

    # External authorization mandatory / altered rejected
    bad = {"authorized": True, "scope": "H2_LIVE_OR_SMOKE"}
    try:
        verify_external_authorization(bad)
        results["altered_auth_rejected"] = False
    except H5Error:
        results["altered_auth_rejected"] = True

    tmp = evidence / "_offline_gate_workspace"
    tmp.mkdir()

    proposals = mock_proposals()
    sealed = admit_and_seal_accepted_only(root=tmp, generation_id="g1", proposals=proposals)
    results["h4_admission_complete"] = sealed["admission"]["status"] == "complete"

    # Duplicate slot cannot launch
    dup = {"slot_0": proposals["slot_0"], "slot_1": proposals["slot_0"], "slot_2": proposals["slot_2"]}
    dup_out = admit_and_seal_accepted_only(root=tmp, generation_id="g_dup", proposals=dup)
    results["duplicate_slot_not_fully_admitted"] = dup_out["admission"]["status"] != "complete"

    # Overwrite forbidden
    overwrite_rejected = False
    try:
        admit_and_seal_accepted_only(root=tmp, generation_id="g1", proposals=proposals)
    except H5Error:
        overwrite_rejected = True
    results["overwrite_sealed_rejected"] = overwrite_rejected

    # Build minimal sealed auth for driver gates
    auth = build_sealed_authorization(
        run_root=tmp,
        sealed=sealed["sealed"],
        generation_slots={"g1": sealed["sealed"]},
    )
    # Shrink ceilings for offline gate dispatch tests
    auth["interaction_limits"] = {"train_probe": 100, "development": 1000, "reconstruction": 10}
    auth["development_episode_ceiling"] = 40
    auth["verification_episode_ceiling"] = 100
    auth.pop("authorization_sha256", None)
    auth = seal_authorization(auth)
    verify_authorization_digest(auth)

    # Future observations cannot influence
    from cardx.integrated.live_driver import FrontierObservationStore
    from cardx.h2.contracts import Observation

    frontier = FrontierObservationStore()
    frontier.record(Observation("r0", 500, 10, 0))
    future_blocked = False
    try:
        frontier.reveal("r0", 1000)
    except H5Error:
        future_blocked = True
    results["future_observation_blocked"] = future_blocked

    # Missing budget prevents dispatch
    backend = DeterministicTestBackend(refuse_train=True)
    driver = LiveThinDriver(authorization=auth, backend=backend, root=tmp / "drv", policy="SHARED_THIN_3_SMOKE_V1")
    arms = arms_from_sealed("g1", sealed["sealed"])
    # Remap arm ids to match auth candidate_configs keys if needed — use simple ids for gate
    from cardx.h2.contracts import ArmSpec as AS

    donor = bind_existing_frozen_donor(verify_filesystem=False)
    simple_arms = [
        AS(
            f"c{i}",
            f"r{i}",
            sha256(f"r{i}".encode()).hexdigest(),
            f"L{i}",
            i,
            1,
            2,
            3,
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=0.5,
            donor_digest=donor.donor_digest,
        )
        for i in range(3)
    ]
    # Patch auth candidate configs for simple arms
    cfg0 = next(iter(auth["candidate_configs"].values()))
    auth2 = dict(auth)
    auth2["candidate_configs"] = {f"c{i}": dict(cfg0, reward_id=f"r{i}") for i in range(3)}
    auth2["modular_candidate_ids"] = [f"c{i}" for i in range(3)]
    auth2.pop("authorization_sha256", None)
    auth2 = seal_authorization(auth2)
    backend.eval_plan = {
        ("c0", 500): {"clean": 12, "unsafe": 0, "settlement_status": "complete"},
        ("c1", 500): {"clean": 11, "unsafe": 0, "settlement_status": "complete"},
        ("c2", 500): {"clean": 10, "unsafe": 1, "settlement_status": "complete"},
    }
    driver2 = LiveThinDriver(authorization=auth2, backend=backend, root=tmp / "drv2", policy="SHARED_THIN_3_SMOKE_V1")
    budget_blocked = False
    try:
        driver2.run_generation(search_id="gate-budget", arms=simple_arms, generation_index=1)
    except BudgetExceeded:
        budget_blocked = True
    results["missing_budget_blocks_dispatch"] = budget_blocked

    # Happy-path deterministic selection + verification states
    backend_ok = DeterministicTestBackend()
    for cid, clean in (("c0", 14), ("c1", 12), ("c2", 10)):
        backend_ok.eval_plan[(cid, 500)] = {"clean": clean, "unsafe": 0, "settlement_status": "complete"}
    backend_ok.eval_plan[("c0", 1000)] = {"clean": 13, "unsafe": 0, "settlement_status": "complete"}
    backend_ok.eval_plan[("c1", 1000)] = {"clean": 11, "unsafe": 0, "settlement_status": "complete"}
    backend_ok.eval_plan[("c0", 2000)] = {"clean": 14, "unsafe": 0, "settlement_status": "complete"}
    backend_ok.verify_plan["c0"] = {
        "clean": 60,
        "unsafe": 2,
        "settlement_status": "complete",
        "scenario_count": 100,
    }
    auth3 = dict(auth2)
    auth3["interaction_limits"] = {"train_probe": 20_000, "development": 200_000, "reconstruction": 2_000}
    auth3["development_episode_ceiling"] = 240
    auth3["verification_episode_ceiling"] = 200
    auth3["generations_authorized"] = 2
    auth3.pop("authorization_sha256", None)
    auth3 = seal_authorization(auth3)
    drv3_root = tmp / "drv3"

    def _plant_genuine_checkpoint(root: Path, candidate_id: str, train_age: int) -> str:
        """Offline-gate fixture: durable checkpoint identity without simulator interactions."""
        directory = root / "candidates" / candidate_id / "checkpoints" / f"step-{train_age}"
        directory.mkdir(parents=True, exist_ok=True)
        payload = {"training_steps": int(train_age), "gate_fixture": True}
        ckpt = directory / "checkpoint.json"
        ckpt.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
        digest = file_sha256(ckpt)
        write_json(
            root / "candidates" / candidate_id / "checkpoint_link.json",
            {
                "version": 1,
                "path": f"checkpoints/step-{train_age}",
                "cursor": {"step": int(train_age), "head": True},
                "checkpoint_sha256": digest,
            },
        )
        return digest

    # Bind the successful fixture to the actual admitted reward identities.
    backend_ok.eval_plan = {
        (arms[int(cid[1:])].candidate_id, age): row
        for (cid, age), row in backend_ok.eval_plan.items()
    }
    backend_ok.verify_plan = {arms[0].candidate_id: backend_ok.verify_plan["c0"]}
    _plant_genuine_checkpoint(drv3_root, arms[0].candidate_id, 2000)
    driver3 = LiveThinDriver(authorization=auth3, backend=backend_ok, root=drv3_root, policy="SHARED_THIN_3_SMOKE_V1")
    out = driver3.run_generation(search_id="gate-ok", arms=arms, generation_index=1)
    results["verified_or_failed_status"] = out["status"]
    results["no_policy_publish"] = out.get("publish_policy") is False
    results["train_ops_recorded"] = any(c["op"] == "train" for c in backend_ok.calls)
    results["eval_ops_recorded"] = any(c["op"] == "eval" for c in backend_ok.calls)

    # A deterministic mock provider consumes verified feedback. Generation 2
    # exercises admission and deliberate abstention with its own candidate IDs.
    feedback = {
        "generation": 1, "candidate_id": out["candidate_id"],
        "status": out["status"], "reward_spec_sha256": out["reward_spec_sha256"],
        "clean": out["verification_clean"], "unsafe": out["verification_unsafe"],
    }
    if feedback["status"] != FinalistStatus.VERIFIED.value:
        raise H5Error("mock refinement requires verified feedback")
    winner_slot = feedback["candidate_id"].removeprefix("g1_")
    ordered = [spec for slot, spec in proposals.items() if slot != winner_slot]
    ordered.append(proposals[winner_slot])
    next_generation = admit_and_seal_accepted_only(
        root=tmp, generation_id="g2", proposals=dict(zip(proposals, ordered)),
    )
    next_arms = arms_from_sealed("g2", next_generation["sealed"])
    for arm in next_arms:
        for age in (500, 1000, 2000):
            backend_ok.eval_plan[(arm.candidate_id, age)] = {
                "clean": 2, "unsafe": 3, "settlement_status": "complete",
            }
    second = driver3.run_generation(search_id="gate-ok-g2", arms=next_arms, generation_index=2)
    results["mock_second_generation_abstained"] = second["status"] == FinalistStatus.ABSTAINED.value
    write_json(evidence / "MOCK_PIPELINE_RECEIPT.json", {
        "classification": "DETERMINISTIC_FIXTURE",
        "gen1_admission": sealed["admission"], "gen1_result": out,
        "feedback": feedback, "gen2_admission": next_generation["admission"],
        "gen2_result": second, "dispatch": backend_ok.calls,
        "simulator_interactions": 0, "real_provider_calls": 0, "policy_release": False,
    })

    # Gen2 without auth allocation rejected
    auth1 = dict(auth3)
    auth1["generations_authorized"] = 1
    auth1.pop("authorization_sha256", None)
    auth1 = seal_authorization(auth1)
    driver4 = LiveThinDriver(authorization=auth1, backend=backend_ok, root=tmp / "drv4", policy="SHARED_THIN_3_SMOKE_V1")
    gen2_blocked = False
    try:
        driver4.run_generation(search_id="gate-g2", arms=simple_arms, generation_index=2)
    except H5Error:
        gen2_blocked = True
    results["gen2_without_allocation_blocked"] = gen2_blocked

    # Synthetic evidence cannot enter operational H5
    owner = IntegratedExecutionOwner(tmp / "h5own")
    eng = owner.engineering_h5_fixture_child(
        parent_spec=no_goal_parent(),
        independent_a=proposals["slot_0"],
        independent_b=proposals["slot_1"],
        candidate_slot="slot_2",
    )
    results["engineering_fixture_not_operational"] = eng["operational_authorized"] is False

    # Mismatched verification cannot be VERIFIED
    from cardx.integrated.verification import begin_verification, bind_provisional_finalist, apply_verification_evidence

    prov = bind_provisional_finalist(
        candidate_id="c0",
        checkpoint_digest="a" * 64,
        executable_sha256="b" * 64,
        reward_spec_sha256="c" * 64,
        train_age=2000,
    )
    pending = begin_verification(prov)
    mismatch_rejected = False
    try:
        apply_verification_evidence(
            pending,
            candidate_id="c0",
            checkpoint_digest="d" * 64,
            executable_sha256="b" * 64,
            reward_spec_sha256="c" * 64,
            clean=60,
            unsafe=1,
            episodes=100,
            settlement_status="complete",
            scenario_count=100,
        )
    except H5Error:
        mismatch_rejected = True
    results["mismatched_verification_rejected"] = mismatch_rejected

    results["all_mandatory_offline_gates"] = all(
        [
            results["altered_auth_rejected"],
            results["h4_admission_complete"],
            results["duplicate_slot_not_fully_admitted"],
            results["overwrite_sealed_rejected"],
            results["future_observation_blocked"],
            results["missing_budget_blocks_dispatch"],
            results["train_ops_recorded"],
            results["eval_ops_recorded"],
            results["mock_second_generation_abstained"],
            results["gen2_without_allocation_blocked"],
            results["engineering_fixture_not_operational"],
            results["mismatched_verification_rejected"],
            results["no_policy_publish"],
        ]
    )
    write_json(evidence / "OFFLINE_ADMISSION_GATES.json", results)
    return results


def _unapproved_smoke_proposal(auth: Mapping[str, Any]) -> dict[str, Any]:
    proposal = {
        **auth,
        "authorized": False,
        "researcher_approved": False,
        "status": "PROPOSED_CARDX_INTEGRATED_LIVE_SMOKE",
    }
    proposal.pop("authorization_sha256", None)
    return proposal


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization", type=Path, default=None)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--offline-gates-only", action="store_true")
    parser.add_argument("--prepare-authorization-only", action="store_true")
    parser.add_argument("--execute", action="store_true", help="Execute live smoke after gates")
    parser.add_argument("--resume", action="store_true", help="Replay an existing live campaign under its original grant")
    args = parser.parse_args(argv)

    if args.resume and not args.execute:
        parser.error("--resume requires --execute")
    if args.execute:
        if args.authorization is None or not args.authorization.is_file():
            raise H5Error("execute mode requires --authorization pointing to an existing sealed file")
        from cardx.integrated.external_llm_interface import load_json_strict

        auth_path = args.authorization.resolve()
        auth = load_json_strict(auth_path)
        verify_external_authorization(auth)
        expected_policy = {
            "LIVE_SMOKE": "SHARED_THIN_3_SMOKE_V1",
            "LIVE_SCIENTIFIC_PILOT": "SHARED_THIN_3_V1",
        }[auth["execution_mode"]]
        if auth.get("policy") != expected_policy or auth.get("generations_authorized") not in (1, 2):
            raise H5Error("inconsistent integrated policy or generation allocation")
        digest = verify_campaign_grant(auth, args.run_root)
        if not args.resume:
            verify_campaign_runtime(auth)
        if args.resume:
            from cardx.integrated.live_driver import require_gen1_worker_launch

            require_gen1_worker_launch(auth, args.run_root)
        elif any((args.run_root / name).exists() for name in (
            "budget", "candidates", "receipts", "campaign_resource_ledger.json", "COMPLETE.json",
        )):
            raise H5Error("existing campaign requires separately qualified recovery")

    started = perf_counter()
    args.evidence.mkdir(parents=True, exist_ok=True)
    args.run_root.mkdir(parents=True, exist_ok=True)

    if args.offline_gates_only and not args.execute and not args.prepare_authorization_only:
        controller = args.run_root / ".controller"
        controller.mkdir(exist_ok=True)
        with writer_lock(controller):
            publish_heartbeat(args.run_root, "FIXTURE_ACTIVE")
            try:
                gates = run_offline_gates(args.evidence)
            except BaseException:
                publish_heartbeat(args.run_root, "FAILED")
                raise
            passed = gates.get("all_mandatory_offline_gates", False)
            publish_heartbeat(args.run_root, "COMPLETE" if passed else "FAILED")
        print(json.dumps({"status": "OFFLINE_GATES_PASS" if passed else "BLOCKED", "gates": gates}, indent=2))
        return 0 if passed else 2

    gates_path = args.evidence / "OFFLINE_ADMISSION_GATES.json"
    if args.execute and gates_path.is_file() and json.loads(gates_path.read_text(encoding="utf-8")).get(
        "all_mandatory_offline_gates"
    ):
        gates = json.loads(gates_path.read_text(encoding="utf-8"))
    else:
        gates = run_offline_gates(args.evidence)
    if not gates.get("all_mandatory_offline_gates"):
        write_json(
            args.evidence / "BLOCKER.json",
            {"blocker": "OFFLINE_ADMISSION_GATES_FAILED", "gates": gates},
        )
        print(json.dumps({"status": "BLOCKED", "gates": gates}, indent=2))
        return 2

    def _load_sealed_generation(generation_id: str) -> dict[str, Any]:
        from cardx.h4.integration import verify_sealed_modular_artifact

        sealed: dict[str, Any] = {}
        for slot in ("slot_0", "slot_1", "slot_2"):
            path = args.run_root / "artifacts" / generation_id / f"{slot}.reward.json"
            if not path.is_file():
                continue
            _, meta = verify_sealed_modular_artifact(path, allow_archive_only=True)
            binding = auth["modular_by_candidate"].get(f"{generation_id}_{slot}", {})
            if (
                binding.get("identity") != meta["identity"]
                or binding.get("spec_sha256") != meta["identity"]["spec_sha256"]
                or not binding.get("artifact") or Path(binding["artifact"]).resolve() != path.resolve()
            ):
                raise H5Error(f"reward artifact differs from grant: {generation_id}/{slot}")
            sealed[slot] = {
                "path": str(path),
                "identity": meta["identity"],
                "spec_digest": meta["identity"]["spec_sha256"],
                "status": "admitted",
            }
        if len(sealed) != 3:
            raise H5Error(f"expected 3 sealed artifacts for {generation_id}, found {sorted(sealed)}")
        return {"sealed": sealed, "admission": {"status": "complete"}}

    if args.execute:
        if not (args.run_root / "artifacts" / "gen1").exists():
            raise H5Error("execute mode requires previously sealed generation artifacts")
        g1 = _load_sealed_generation("gen1")
        g2 = _load_sealed_generation("gen2") if auth["generations_authorized"] == 2 else None
    elif args.prepare_authorization_only:
        proposals = mock_proposals()
        g1 = admit_and_seal_accepted_only(root=args.run_root, generation_id="gen1", proposals=proposals)
        parent = no_goal_parent()
        owner = IntegratedExecutionOwner(args.run_root / "h5_eng")
        eng = owner.engineering_h5_fixture_child(
            parent_spec=parent,
            independent_a=proposals["slot_0"],
            independent_b=proposals["slot_1"],
            candidate_slot="slot_2",
        )
        from cardx.h5.patch import apply_typed_patch, make_selective_goal_add_patch

        child_spec = apply_typed_patch(parent, make_selective_goal_add_patch(), allow_selective_only=True).child_spec
        g2_props = {"slot_0": proposals["slot_0"], "slot_1": proposals["slot_1"], "slot_2": child_spec}
        g2 = admit_and_seal_accepted_only(root=args.run_root, generation_id="gen2", proposals=g2_props)
        write_json(args.evidence / "ENGINEERING_H5_FIXTURE.json", eng)
        auth = build_sealed_authorization(
            run_root=args.run_root,
            sealed={**g1["sealed"], **{f"gen2_{k}": v for k, v in g2["sealed"].items()}},
            generation_slots={"gen1": g1["sealed"], "gen2": g2["sealed"]},
        )
        proposal = _unapproved_smoke_proposal(auth)
        proposal_path = args.run_root / "PROPOSED_EXECUTION_AUTHORIZATION.json"
        write_json(proposal_path, proposal)
        write_json(args.evidence / "PROPOSED_EXECUTION_AUTHORIZATION.json", proposal)
        print(json.dumps({
            "status": proposal["status"],
            "proposal_path": str(proposal_path),
            "execute": False,
        }, indent=2))
        return 0
    else:
        print(json.dumps({"status": "OFFLINE_GATES_PASS", "gates": gates, "execute": False}, indent=2))
        return 0

    # Live execution — authorization already loaded and verified above.
    auth_path = Path(auth_path)
    avail, _, _ = memory_bytes()
    disk = shutil.disk_usage(ROOT)
    if avail is not None and avail < int(auth["min_available_ram_bytes"]):
        raise BudgetExceeded("preflight RAM floor")
    if disk.free < int(auth["min_free_disk_bytes"]):
        raise BudgetExceeded("preflight disk floor")

    controller = args.run_root / ".controller"
    controller.mkdir(exist_ok=True)
    with writer_lock(controller):
        if args.resume:
            (args.run_root / "STOP").unlink(missing_ok=True)
        else:
            gen1_launch_ledger(args.run_root).seal_open(
                authorization_sha256=digest, attempt_key=str(args.run_root.resolve()),
                interactions=auth["interaction_limits"], metadata={"policy": auth["policy"]},
            )
        try:
            return _execute_smoke(args, auth_path, auth, g1, g2, started)
        except CampaignPaused:
            publish_heartbeat(args.run_root, "PAUSED")
            return 0
        except BaseException:
            publish_heartbeat(args.run_root, "FAILED")
            raise


def _execute_smoke(args, auth_path, auth, g1, g2, started):
    publish_heartbeat(args.run_root, "RECOVERING" if args.resume else "START")
    backend = SubprocessLiveBackend(
        authorization_path=auth_path, run_root=args.run_root, search_id="integrated-live-smoke"
    )
    driver = LiveThinDriver(
        authorization=auth, backend=backend, root=args.run_root, policy=auth["policy"],
    )
    if args.resume:
        driver.prepare_recovery()
    arms1 = arms_from_sealed("gen1", g1["sealed"])
    # Remap arm candidate_ids to match auth keys gen1_slot_*
    gen1_result = driver.run_generation(
        search_id="integrated-live-smoke-g1",
        arms=arms1,
        generation_index=1,
        force_restore_candidate=arms1[0].candidate_id,
    )
    write_json(args.evidence / "GENERATION_1_RESULT.json", gen1_result)
    write_json(args.evidence / "GENERATION_1_FEEDBACK.json", {
        "generation": 1, "status": gen1_result["status"],
        "candidate_id": gen1_result.get("candidate_id"), "reason": gen1_result.get("reason"),
        "development_looks": [row for row in driver.traces if row["event"] == "train_eval"],
        "execution_authorization_sha256": auth["authorization_sha256"],
    })

    gen2_result = None
    if g2 is not None and gen1_result["status"] != "VERIFICATION_PENDING":
        gen2_result = driver.run_generation(
            search_id="integrated-live-smoke-g2",
            arms=arms_from_sealed("gen2", g2["sealed"]),
            generation_index=2,
        )
        write_json(args.evidence / "GENERATION_2_RESULT.json", gen2_result)
    if backend.pending_replay:
        raise H5Error("settled operations remained after scheduler replay")

    summary = {
        "status": "COMPLETE",
        "wall_seconds": perf_counter() - started,
        "generation_1": gen1_result.get("status"),
        "generation_2": gen2_result and gen2_result["status"],
        "publish_policy": False,
        "provider_calls": 0,
        "scientific_claim": "NONE",
        "authorization_sha256": auth["authorization_sha256"],
    }
    write_json(args.evidence / "LIVE_SMOKE_SUMMARY.json", summary)
    write_json(args.run_root / "COMPLETE.json", summary)
    publish_heartbeat(args.run_root, "COMPLETE")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
