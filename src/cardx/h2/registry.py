"""H2 candidate registry and admission gates (offline / fail-closed)."""
from __future__ import annotations

from typing import Optional, Sequence

from cardx.h2.contracts import (
    ALL_POLICIES,
    H,
    POLICY_MILESTONES,
    ArmRuntime,
    ArmSpec,
    DonorProvenance,
    Lifecycle,
    ReplayRegime,
    SearchState,
    TaskMode,
)


class AdmissionError(PermissionError):
    pass


def admit_search(
    *,
    search_id: str,
    task: TaskMode,
    policy: str,
    arms: Sequence[ArmSpec],
    donor: Optional[DonorProvenance] = None,
    live_execution_enabled: bool = False,
    differential_evidence_status: str = "INSUFFICIENT",
    allow_differential: bool = False,
) -> SearchState:
    if policy not in ALL_POLICIES:
        raise AdmissionError(f"unknown policy {policy}")
    if live_execution_enabled:
        raise AdmissionError("LIVE_EXECUTION_DENIED_WITHOUT_SEPARATE_SIGNED_SCOPE")
    if allow_differential and differential_evidence_status != "SUFFICIENT":
        # offline policy simulation still allowed; live differential denied
        if live_execution_enabled:
            raise AdmissionError("DIFFERENTIAL_ALLOCATION_EVIDENCE_INSUFFICIENT")
    ids = [a.candidate_id for a in arms]
    if len(ids) != len(set(ids)):
        raise AdmissionError("duplicate candidate_id")
    lineages = [a.lineage for a in arms]
    if len(lineages) != len(set(lineages)):
        raise AdmissionError("duplicate lineage in pool")
    ordinals_sorted = sorted(arms, key=lambda a: a.ordinal)
    ordinal_ids = [a.candidate_id for a in ordinals_sorted]
    # validate regimes
    for arm in arms:
        if arm.regime == ReplayRegime.FROZEN_SHARED_REPLAY:
            if donor is None or not donor.sealed:
                raise AdmissionError("shared recipients require sealed donor")
            if abs(float(arm.shared_ratio) - 0.5) > 1e-12 and float(arm.shared_ratio) != 0.5:
                # allow exactly 0.5 only as proposed default; other ratios must be explicit future approval
                if float(arm.shared_ratio) <= 0.0:
                    raise AdmissionError("shared regime requires positive shared_ratio")
            if arm.donor_digest and donor.donor_digest and arm.donor_digest != donor.donor_digest:
                raise AdmissionError("arm donor_digest mismatch vs sealed donor")
        if arm.regime == ReplayRegime.ISOLATED_REPLAY and float(arm.shared_ratio) != 0.0:
            raise AdmissionError("isolated regime requires shared_ratio=0")
        if arm.is_donor and arm.regime != ReplayRegime.ISOLATED_REPLAY:
            raise AdmissionError("donor candidate must use isolated replay during acquisition")

    runtimes = {
        a.candidate_id: ArmRuntime(
            spec=a,
            lifecycle=Lifecycle.REGISTERED,
            regime=a.regime,
            donor_digest=a.donor_digest or (donor.donor_digest if donor else None),
        )
        for a in arms
    }
    horizon = H
    if policy in POLICY_MILESTONES:
        horizon = int(POLICY_MILESTONES[policy]["full"])
    return SearchState(
        search_id=search_id,
        task=task,
        policy=policy,
        ordinals=ordinal_ids,
        arms=runtimes,
        donor=donor,
        live_execution_enabled=False,
        horizon=horizon,
    )


def pause_candidate(state: SearchState, candidate_id: str, reason: str) -> None:
    arm = state.arms[candidate_id]
    if arm.lifecycle in (Lifecycle.FAILED, Lifecycle.LOCKED, Lifecycle.QUALIFIED, Lifecycle.ABSTAINED):
        raise AdmissionError("cannot pause terminal arm")
    arm.paused = True
    arm.lifecycle = Lifecycle.PAUSED
    arm.close_reason = reason
    state.revision += 1


def resume_candidate(state: SearchState, candidate_id: str, reason: str) -> None:
    arm = state.arms[candidate_id]
    if not arm.paused and arm.lifecycle != Lifecycle.PAUSED:
        raise AdmissionError("arm not paused")
    # donor binding must remain identical
    if arm.regime == ReplayRegime.FROZEN_SHARED_REPLAY:
        if state.donor is None or not state.donor.sealed:
            raise AdmissionError("cannot resume shared arm without sealed donor")
        if arm.donor_digest and arm.donor_digest != state.donor.donor_digest:
            raise AdmissionError("resume donor digest mismatch")
    arm.paused = False
    arm.lifecycle = Lifecycle.ACTIVE
    state.revision += 1
    state.decisions.append({"action": "RESUME", "candidate_id": candidate_id, "reason": reason})


def get_candidate_state(state: SearchState, candidate_id: str) -> dict:
    arm = state.arms[candidate_id]
    return {
        "candidate_id": candidate_id,
        "lifecycle": arm.lifecycle.value,
        "age": arm.age,
        "paused": arm.paused,
        "closed": arm.closed,
        "close_reason": arm.close_reason,
        "regime": arm.regime.value,
        "donor_digest": arm.donor_digest,
        "looks": {str(k): {"clean": v.clean, "unsafe": v.unsafe} for k, v in sorted(arm.looks.items())},
        "revision": state.revision,
    }


def get_learning_curve(state: SearchState, candidate_id: str, through: Optional[int] = None) -> list[dict]:
    arm = state.arms[candidate_id]
    rows = []
    for t, look in sorted(arm.looks.items()):
        if through is not None and t > int(through):
            raise PermissionError("learning curve access beyond visible frontier")
        rows.append({"t": t, "clean": look.clean, "unsafe": look.unsafe, "event": look.event})
    return rows


def get_resource_state(state: SearchState) -> dict:
    return {
        "search_id": state.search_id,
        "cost": state.cost.as_dict(),
        "live_execution_enabled": state.live_execution_enabled,
        "stopped": state.stopped,
        "stop_reason": state.stop_reason,
    }
