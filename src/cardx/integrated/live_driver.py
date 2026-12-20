"""Live Thin generation driver â€” real frontier observations only (no PrefixReplayer)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Optional, Protocol, Sequence

from cardx.auth_seal import AuthorizationImmutabilityError, verify_authorization_digest
from cardx.files import file_sha256
from cardx.h2.contracts import (
    DEV_EPISODES,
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
from cardx.h2.source import bind_campaign_donor
from cardx.integrated.h15_qualification_contract import development_episodes_for_child
from cardx.h4.contracts import ModularRewardSpec
from cardx.h4.generation import REQUIRED_SLOTS, admit_three_slot_generation
from cardx.h4.integration import seal_modular_artifact, verify_sealed_modular_artifact
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_ledger import (
    check_campaign_headroom,
    conservative_reconstruction_budget,
    ceilings_from_authorization,
    load_campaign_ledger,
    record_campaign_event,
)
from cardx.integrated.verification import (
    abstain,
    apply_verification_evidence,
    begin_verification,
    bind_provisional_finalist,
)
from cardx.resources import AuthorizationLedger, BudgetExceeded


EPISODE_MAX_STEPS = 200


def resolve_genuine_checkpoint_digest(*, run_root: Path, candidate_id: str, train_age: int) -> dict[str, str]:
    """Resolve the on-disk checkpoint link identity. No synthetic digests."""
    cand_root = Path(run_root) / "candidates" / candidate_id
    link_path = cand_root / "checkpoint_link.json"
    if not link_path.is_file():
        raise H5Error(f"missing genuine checkpoint link for {candidate_id}")
    link = json.loads(link_path.read_text(encoding="utf-8"))
    cursor = link.get("cursor") or {}
    if int(cursor.get("step") or -1) != int(train_age):
        raise H5Error(
            f"checkpoint age mismatch for {candidate_id}: link={cursor.get('step')} expected={train_age}"
        )
    digest = link.get("checkpoint_sha256")
    if not isinstance(digest, str) or len(digest) != 64:
        raise H5Error(f"missing verified checkpoint_sha256 for {candidate_id}")
    rel = link.get("path")
    if not isinstance(rel, str) or not rel:
        raise H5Error(f"missing checkpoint path for {candidate_id}")
    directory = (cand_root / rel).resolve()
    if not directory.is_relative_to((cand_root / "checkpoints").resolve()) or not directory.is_dir():
        raise H5Error(f"checkpoint directory missing for {candidate_id}")
    ckpt_json = directory / "checkpoint.json"
    if not ckpt_json.is_file():
        raise H5Error(f"checkpoint.json missing for {candidate_id}")
    if file_sha256(ckpt_json) != digest:
        raise H5Error(f"checkpoint digest verification failed for {candidate_id}")
    model_zip = directory / "model.zip"
    model_sha = file_sha256(model_zip) if model_zip.is_file() else ""
    return {
        "checkpoint_digest": digest,
        "checkpoint_directory": str(directory),
        "model_sha256": model_sha,
        "train_age": str(int(train_age)),
    }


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
    """Completed, paid observations only â€” future ages are invisible."""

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


def verify_external_authorization(
    auth: Mapping[str, Any],
    *,
    expected_scope: str = "H2_LIVE_OR_SMOKE",
    allowed_execution_modes: tuple[str, ...] = ("LIVE_SMOKE", "LIVE_SCIENTIFIC_PILOT"),
) -> str:
    if auth.get("fixture_only") is True:
        raise H5Error("offline fixture cannot authorize live execution")
    if auth.get("authorized") is not True:
        raise H5Error("external authorization missing authorized=true")
    try:
        digest = verify_authorization_digest(auth)
    except AuthorizationImmutabilityError as exc:
        raise H5Error(f"authorization digest invalid: {exc}") from exc
    if auth.get("scope") != expected_scope:
        raise H5Error("authorization scope mismatch")
    mode = auth.get("execution_mode")
    if mode not in allowed_execution_modes:
        raise H5Error(f"execution_mode must be one of {allowed_execution_modes}")
    if auth.get("live_execution_enabled") is not True:
        raise H5Error("live_execution_enabled must be true")
    if auth.get("h3_enabled") is True:
        raise H5Error("H3 must remain disabled")
    if auth.get("component_cache", "OFF") != "OFF":
        raise H5Error("component cache must remain OFF")
    if auth.get("authorizes_policy_release") is True:
        raise H5Error("authorization must not enable policy release")
    if auth.get("allow_physical_operation_retries") is True:
        raise H5Error("physical operation retries are not authorized for this path")
    limits = auth.get("interaction_limits") or {}
    for key in ("train_probe", "development", "reconstruction"):
        if key not in limits:
            raise H5Error(f"interaction_limits missing {key}")
    # Separate logical ceilings even if journal shares development bucket.
    if "development_episode_ceiling" not in auth and "development_episodes" not in (auth.get("ceilings") or {}):
        raise H5Error("authorization must declare separate development episode ceiling")
    if "verification_episode_ceiling" not in auth and "independent_verification_episodes" not in (
        auth.get("ceilings") or {}
    ):
        raise H5Error("authorization must declare separate verification episode ceiling")
    # Validate mandatory campaign ceilings (incl. nested proposal form).
    ceilings_from_authorization(auth)
    if int(auth.get("provider_calls") if auth.get("provider_calls") is not None else (auth.get("ceilings") or {}).get("provider_calls", 0)) != 0:
        raise H5Error("provider_calls must be zero")
    if "xai_generation_child" in auth and (
        type(auth["xai_generation_child"]) is not int or auth["xai_generation_child"] not in (1, 2, 3)
        or auth.get("generations_authorized") != 1
        or auth.get("slots_per_generation") != 3
        or auth.get("h5_ingest_development") is not False
        or not isinstance(auth.get("parent_campaign_sha256"), str)
        or len(auth["parent_campaign_sha256"]) != 64
    ):
        raise H5Error("invalid isolated xAI learner-stage binding")
    return digest


def gen1_launch_ledger(run_root: Path) -> AuthorizationLedger:
    return AuthorizationLedger(run_root.resolve().parent / ".gen1_authorization_ledger" / "seals.jsonl")


def verify_campaign_grant(auth: Mapping[str, Any], run_root: Path) -> str:
    from math import isfinite
    from time import time

    digest = verify_external_authorization(auth)
    if auth.get("researcher_approved") is not True:
        raise H5Error("integrated worker requires researcher approval")
    if not auth.get("run_root") or Path(auth["run_root"]).resolve() != run_root.resolve():
        raise H5Error("authorization run root mismatch")
    issued, expires = auth.get("issued_epoch_seconds"), auth.get("expires_epoch_seconds")
    if not all(type(value) in (float, int) and isfinite(value) for value in (issued, expires)):
        raise H5Error("campaign grant requires a finite issuance and expiry")
    if not issued <= time() < expires:
        raise H5Error("campaign grant is outside its authorized time window")
    if expires - issued > ceilings_from_authorization(auth)["elapsed_seconds"]:
        raise H5Error("campaign grant window exceeds the elapsed ceiling")
    return digest


def campaign_runtime_binding() -> dict[str, Any]:
    import sys
    from importlib.metadata import version
    from cardx.checkpoint import resolve_identity
    from cardx.run import deterministic_cpu

    root = Path(__file__).resolve().parents[3]
    with deterministic_cpu(1):
        identity = resolve_identity("", "", "")
    return {
        key: identity[key] for key in ("runtime_source_sha256", "checkpoint_implementation_sha256",
                                      "rvo2_binary_sha256", "runtime")
    } | {
        "interpreter_sha256": file_sha256(getattr(sys, "_base_executable", sys.executable)),
        "cloudpickle_version": version("cloudpickle"),
        "workers": {
            name: file_sha256(root / "scripts" / name) for name in (
                "_integrated_live_segment_worker.py", "_integrated_live_eval_worker.py",
            )
        },
    }


def verify_campaign_runtime(auth: Mapping[str, Any]) -> None:
    if not auth.get("runtime_binding") or auth["runtime_binding"] != campaign_runtime_binding():
        raise H5Error("campaign grant does not match the current Windows runtime and worker identities")


def require_gen1_worker_launch(auth: Mapping[str, Any], run_root: Path) -> None:
    digest = verify_campaign_grant(auth, run_root)
    rows = gen1_launch_ledger(run_root).find(authorization_sha256=digest)
    if len(rows) != 1 or rows[0]["attempt_key"] != str(run_root.resolve()):
        raise H5Error("integrated worker requires the durable campaign launch seal")
    verify_campaign_runtime(auth)


def claim_worker_dispatch(run_root: Path, attempt_id: str, expected: Mapping[str, Any],
                          budgets: Mapping[str, int] | None = None) -> None:
    directory = run_root / ".dispatch"
    rows = AuthorizationLedger(directory / "claims.jsonl").find(attempt_key=attempt_id)
    if len(rows) != 1 or rows[0]["metadata"] != dict(expected) or (
        budgets is not None and rows[0]["interactions"] != dict(budgets)
    ):
        raise H5Error(f"worker requires a matching dispatcher claim: {attempt_id}")
    AuthorizationLedger(directory / "started.jsonl").seal_open(
        authorization_sha256=attempt_id, attempt_key=attempt_id, interactions={},
    )


def admit_and_seal_accepted_only(
    *,
    root: Path,
    generation_id: str,
    proposals: Mapping[str, Any],
    resume: bool = False,
    partial: bool = False,
) -> dict[str, Any]:
    """Admit three-slot generation; seal only accepted slots; never overwrite."""
    if set(proposals) - set(REQUIRED_SLOTS) or (not partial and set(proposals) != set(REQUIRED_SLOTS)):
        raise H5Error("exactly three proposal slots required")
    envelope = {
        slot: proposals[slot].to_dict() if isinstance(proposals[slot], ModularRewardSpec) else proposals[slot]
        for slot in REQUIRED_SLOTS if slot in proposals
    }
    receipt = admit_three_slot_generation(envelope)
    sealed: dict[str, Any] = {}
    for slot_result in receipt.slots:
        if slot_result.status not in ("admitted", "repaired_admitted"):
            continue
        path = root / "artifacts" / generation_id / f"{slot_result.slot}.reward.json"
        if path.exists() or Path(str(path) + ".complete").exists():
            if not resume:
                raise H5Error(f"sealed reward artifact already exists: {path.name}")
            identity = slot_result.identity
        else:
            identity = seal_modular_artifact(envelope[slot_result.slot], path, overwrite=False, allow_archive_only=True)
        verified, meta = verify_sealed_modular_artifact(
            path, allow_archive_only=True, expected_identity=identity,
            expected_spec_sha256=slot_result.spec_digest,
        )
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
    _recovering: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        self.auth_digest = verify_external_authorization(self.authorization)
        self.root = Path(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        if self.policy not in POLICY_MILESTONES:
            raise H5Error(f"unsupported live thin policy: {self.policy}")
        self.milestones = POLICY_MILESTONES[self.policy]
        self.development_episodes = development_episodes_for_child(self.authorization, DEV_EPISODES)
        self.campaign = load_campaign_ledger(self.root)
        check_campaign_headroom(self.campaign, self.authorization)

    def prepare_recovery(self) -> None:
        self.backend.prepare_recovery()
        self._recovering = True

    def _recover(self, attempt_id: str, expected: Mapping[str, Any]) -> dict[str, Any] | None:
        if self._recovering:
            return self.backend.recovery_receipt(attempt_id, expected)
        return None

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
        fixture_donor = donor_meta.get("fixture_only") is True
        donor = bind_campaign_donor(
            donor_meta,
            verify_filesystem=bool(donor_meta.get("environment_contract")) and not fixture_donor,
            smoke_digest=self.authorization.get("h15_qualification_parent"),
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
        # A binding alone cannot reconstruct scheduler observations or settled work.
        for cid in state.arms:
            bind_path = self.root / "candidates" / cid / "h2_binding.json"
            if bind_path.exists() and not self._recovering:
                raise H5Error(f"existing binding for {cid} requires qualified campaign recovery")
        scheduler = OfflineScheduler(
            self.policy, allow_partial_thin=self.authorization.get("xai_generation_child") in (1, 2, 3),
        )
        attempt_n = 0
        dev_episodes = self.development_episodes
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
                train_attempt = f"g{generation_index}-train-{attempt_n}-{cid}-{target}"
                eval_attempt = f"g{generation_index}-eval-{attempt_n}-{cid}-{target}"
                if delta <= 0:
                    raise H5Error("scheduler requested a nonadvancing training frontier")
                train_receipt = self._recover(train_attempt, {"candidate_id": cid, "step": target})
                if train_receipt is None:
                    self._check_budget(train=delta, development_eps=dev_episodes)
                    ceilings = ceilings_from_authorization(self.authorization)
                    remaining_recon = int(
                        ceilings["reconstruction_interactions"]
                        - float(self.campaign["totals"].get("reconstruction_interactions") or 0)
                    )
                    recon_budget = conservative_reconstruction_budget(
                        resume=resume,
                        episode_max_steps=EPISODE_MAX_STEPS,
                        remaining_reconstruction=remaining_recon,
                    )
                    # Reserve gradient capacity before physical dispatch.
                    check_campaign_headroom(
                        self.campaign,
                        self.authorization,
                        delta={
                            "committed_training": delta,
                            "physical_training_interactions": delta,
                            "attempted_gradient_updates": delta,
                            "reconstruction_interactions": recon_budget,
                            "development_episodes": dev_episodes,
                            "charged_evaluation_interactions": dev_episodes * EPISODE_MAX_STEPS,
                            "physical_evaluation_steps": dev_episodes * EPISODE_MAX_STEPS,
                        },
                    )
                    train_receipt = self.backend.train_until(
                        candidate_id=cid,
                        target=target,
                        attempt_id=train_attempt,
                        train_budget=max(1, delta),
                        recon_budget=recon_budget,
                        resume=resume,
                    )
                recovered = bool(train_receipt.get("recovered_receipt"))
                if recovered and train_receipt.get("train_charged") is None:
                    raise H5Error(f"recovered train receipt missing train_charged: {train_attempt}")
                charged = int(train_receipt.get("train_charged") or (0 if recovered else delta))
                if train_receipt.get("updates_started") is None and not recovered:
                    # Prefer authoritative updates_started; fall back only for deterministic fixtures.
                    attempted_updates = int(train_receipt.get("updates") or charged)
                elif train_receipt.get("updates_started") is None and recovered:
                    raise H5Error(f"recovered train receipt missing updates_started: {train_attempt}")
                else:
                    attempted_updates = int(train_receipt["updates_started"])
                if train_receipt.get("recon_charged") is None and recovered:
                    raise H5Error(f"recovered train receipt missing recon_charged: {train_attempt}")
                if train_receipt.get("cpu_seconds") is None and recovered:
                    raise H5Error(f"recovered train receipt missing cpu_seconds: {train_attempt}")
                recon = int(train_receipt.get("recon_charged") or train_receipt.get("reconstruction_delta") or 0)
                self._train_used += charged
                self.campaign = record_campaign_event(
                    self.root,
                    self.authorization,
                    event="train_segment",
                    attempt_id=train_attempt,
                    recovered=recovered,
                    journal_settlement=train_receipt.get("journal_settlement"),
                    delta={
                        "committed_training": train_receipt.get("train_committed", charged),
                        "physical_training_interactions": charged,
                        "attempted_gradient_updates": attempted_updates,
                        "reconstruction_interactions": recon,
                        "wall_seconds": float(train_receipt.get("wall_seconds") or 0.0),
                        "cpu_seconds": float(train_receipt.get("cpu_seconds") or 0.0),
                        "peak_process_tree_rss_bytes": train_receipt.get("peak_rss_bytes", 0),
                        "additional_disk_bytes": train_receipt.get("disk_bytes", 0),
                    },
                )
                eval_receipt = self._recover(eval_attempt, {
                    "candidate_id": cid, "train_age": target, "episodes": dev_episodes, "kind": "development",
                })
                if eval_receipt is None:
                    self._check_budget(development_eps=dev_episodes)
                    check_campaign_headroom(
                        self.campaign,
                        self.authorization,
                        delta={
                            "development_episodes": dev_episodes,
                            "charged_evaluation_interactions": dev_episodes * EPISODE_MAX_STEPS,
                            "physical_evaluation_steps": dev_episodes * EPISODE_MAX_STEPS,
                        },
                    )
                    eval_receipt = self.backend.evaluate_development(
                        candidate_id=cid,
                        train_age=target,
                        episodes=dev_episodes,
                        attempt_id=eval_attempt,
                        development_budget=dev_episodes * EPISODE_MAX_STEPS,
                    )
                if train_receipt.get("checkpoint_digest") and eval_receipt.get("checkpoint_digest") != train_receipt["checkpoint_digest"]:
                    raise H5Error("development evaluation differs from the settled training checkpoint")
                if eval_receipt.get("settlement_status") != "complete":
                    raise H5Error("development evaluation settlement incomplete")
                self._dev_episodes_used += dev_episodes
                physical_steps = int(eval_receipt.get("physical_evaluation_steps") or 0)
                charged_eval = int(
                    eval_receipt.get("charged_evaluation_interactions")
                    or (dev_episodes * EPISODE_MAX_STEPS)
                )
                eval_recovered = bool(eval_receipt.get("recovered_receipt"))
                self.campaign = record_campaign_event(
                    self.root,
                    self.authorization,
                    event="development_eval",
                    attempt_id=eval_attempt,
                    recovered=eval_recovered,
                    journal_settlement=eval_receipt.get("journal_settlement"),
                    delta={
                        "development_episodes": dev_episodes,
                        "physical_evaluation_steps": physical_steps,
                        "charged_evaluation_interactions": charged_eval,
                        "wall_seconds": float(eval_receipt.get("wall_seconds") or 0.0),
                        "cpu_seconds": float(eval_receipt.get("cpu_seconds") or 0.0),
                        "peak_process_tree_rss_bytes": eval_receipt.get("peak_rss_bytes", 0),
                        "additional_disk_bytes": eval_receipt.get("disk_bytes", 0),
                    },
                )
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
                    physical_evaluation_steps=physical_steps,
                    charged_evaluation_interactions=charged_eval,
                    development_attempt_id=eval_attempt,
                    **({"development_rows": eval_receipt.get("rows"),
                        "training_charged": charged,
                        "training_committed": train_receipt.get("train_committed", charged),
                        "training_wall_seconds": train_receipt.get("wall_seconds"),
                        "reconstruction_charged": recon,
                        "reward_component_diagnostics": train_receipt.get("reward_component_diagnostics"),
                        } if self.authorization.get("xai_generation_child") else {}),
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

        # Provisional finalist â€” not yet verified / not releasable.
        cid = state.selected
        arm = state.arms[cid]
        resolved = resolve_genuine_checkpoint_digest(
            run_root=self.root, candidate_id=cid, train_age=int(arm.age)
        )
        ckpt = resolved["checkpoint_digest"]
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
        if self.authorization.get("independent_verification_authorized") is False:
            return {
                **pending, "reason": "INDEPENDENT_VERIFICATION_REQUIRES_AUTHORIZATION",
                "checkpoint_identity": resolved,
                "committed_train": sum(int(a.age) for a in state.arms.values() if not a.spec.is_donor),
                "decisions": list(state.decisions),
                "ages": {c: int(a.age) for c, a in state.arms.items()},
                "restore_exercised": restore_done, "publish_policy": False,
            }
        verify_attempt = f"g{generation_index}-verify-{cid}"
        v_receipt = self._recover(verify_attempt, {
            "candidate_id": cid, "train_age": int(arm.age), "episodes": VERIFY_EPISODES,
            "kind": "verification", "checkpoint_digest": ckpt,
        })
        if v_receipt is None:
            self._check_budget(verify_eps=VERIFY_EPISODES)
            check_campaign_headroom(
                self.campaign,
                self.authorization,
                delta={
                    "verification_episodes": VERIFY_EPISODES,
                    "charged_evaluation_interactions": VERIFY_EPISODES * EPISODE_MAX_STEPS,
                    "physical_evaluation_steps": VERIFY_EPISODES * EPISODE_MAX_STEPS,
                },
            )
            v_receipt = self.backend.evaluate_verification(
                candidate_id=cid,
                train_age=int(arm.age),
                checkpoint_digest=ckpt,
                episodes=VERIFY_EPISODES,
                attempt_id=verify_attempt,
                development_budget=VERIFY_EPISODES * EPISODE_MAX_STEPS,
            )
        self._verify_episodes_used += VERIFY_EPISODES
        physical_steps = int(v_receipt.get("physical_evaluation_steps") or 0)
        charged_eval = int(
            v_receipt.get("charged_evaluation_interactions")
            or (VERIFY_EPISODES * EPISODE_MAX_STEPS)
        )
        v_recovered = bool(v_receipt.get("recovered_receipt"))
        self.campaign = record_campaign_event(
            self.root,
            self.authorization,
            event="verification_eval",
            attempt_id=verify_attempt,
            recovered=v_recovered,
            journal_settlement=v_receipt.get("journal_settlement"),
            delta={
                "verification_episodes": VERIFY_EPISODES,
                "physical_evaluation_steps": physical_steps,
                "charged_evaluation_interactions": charged_eval,
                "wall_seconds": float(v_receipt.get("wall_seconds") or 0.0),
                "cpu_seconds": float(v_receipt.get("cpu_seconds") or 0.0),
                "peak_process_tree_rss_bytes": v_receipt.get("peak_rss_bytes", 0),
                "additional_disk_bytes": v_receipt.get("disk_bytes", 0),
            },
        )
        # Consume identities from the verified evaluation receipt â€” not caller reconstruction alone.
        receipt_ckpt = str(v_receipt.get("checkpoint_digest") or "")
        receipt_exec = str(v_receipt.get("executable_sha256") or "")
        receipt_reward = str(v_receipt.get("reward_spec_sha256") or provisional["reward_spec_sha256"])
        if receipt_ckpt and receipt_ckpt != ckpt:
            raise H5Error("verification receipt checkpoint_digest mismatches resolved finalist")
        if receipt_exec and receipt_exec != arm.spec.reward_sha256:
            raise H5Error("verification receipt executable_sha256 mismatches finalist")
        verified = apply_verification_evidence(
            pending,
            candidate_id=str(v_receipt.get("candidate_id") or cid),
            checkpoint_digest=receipt_ckpt or ckpt,
            executable_sha256=receipt_exec or arm.spec.reward_sha256,
            reward_spec_sha256=receipt_reward,
            clean=int(v_receipt["clean"]),
            unsafe=int(v_receipt["unsafe"]),
            episodes=VERIFY_EPISODES,
            settlement_status=str(v_receipt.get("settlement_status") or ""),
            scenario_count=int(v_receipt.get("scenario_count") or 0),
        )
        verified["checkpoint_identity"] = resolved
        verified["verification_receipt_identities"] = {
            "checkpoint_digest": receipt_ckpt or ckpt,
            "model_sha256": v_receipt.get("model_sha256"),
            "executable_sha256": receipt_exec or arm.spec.reward_sha256,
            "reward_spec_sha256": receipt_reward,
            "eval_seed": v_receipt.get("eval_seed"),
            "start_case": v_receipt.get("start_case"),
            "scenario_panel_id": v_receipt.get("scenario_panel_id"),
        }
        verified["committed_train"] = sum(int(a.age) for a in state.arms.values() if not a.spec.is_donor)
        verified["decisions"] = list(state.decisions)
        verified["ages"] = {c: int(a.age) for c, a in state.arms.items()}
        verified["restore_exercised"] = restore_done
        verified["publish_policy"] = False
        self._trace("generation_final", status=verified["status"], candidate_id=cid)
        return verified


@dataclass
class DeterministicTestBackend:
    """Offline gate backend â€” injectable outcomes, zero simulator."""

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
