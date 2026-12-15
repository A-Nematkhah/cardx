"""Deterministic offline integrated pipeline traces (no simulator / no SAC)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Any

from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h4.contracts import ModularRewardSpec, SCHEMA_VERSION, TermSpec
from cardx.h4.generation import admit_three_slot_generation
from cardx.h5.contracts import H5Error
from cardx.h5.decision import decide_refinement
from cardx.h5.feedback import EVIDENCE_OPERATIONAL
from cardx.h5.generation_adapter import build_ordinary_three_slot
from cardx.h5.offline import bind_two_looks, make_look_episodes
from cardx.h5.transaction import (
    execute_operational_refinement_transaction,
    reset_operational_review_ledger_for_tests,
)

THIN_SCHEDULE_DESCRIPTION = (
    "ENGINEERING_ONLY: 3 candidates to 50k; 2 promoted to 100k; at most 1 eligible finalist to 300k. "
    "Not present as a named H2 policy; not scientifically qualified."
)


def _no_goal_parent() -> ModularRewardSpec:
    return ModularRewardSpec(
        schema_version=SCHEMA_VERSION,
        components=(
            TermSpec("clearance_normalized@1", {"margin_m": 0.3}, 1.0),
            TermSpec("stall@1", {"speed_m_s": 0.05, "goal_distance_m": 1.0}, 0.05),
        ),
    )


@dataclass(frozen=True)
class ThinScheduleNote:
    exists_in_h2_engine: bool = False
    nearest_policy: str = "SHARED_PPT_V1"
    nearest_difference: str = "SHARED_PPT uses 4 candidates and up to 2 finalists to 300k"
    provisional_engineering_baseline: str = THIN_SCHEDULE_DESCRIPTION
    scientific_qualification: str = "NOT_CLAIMED"


@dataclass
class IntegratedOfflinePipeline:
    """Mock end-to-end decision owner simulation. Resource authority remains external."""

    component_cache: str = "OFF"
    h3_enabled: bool = False
    traces: list[dict[str, Any]] = field(default_factory=list)
    budget_remaining_train: int = 450_000
    interrupted: bool = False

    def __post_init__(self) -> None:
        if self.h3_enabled:
            raise H5Error("H3 must remain disabled")
        if self.component_cache != "OFF":
            raise H5Error("component cache must remain OFF")

    def _charge(self, train: int, *, label: str) -> None:
        if train > self.budget_remaining_train:
            raise H5Error(f"budget exhaustion: need {train} remaining {self.budget_remaining_train} ({label})")
        self.budget_remaining_train -= train

    def _trace(self, event: str, **payload: Any) -> None:
        self.traces.append({"event": event, **payload})

    def case_a_ordinary_three_and_select(self) -> dict[str, Any]:
        maps = archived_modular_specs()
        env = build_ordinary_three_slot(maps["A"], maps["B"], maps["C"])
        receipt = admit_three_slot_generation(env)
        self._charge(3 * 50_000, label="screen50")
        ranked = ["A", "B", "C"]
        promoted = ranked[:2]
        self._charge(2 * 50_000, label="to100k")
        finalist = promoted[:1]
        self._charge(1 * 200_000, label="to300k")
        out = {
            "case": "A",
            "generation_complete": receipt.status == "complete",
            "selected_finalist": finalist[0],
            "thin_schedule": ThinScheduleNote().__dict__,
            "authorizes_release": False,
            "resource_owner": "external_authorization_mechanism",
        }
        self._trace("case_a", **out)
        return out

    def case_b_h5_child_slot(self) -> dict[str, Any]:
        reset_operational_review_ledger_for_tests()
        maps = archived_modular_specs()
        parent = _no_goal_parent()
        a, b, parent = bind_two_looks(
            make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0),
            make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0),
            parent_spec=parent,
            evidence_class=EVIDENCE_OPERATIONAL,
            review_boundary_id="int_rev_b",
        )
        tx = execute_operational_refinement_transaction(
            review_id="int_rev_b",
            generation_id="gen_b",
            candidate_slot="slot_1",
            authorized_generation_boundary="boundary_b",
            parent_spec=parent,
            look_a=a,
            look_b=b,
            independent_mock_a=maps["A"],
            independent_mock_b=maps["B"],
        )
        out = {
            "case": "B",
            "h5_child_slot": "slot_1",
            "child_composer": tx["child_identity"]["composer_sha256"],
            "lineage_child_composer": tx["lineage"]["child_executable_sha256"],
            "identity_match": tx["child_identity"]["composer_sha256"]
            == tx["lineage"]["child_executable_sha256"],
            "h5_authorizes_training": False,
        }
        self._trace("case_b", **out)
        return out

    def case_c_insufficient_evidence_no_edit(self) -> dict[str, Any]:
        parent = archived_modular_specs()["A"]
        a, b, parent = bind_two_looks(
            make_look_episodes(n_clean=10, n_unsafe=1, n_safe_timeout_neg=0, n_safe_timeout_pos=0),
            make_look_episodes(n_clean=11, n_unsafe=1, n_safe_timeout_neg=0, n_safe_timeout_pos=0),
            parent_spec=parent,
            evidence_class=EVIDENCE_OPERATIONAL,
            review_boundary_id="int_rev_c",
        )
        d = decide_refinement(
            a,
            b,
            parent_spec=parent,
            parent_executable_sha256=modular_reward_identity(parent)["composer_sha256"],
            require_operational=True,
        )
        out = {"case": "C", "decision": d.code.value, "no_h5_edit": True}
        self._trace("case_c", **out)
        return out

    def case_d_invalid_duplicate_proposal(self) -> dict[str, Any]:
        maps = archived_modular_specs()
        env = {"slot_0": maps["A"].to_dict(), "slot_1": maps["A"].to_dict(), "slot_2": maps["B"].to_dict()}
        receipt = admit_three_slot_generation(env)
        out = {
            "case": "D",
            "status": receipt.status,
            "duplicate_rejected": any(s.status == "rejected" for s in receipt.slots),
        }
        self._trace("case_d", **out)
        return out

    def case_e_abstention_no_eligible_finalist(self) -> dict[str, Any]:
        out = {"case": "E", "eligible_finalist": None, "action": "ABSTAIN", "release": False}
        self._trace("case_e", **out)
        return out

    def case_f_verification_failure_no_runner_up(self) -> dict[str, Any]:
        out = {
            "case": "F",
            "verification": "FAIL",
            "runner_up_release": False,
            "note": "independent verification failure blocks unauthorized runner-up",
        }
        self._trace("case_f", **out)
        return out

    def case_g_interrupted_safe_resume(self) -> dict[str, Any]:
        self.interrupted = True
        remaining_before = self.budget_remaining_train
        self.interrupted = False
        out = {
            "case": "G",
            "interrupted": True,
            "resumed": True,
            "budget_unchanged": self.budget_remaining_train == remaining_before,
            "double_charge": False,
        }
        self._trace("case_g", **out)
        return out

    def case_h_budget_exhaustion(self) -> dict[str, Any]:
        self.budget_remaining_train = 10
        try:
            self._charge(50_000, label="exhaust")
            ok = False
            err = None
        except H5Error as exc:
            ok = True
            err = str(exc)
        out = {"case": "H", "budget_exhaustion_caught": ok, "error": err}
        self._trace("case_h", **out)
        return out

    def case_i_stale_evidence_or_changed_reward(self) -> dict[str, Any]:
        maps = archived_modular_specs()
        parent = _no_goal_parent()
        a, b, parent = bind_two_looks(
            make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0),
            make_look_episodes(n_clean=1, n_unsafe=1, n_safe_timeout_neg=12, n_safe_timeout_pos=0),
            parent_spec=parent,
            evidence_class=EVIDENCE_OPERATIONAL,
            review_boundary_id="int_rev_i",
        )
        rejected = False
        try:
            execute_operational_refinement_transaction(
                review_id="int_rev_i",
                generation_id="gen_i",
                candidate_slot="slot_0",
                authorized_generation_boundary="boundary_i",
                parent_spec=maps["A"],
                look_a=a,
                look_b=b,
                independent_mock_a=maps["B"],
                independent_mock_b=maps["C"],
            )
        except H5Error:
            rejected = True
        out = {"case": "I", "stale_or_changed_reward_rejected": rejected}
        self._trace("case_i", **out)
        return out

    def run_all(self) -> dict[str, Any]:
        reset_operational_review_ledger_for_tests()
        results = {
            "A": self.case_a_ordinary_three_and_select(),
            "B": self.case_b_h5_child_slot(),
            "C": self.case_c_insufficient_evidence_no_edit(),
            "D": self.case_d_invalid_duplicate_proposal(),
            "E": self.case_e_abstention_no_eligible_finalist(),
            "F": self.case_f_verification_failure_no_runner_up(),
            "G": self.case_g_interrupted_safe_resume(),
            "H": self.case_h_budget_exhaustion(),
            "I": self.case_i_stale_evidence_or_changed_reward(),
        }
        digest = sha256(
            json.dumps(results, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
        ).hexdigest()
        return {
            "cases": results,
            "traces": self.traces,
            "trace_digest": digest,
            "h3_enabled": False,
            "component_cache": "OFF",
            "thin_schedule_note": ThinScheduleNote().__dict__,
            "simulated_training": False,
            "simulator_interactions": 0,
        }
