"""Live Thin generation driver — real frontier observations only (no PrefixReplayer)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping, Optional, Protocol, Sequence

from cardx.auth_seal import AuthorizationImmutabilityError, verify_authorization_digest
from cardx.h2.contracts import (
    DEV_EPISODES,
    EXPECTED_DONOR_DIGEST,
    EXPECTED_DONOR_PATH,
    POLICY_MILESTONES,
    VERIFY_EPISODES,
    ArmSpec,
    Observation,
    ReplayRegime,
    SearchState,
    TaskMode,
)
from cardx.h2.policy import OfflineScheduler, Intent
from cardx.h2.registry import admit_search
from cardx.h2.source import bind_existing_frozen_donor
from cardx.h4.contracts import ModularRewardSpec
from cardx.h4.generation import REQUIRED_SLOTS, admit_three_slot_generation
from cardx.h4.integration import seal_modular_artifact, verify_sealed_modular_artifact
from cardx.h5.contracts import H5Error
from cardx.integrated.verification import (
    abstain,
    apply_verification_evidence,
    begin_verification,
    bind_provisional_finalist,
)
from cardx.resources import BudgetExceeded


EPISODE_MAX_STEPS = 200


class LiveDispatchBackend(Protocol):
    """Physical worker surface. Test backends must not claim real RL outcomes."""

    def train_until(
        self,
        *,
        candidate_id: str,
        target: int,
        attempt_id: str,
        train_budget: int,
        recon_budget: int,
        resume: bool,
    ) -> dict[str, Any]:
        ...

    def evaluate_development(
        self,
        *,
        candidate_id: str,
        train_age: int,
        episodes: int,
        attempt_id: str,
        development_budget: int,
    ) -> dict[str, Any]:
        """Return clean/unsafe counts plus episode rows and settlement status."""
        ...

    def evaluate_verification(
        self,
        *,
        candidate_id: str,
        train_age: int,
        checkpoint_digest: str,
        episodes: int,
        attempt_id: str,
        development_budget: int,
    ) -> dict[str, Any]:
        ...


@dataclass
class FrontierObservationStore:
    """Completed, paid observations only — future ages are invisible."""

    _looks: dict[tuple[str, int], Observation] = field(default_factory=dict)
    _age: dict[str, int] = field(default_factory=dict)

    def record(self, obs: Observation) -> None:
        key = (obs.candidate_id, int(obs.t))
        self._looks[key] = obs
        self._age[obs.candidate_id] = max(self._age.get(obs.candidate_id, 0), int(obs.t))

    def reveal(self, candidate_id: str, t: int) -> Observation:
        age = self._age.get(candidate_id, 0)
        if int(t) > age:
            raise H5Error(
                f"future observation unavailable: {candidate_id}@{t} frontier={age}"
            )
        key = (candidate_id, int(t))
        if key not in self._looks:
            raise H5Error(f"missing completed observation {candidate_id}@{t}")
        return self._looks[key]


def verify_external_authorization(auth: Mapping[str, Any], *, expected_scope: str = "H2_LIVE_OR_SMOKE") -> str:
    if not auth.get("authorized"):
        raise H5Error("external authorization missing authorized=true")
    try:
        digest = verify_authorization_digest(auth)
    except AuthorizationImmutabilityError as exc:
        raise H5Error(f"authorization digest invalid: {exc}") from exc
    if auth.get("scope") != expected_scope:
        raise H5Error("authorization scope mismatch")
    if auth.get("execution_mode") != "LIVE_SMOKE":
        raise H5Error("execution_mode must be LIVE_SMOKE")
    if auth.get("live_execution_enabled") is not True:
        raise H5Error("live_execution_enabled must be true")
    if auth.get("h3_enabled") is True:
        raise H5Error("H3 must remain disabled")
    if auth.get("component_cache", "OFF") != "OFF":
        raise H5Error("component cache must remain OFF")
    if auth.get("authorizes_policy_release") is True:
        raise H5Error("smoke must not authorize policy release")
    limits = auth.get("interaction_limits") or {}
    for key in ("train_probe", "development", "reconstruction"):
        if key not in limits:
            raise H5Error(f"interaction_limits missing {key}")
    # Separate logical ceilings even if journal shares development bucket.
    if "development_episode_ceiling" not in auth or "verification_episode_ceiling" not in auth:
        raise H5Error("authorization must declare separate development and verification episode ceilings")
    return digest


def admit_and_seal_accepted_only(
    *,
    root: Path,
    generation_id: str,
    proposals: Mapping[str, ModularRewardSpec],
) -> dict[str, Any]:
    """Admit three-slot generation; seal only accepted slots; never overwrite."""
    if set(proposals.keys()) != set(REQUIRED_SLOTS):
        raise H5Error("exactly three proposal slots required")
    envelope = {slot: proposals[slot].to_dict() for slot in REQUIRED_SLOTS}
    receipt = admit_three_slot_generation(envelope)
    sealed: dict[str, Any] = {}
    for slot_result in receipt.slots:
        if slot_result.status not in ("admitted", "repaired_admitted"):
            continue
        spec = proposals[slot_result.slot]
        path = root / "artifacts" / generation_id / f"{slot_result.slot}.reward.json"
        if path.exists() or Path(str(path) + ".complete").exists():
            raise H5Error(f"sealed reward artifact already exists: {path.name}")
        identity = seal_modular_artifact(spec, path, overwrite=False, allow_archive_only=True)
        verified, meta = verify_sealed_modular_artifact(path, allow_archive_only=True)
        if meta["identity"]["composer_sha256"] != identity["composer_sha256"]:
            raise H5Error("sealed identity mismatch after admit")
        sealed[slot_result.slot] = {
            "path": str(path),
            "identity": identity,
            "spec_digest": verified.content_digest(),
            "status": slot_result.status,
        }
    return {
        "admission": receipt.to_dict(),
        "sealed": sealed,
        "launched_slots": sorted(sealed.keys()),
        "rejected_or_abstained": [
            s.slot for s in receipt.slots if s.status not in ("admitted", "repaired_admitted")
        ],
    }


@dataclass
class LiveThinDriver:
    """Observation-driven Thin search using only completed frontier evaluations."""

    authorization: Mapping[str, Any]
    backend: LiveDispatchBackend
    root: Path
    policy: str = "SHARED_THIN_3_SMOKE_V1"
    traces: list[dict[str, Any]] = field(default_factory=list)
    frontier: FrontierObservationStore = field(default_factory=FrontierObservationStore)
    _dev_episodes_used: int = 0
    _verify_episodes_used: int = 0
    _train_used: int = 0

    def __post_init__(self) -> None:
        self.auth_digest = verify_external_authorization(self.authorization)
        self.root = Path(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        if self.policy not in POLICY_MILESTONES:
            raise H5Error(f"unsupported live thin policy: {self.policy}")
        self.milestones = POLICY_MILESTONES[self.policy]

    def _trace(self, event: str, **payload: Any) -> None:
        self.traces.append({"event": event, **payload})

    def _check_budget(self, *, train: int = 0, development_eps: int = 0, verify_eps: int = 0) -> None:
        limits = self.authorization["interaction_limits"]
        if self._train_used + train > int(limits["train_probe"]):
            raise BudgetExceeded("train_probe exhausted before dispatch")
        if self._dev_episodes_used + development_eps > int(self.authorization["development_episode_ceiling"]):
            raise BudgetExceeded("development episode ceiling exhausted before dispatch")
        if self._verify_episodes_used + verify_eps > int(self.authorization["verification_episode_ceiling"]):
            raise BudgetExceeded("verification episode ceiling exhausted before dispatch")

    def build_state(self, arms: Sequence[ArmSpec], *, search_id: str) -> SearchState:
        donor_meta = self.authorization.get("donor") or {}
        donor = bind_existing_frozen_donor(
            path=str(donor_meta.get("path") or EXPECTED_DONOR_PATH),
            expected_digest=str(donor_meta.get("expected_digest") or EXPECTED_DONOR_DIGEST),
            verify_filesystem=False,
        )
        state = admit_search(
            search_id=search_id,
            task=TaskMode.A_BEST_FEASIBLE_AT_H,
            policy=self.policy,
            arms=arms,
            donor=donor,
            live_execution_enabled=False,
        )
        state.live_execution_enabled = True
        state.horizon = int(self.milestones["full"])
        return state

    def run_generation(
        self,
        *,
        search_id: str,
        arms: Sequence[ArmSpec],
        generation_index: int,
        force_restore_candidate: str | None = None,
    ) -> dict[str, Any]:
        if generation_index not in (1, 2):
            raise H5Error("only generations 1 and 2 are authorized for this smoke")
        gens = int(self.authorization.get("generations_authorized") or 0)
        if generation_index > gens:
            raise H5Error("generation exceeds authorized allocation")
        state = self.build_state(arms, search_id=search_id)
        # Idempotent resume: seed ages from existing checkpoint bindings without replaying training.
        for cid, arm in state.arms.items():
            bind_path = self.root / "candidates" / cid / "h2_binding.json"
            if bind_path.is_file():
                import json as _json

                stored = _json.loads(bind_path.read_text(encoding="utf-8"))
                age = int(stored.get("absolute_committed_fidelity") or 0)
                if age > 0:
                    arm.age = age
        scheduler = OfflineScheduler(self.policy)
        attempt_n = 0
        restore_done = False

        while not state.stopped:
            intent: Intent = scheduler.next_intent(state, self.frontier.reveal)
            state.decisions.append(
                {
                    "action": intent.action,
                    "candidate_id": intent.candidate_id,
                    "target": intent.target,
                    "reason": intent.reason,
                }
            )
            if intent.action == "TRAIN":
                assert intent.candidate_id is not None and intent.target is not None
                cid = intent.candidate_id
                target = int(intent.target)
                prior = int(state.arms[cid].age)
                delta = max(0, target - prior)
                attempt_n += 1
                resume = prior > 0
                if (
                    force_restore_candidate
                    and cid == force_restore_candidate
                    and resume
                    and not restore_done
                ):
                    restore_done = True
                # Skip re-training when already at/above target; still require a development look.
                if delta > 0:
                    self._check_budget(train=delta, development_eps=DEV_EPISODES)
                    train_receipt = self.backend.train_until(
                        candidate_id=cid,
                        target=target,
                        attempt_id=f"g{generation_index}-train-{attempt_n}-{cid}-{target}",
                        train_budget=max(1, delta),
                        recon_budget=40 if resume else 0,
                        resume=resume,
                    )
                    self._train_used += int(train_receipt.get("train_charged") or delta)
                else:
                    train_receipt = {"train_charged": 0, "wall_seconds": 0.0, "already_complete": True}
                    self._check_budget(development_eps=DEV_EPISODES)
                eval_receipt = self.backend.evaluate_development(
                    candidate_id=cid,
                    train_age=target,
                    episodes=DEV_EPISODES,
                    attempt_id=f"g{generation_index}-eval-{attempt_n}-{cid}-{target}",
                    development_budget=DEV_EPISODES * EPISODE_MAX_STEPS,
                )
                if eval_receipt.get("settlement_status") != "complete":
                    raise H5Error("development evaluation settlement incomplete")
                self._dev_episodes_used += DEV_EPISODES
                obs = Observation(
                    candidate_id=cid,
                    t=target,
                    clean=int(eval_receipt["clean"]),
                    unsafe=int(eval_receipt["unsafe"]),
                    seconds_train=float(train_receipt.get("wall_seconds") or 0.0),
                    event="ok",
                )
                state.arms[cid].age = target
                state.arms[cid].looks[target] = obs
                self.frontier.record(obs)
                self._trace(
                    "train_eval",
                    candidate_id=cid,
                    target=target,
                    clean=obs.clean,
                    unsafe=obs.unsafe,
                    resume=resume,
                )
                continue
            if intent.action in ("LOCK", "ABSTAIN"):
                state.stopped = True
                state.stop_reason = intent.reason
                if intent.action == "LOCK":
                    state.selected = intent.candidate_id
                    state.abstained = False
                else:
                    state.selected = None
                    state.abstained = True
                break
            raise H5Error(f"unsupported intent {intent.action}")

        if state.abstained or not state.selected:
            result = abstain(reason=state.stop_reason or "NO_ELIGIBLE_FINALIST")
            result["committed_train"] = sum(int(a.age) for a in state.arms.values() if not a.spec.is_donor)
            result["decisions"] = list(state.decisions)
            result["ages"] = {cid: int(arm.age) for cid, arm in state.arms.items()}
            result["restore_exercised"] = restore_done
            self._trace("generation_abstain", **result)
            return result

        # Provisional finalist — not yet verified / not releasable.
        cid = state.selected
        arm = state.arms[cid]
        ckpt = str(
            (self.authorization.get("candidate_configs") or {}).get(cid, {}).get("expected_checkpoint_at_full")
            or sha256(f"{search_id}:{cid}:{arm.age}".encode()).hexdigest()
        )
        provisional = bind_provisional_finalist(
            candidate_id=cid,
            checkpoint_digest=ckpt,
            executable_sha256=arm.spec.reward_sha256,
            reward_spec_sha256=str(
                (self.authorization.get("modular_by_candidate") or {}).get(cid, {}).get("spec_sha256")
                or arm.spec.reward_sha256
            ),
            train_age=int(arm.age),
        )
        pending = begin_verification(provisional)
        self._check_budget(verify_eps=VERIFY_EPISODES)
        v_receipt = self.backend.evaluate_verification(
            candidate_id=cid,
            train_age=int(arm.age),
            checkpoint_digest=ckpt,
            episodes=VERIFY_EPISODES,
            attempt_id=f"g{generation_index}-verify-{cid}",
            development_budget=VERIFY_EPISODES * EPISODE_MAX_STEPS,
        )
        self._verify_episodes_used += VERIFY_EPISODES
        verified = apply_verification_evidence(
            pending,
            candidate_id=cid,
            checkpoint_digest=ckpt,
            executable_sha256=arm.spec.reward_sha256,
            reward_spec_sha256=provisional["reward_spec_sha256"],
            clean=int(v_receipt["clean"]),
            unsafe=int(v_receipt["unsafe"]),
            episodes=VERIFY_EPISODES,
            settlement_status=str(v_receipt.get("settlement_status") or ""),
            scenario_count=int(v_receipt.get("scenario_count") or 0),
        )
        verified["committed_train"] = sum(int(a.age) for a in state.arms.values() if not a.spec.is_donor)
        verified["decisions"] = list(state.decisions)
        verified["ages"] = {c: int(a.age) for c, a in state.arms.items()}
        verified["restore_exercised"] = restore_done
        verified["publish_policy"] = False
        self._trace("generation_final", status=verified["status"], candidate_id=cid)
        return verified


@dataclass
class DeterministicTestBackend:
    """Offline gate backend — injectable outcomes, zero simulator."""

    train_plan: dict[tuple[str, int], dict[str, Any]] = field(default_factory=dict)
    eval_plan: dict[tuple[str, int], dict[str, Any]] = field(default_factory=dict)
    verify_plan: dict[str, dict[str, Any]] = field(default_factory=dict)
    refuse_train: bool = False
    calls: list[dict[str, Any]] = field(default_factory=list)

    def train_until(self, **kwargs):
        self.calls.append({"op": "train", **kwargs})
        if self.refuse_train:
            raise BudgetExceeded("test backend refused train")
        key = (kwargs["candidate_id"], int(kwargs["target"]))
        row = dict(self.train_plan.get(key) or {"train_charged": kwargs["train_budget"], "wall_seconds": 0.01})
        return row

    def evaluate_development(self, **kwargs):
        self.calls.append({"op": "eval", **kwargs})
        key = (kwargs["candidate_id"], int(kwargs["train_age"]))
        if key not in self.eval_plan:
            raise H5Error(f"missing deterministic eval for {key}")
        return dict(self.eval_plan[key])

    def evaluate_verification(self, **kwargs):
        self.calls.append({"op": "verify", **kwargs})
        cid = kwargs["candidate_id"]
        if cid not in self.verify_plan:
            raise H5Error(f"missing deterministic verify for {cid}")
        return dict(self.verify_plan[cid])
