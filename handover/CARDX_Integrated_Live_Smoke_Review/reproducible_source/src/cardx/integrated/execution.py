"""Actual integrated offline execution entrypoint (H4→H1/H2→eval→H5).

No simulator, no SAC updates, no live launch. Injectable deterministic worker
receipts drive the real H2 policy / registry / verification / H5 transaction path.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from cardx.auth_seal import seal_authorization, verify_authorization_digest
from cardx.h2.contracts import (
    DEV_EPISODES,
    VERIFY_EPISODES,
    VERIFY_MAX_UNSAFE,
    VERIFY_MIN_CLEAN,
    ArmSpec,
    Observation,
    ReplayRegime,
    TaskMode,
)
from cardx.h2.engine import OfflineSearchEngine
from cardx.h2.registry import admit_search
from cardx.h2.replay import CurveStore, PrefixReplayer
from cardx.h4.composer import modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec
from cardx.h4.generation import REQUIRED_SLOTS, admit_three_slot_generation
from cardx.h4.integration import seal_modular_artifact, verify_sealed_modular_artifact
from cardx.h5.contracts import H5Error
from cardx.h5.decision import decide_refinement
from cardx.h5.durable_ledger import DurableRefinementLedger
from cardx.h5.evidence_store import (
    TrustedEvidenceStore,
    load_operational_feedback_evidence,
)
from cardx.h5.feedback import EVIDENCE_OPERATIONAL
from cardx.h5.transaction import execute_operational_refinement_transaction
from cardx.resources import BudgetJournal


EPISODE_MAX_STEPS = 200  # time_limit 50.0 / time_step 0.25


def _digest(obj: Any) -> str:
    return sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()


def make_generation_authorization(
    *,
    generation_id: str,
    authorized_generation_boundary: str,
    parent_spec_sha256: str,
    review_boundary_id: str,
    permitted_slots: Sequence[str] = REQUIRED_SLOTS,
    expected_child_executable_sha256: str | None = None,
    interaction_limits: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    body = {
        "scope": "CARDX_INTEGRATED_OFFLINE_OR_SMOKE",
        "generation_authorized": True,
        "generation_id": generation_id,
        "authorized_generation_boundary": authorized_generation_boundary,
        "parent_spec_sha256": parent_spec_sha256,
        "review_boundary_id": review_boundary_id,
        "permitted_slots": list(permitted_slots),
        "h3_enabled": False,
        "component_cache": "OFF",
        "authorizes_policy_release": False,
        "interaction_limits": dict(
            interaction_limits
            or {"train_probe": 10_000, "development": 50_000, "reconstruction": 5_000}
        ),
    }
    if expected_child_executable_sha256 is not None:
        body["expected_child_executable_sha256"] = expected_child_executable_sha256
    return seal_authorization(body)


@dataclass
class WorkerReceipt:
    """Injectable deterministic observation / verification receipt (not a real RL outcome)."""

    candidate_id: str
    t: int
    clean: int
    unsafe: int
    seconds_train: float = 1.0
    event: str = "ok"
    verification_clean: Optional[int] = None
    verification_unsafe: Optional[int] = None


def build_curve_store(receipts: Sequence[WorkerReceipt]) -> CurveStore:
    data: dict[str, dict[str, dict[int, Observation]]] = {"inject": {}}
    for r in receipts:
        data["inject"].setdefault(r.candidate_id, {})[int(r.t)] = Observation(
            candidate_id=r.candidate_id,
            t=int(r.t),
            clean=int(r.clean),
            unsafe=int(r.unsafe),
            seconds_train=float(r.seconds_train),
            event=r.event,
        )
    return CurveStore(data)


@dataclass
class IntegratedExecutionOwner:
    """Real integrated decision owner for offline qualification (no simulator)."""

    root: Path
    policy: str = "SHARED_THIN_3_V1"
    h3_enabled: bool = False
    component_cache: str = "OFF"
    traces: list[dict[str, Any]] = field(default_factory=list)
    _journal: BudgetJournal | None = field(default=None, init=False, repr=False)
    _ledger: DurableRefinementLedger | None = field(default=None, init=False, repr=False)
    _evidence: TrustedEvidenceStore | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.h3_enabled:
            raise H5Error("H3 must remain disabled")
        if self.component_cache != "OFF":
            raise H5Error("component cache must remain OFF")
        self.root = Path(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "artifacts").mkdir(exist_ok=True)
        (self.root / "checkpoints").mkdir(exist_ok=True)
        self._ledger = DurableRefinementLedger(self.root / "h5_ledger")
        self._evidence = TrustedEvidenceStore(self.root / "evidence")
        limits = {"train_probe": 20_000, "development": 100_000, "reconstruction": 10_000}
        sealed = seal_authorization(
            {
                "scope": "CARDX_INTEGRATED_OFFLINE_EXECUTION",
                "interaction_limits": limits,
                "h3_enabled": False,
                "component_cache": "OFF",
            }
        )
        self._journal = BudgetJournal(self.root / "budget", limits, sealed_authorization=sealed)
        self._authorization = sealed

    def _trace(self, event: str, **payload: Any) -> None:
        self.traces.append({"event": event, **payload})

    def admit_and_seal_generation(
        self,
        specs: Mapping[str, ModularRewardSpec],
        *,
        generation_id: str,
    ) -> dict[str, Any]:
        from cardx.integrated.live_driver import admit_and_seal_accepted_only

        out = admit_and_seal_accepted_only(root=self.root, generation_id=generation_id, proposals=specs)
        out["generation_id"] = generation_id
        out["fresh_learner_per_reward"] = True
        out["parent_checkpoint_continuation"] = False
        self._trace("admit_and_seal", generation_id=generation_id, status=out["admission"]["status"])
        return out

    def run_thin_search(
        self,
        *,
        search_id: str,
        arms: Sequence[ArmSpec],
        receipts: Sequence[WorkerReceipt],
        policy: str | None = None,
        verification_receipt: WorkerReceipt | None = None,
    ) -> dict[str, Any]:
        policy = policy or self.policy
        if len([a for a in arms if not a.is_donor]) != 3:
            raise H5Error("thin search requires exactly three non-donor candidates")
        state = admit_search(
            search_id=search_id,
            task=TaskMode.A_BEST_FEASIBLE_AT_H,
            policy=policy,
            arms=arms,
            live_execution_enabled=False,
        )
        store = build_curve_store(receipts)
        engine = OfflineSearchEngine(state, PrefixReplayer(store, "inject"), max_intents=80, case_name="inject")
        result = engine.run()

        # Independent verification of finalist — no unauthorized runner-up release.
        if result["selected"] and verification_receipt is not None:
            vc = int(verification_receipt.verification_clean
                     if verification_receipt.verification_clean is not None
                     else verification_receipt.clean)
            vu = int(verification_receipt.verification_unsafe
                     if verification_receipt.verification_unsafe is not None
                     else verification_receipt.unsafe)
            passed = vc >= VERIFY_MIN_CLEAN and vu <= VERIFY_MAX_UNSAFE
            state.verification_passed = passed
            state.verification_clean = vc
            state.verification_unsafe = vu
            state.cost.verification_episodes += VERIFY_EPISODES
            state.cost.evaluation_interactions += VERIFY_EPISODES * EPISODE_MAX_STEPS
            if not passed:
                result = dict(result)
                result["selected"] = None
                result["abstained"] = True
                result["stop_reason"] = "VERIFICATION_FAILED_NO_RUNNER_UP"
                result["verification_passed"] = False
                result["runner_up_release"] = False
            else:
                result = dict(result)
                result["verification_passed"] = True
                result["runner_up_release"] = False
        elif result.get("abstained"):
            result = dict(result)
            result["runner_up_release"] = False

        # Charge development looks already counted by engine; record authority owner.
        result["resource_owner"] = "BudgetJournal"
        result["authorization_sha256"] = self._authorization["authorization_sha256"]
        result["policy"] = policy
        result["h3_enabled"] = False
        result["component_cache"] = "OFF"
        result["dev_episodes_per_look"] = DEV_EPISODES
        result["episode_max_steps"] = EPISODE_MAX_STEPS
        self._trace("thin_search", search_id=search_id, **{k: result[k] for k in (
            "selected", "abstained", "stop_reason", "committed_train", "policy"
        ) if k in result})
        return result

    def maybe_h5_child(
        self,
        *,
        parent_spec: ModularRewardSpec,
        review_boundary_id: str,
        generation_id: str,
        candidate_slot: str,
        independent_a: ModularRewardSpec,
        independent_b: ModularRewardSpec,
        generation_authorization: Mapping[str, Any],
        look_a_refs: Mapping[str, Any],
        look_b_refs: Mapping[str, Any],
        run_id: str,
        candidate_id: str,
    ) -> dict[str, Any]:
        """Operational H5 from pre-existing trusted artifacts only — never manufactures receipts."""
        assert self._evidence is not None and self._ledger is not None
        parent_ident = modular_reward_identity(parent_spec)
        reward_sha = parent_spec.content_digest()
        exec_sha = parent_ident["composer_sha256"]
        look_a = load_operational_feedback_evidence(
            self._evidence,
            run_id=run_id,
            candidate_id=candidate_id,
            train_age=int(look_a_refs["train_age"]),
            chronological_cutoff=str(look_a_refs["chronological_cutoff"]),
            look_index=int(look_a_refs["look_index"]),
            review_boundary_id=review_boundary_id,
            checkpoint_digest=str(look_a_refs["checkpoint_digest"]),
            evaluation_receipt_sha256=str(look_a_refs["evaluation_receipt_sha256"]),
            paid_receipt_sha256=str(look_a_refs["paid_receipt_sha256"]),
            expected_reward_spec_sha256=reward_sha,
            expected_executable_sha256=exec_sha,
        )
        look_b = load_operational_feedback_evidence(
            self._evidence,
            run_id=run_id,
            candidate_id=candidate_id,
            train_age=int(look_b_refs["train_age"]),
            chronological_cutoff=str(look_b_refs["chronological_cutoff"]),
            look_index=int(look_b_refs["look_index"]),
            review_boundary_id=review_boundary_id,
            checkpoint_digest=str(look_b_refs["checkpoint_digest"]),
            evaluation_receipt_sha256=str(look_b_refs["evaluation_receipt_sha256"]),
            paid_receipt_sha256=str(look_b_refs["paid_receipt_sha256"]),
            expected_reward_spec_sha256=reward_sha,
            expected_executable_sha256=exec_sha,
        )
        if look_a.evidence_class != EVIDENCE_OPERATIONAL or look_b.evidence_class != EVIDENCE_OPERATIONAL:
            raise H5Error("maybe_h5_child requires operational_verified evidence")
        decision = decide_refinement(
            look_a,
            look_b,
            parent_spec=parent_spec,
            parent_executable_sha256=exec_sha,
            require_operational=True,
        )
        if not decision.selective_add_permitted:
            out = {
                "h5_edit": False,
                "decision": decision.code.value,
                "operational_authorized": False,
            }
            self._trace("h5_no_edit", **out)
            return out
        tx = execute_operational_refinement_transaction(
            review_id=review_boundary_id,
            generation_id=generation_id,
            candidate_slot=candidate_slot,
            parent_spec=parent_spec,
            look_a=look_a,
            look_b=look_b,
            independent_mock_a=independent_a,
            independent_mock_b=independent_b,
            generation_authorization=generation_authorization,
            ledger=self._ledger,
        )
        out = {
            "h5_edit": True,
            "decision": decision.code.value,
            "transaction": tx["transaction"],
            "child_identity": tx["child_identity"],
            "authorizes_training": False,
            "authorizes_release": False,
        }
        self._trace("h5_child", review_boundary_id=review_boundary_id, slot=candidate_slot)
        return out

    def engineering_h5_fixture_child(
        self,
        *,
        parent_spec: ModularRewardSpec,
        independent_a: ModularRewardSpec,
        independent_b: ModularRewardSpec,
        candidate_slot: str,
    ) -> dict[str, Any]:
        """Explicit engineering-only H5 child — never operational refinement or release."""
        from cardx.h5.patch import apply_typed_patch, make_selective_goal_add_patch
        from cardx.h5.generation_adapter import admit_with_optional_h5_child, build_next_generation_envelope

        patch = apply_typed_patch(parent_spec, make_selective_goal_add_patch(), allow_selective_only=True)
        env = build_next_generation_envelope(
            independent_mock_a=independent_a,
            independent_mock_b=independent_b,
            refined_child=patch.child_spec,
            child_slot=candidate_slot,
        )
        admission = admit_with_optional_h5_child(env)
        out = {
            "h5_edit": True,
            "evidence_class": "engineering_forced_fixture",
            "operational_authorized": False,
            "creates_scientific_evidence": False,
            "authorizes_policy_release": False,
            "authorizes_training": False,
            "child_identity": dict(patch.child_identity),
            "parent_unchanged_digest": parent_spec.content_digest(),
            "generation_admission": admission,
            "note": "engineering fixture isolated from operational decision path",
        }
        self._trace("engineering_h5_fixture", slot=candidate_slot)
        return out

    def charge_attempt(self, attempt_id: str, *, train: int, development: int = 0) -> None:
        assert self._journal is not None
        verify_authorization_digest(self._authorization)
        maxima = {
            "train_probe": int(train),
            "development": int(development),
            "reconstruction": 0,
        }
        with self._journal.reserve(
            attempt_id,
            maxima=maxima,
            metadata={"purpose": "integrated_offline_charge", "attempt_id": attempt_id},
        ) as attempt:
            attempt.used["train_probe"] = int(train)
            attempt.used["development"] = int(development)
            if train > 0:
                attempt.begin_updates(max(1, int(train)))
                attempt.update_iterations_completed = max(0, int(train) - 100)
            attempt.mark_committed(train_probe=int(train), development=int(development))


def thin3_arms(ids: Sequence[str] = ("r0", "r1", "r2")) -> list[ArmSpec]:
    if len(ids) != 3:
        raise ValueError("exactly 3 ids")
    return [
        ArmSpec(
            candidate_id=cid,
            reward_id=f"reward_{cid}",
            reward_sha256=sha256(cid.encode()).hexdigest(),
            lineage=f"lineage_{cid}",
            ordinal=i,
            network_seed=10 + i,
            learner_seed=20 + i,
            train_env_seed=30 + i,
            regime=ReplayRegime.ISOLATED_REPLAY,
            shared_ratio=0.0,
        )
        for i, cid in enumerate(ids)
    ]


def smoke_receipts_for_ranking(
    *,
    ranking: Sequence[str],
    screen: int = 500,
    promote: int = 1000,
    full: int = 2000,
    eligible_finalist: bool = True,
) -> list[WorkerReceipt]:
    """Deterministic injectable receipts. Ranking[0] is best at each gate."""
    assert len(ranking) == 3
    out: list[WorkerReceipt] = []
    # At screen: distinct clean counts so ranking is stable
    for i, cid in enumerate(ranking):
        out.append(WorkerReceipt(cid, screen, clean=15 - i, unsafe=0 if i < 2 else 1))
    # At promote for top2
    for i, cid in enumerate(ranking[:2]):
        clean = 12 - i if eligible_finalist or i > 0 else 3  # make first ineligible if requested
        unsafe = 0 if clean >= 9 else 5
        if not eligible_finalist:
            clean, unsafe = 3, 5
        out.append(WorkerReceipt(cid, promote, clean=clean, unsafe=unsafe))
    # Full horizon for potential finalist
    finalist = ranking[0]
    out.append(WorkerReceipt(finalist, full, clean=14 if eligible_finalist else 3, unsafe=0 if eligible_finalist else 5))
    # Intermediate ages for scientific thin (if used)
    for t in (50_000, 100_000, 150_000, 200_000, 250_000, 300_000):
        for i, cid in enumerate(ranking):
            if t == 50_000:
                out.append(WorkerReceipt(cid, t, clean=15 - i, unsafe=0))
            elif t == 100_000 and i < 2:
                c = 12 - i if eligible_finalist or i > 0 else 3
                u = 0 if c >= 9 else 5
                if not eligible_finalist:
                    c, u = 3, 5
                out.append(WorkerReceipt(cid, t, clean=c, unsafe=u))
            elif t >= 150_000 and i == 0:
                out.append(
                    WorkerReceipt(
                        cid,
                        t,
                        clean=14 if eligible_finalist else 3,
                        unsafe=0 if eligible_finalist else 5,
                    )
                )
    return out
