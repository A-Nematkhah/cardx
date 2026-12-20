"""Live H2 execution adapter — fail-closed without explicit authorization.

Wires scheduler intents to existing H1 LearnerSession / shared replay / checkpoint
stack. Does not implement a second SAC or replay buffer.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from cardx.h2.contracts import (
    H,
    Lifecycle,
    ReplayRegime,
    SearchState,
)
from cardx.h2.engine import LiveExecutionDenied
from cardx.h2.registry import pause_candidate, resume_candidate
from cardx.transitions import write_json


@dataclass(frozen=True)
class SharedBindingIdentity:
    search_id: str
    candidate_id: str
    reward_id: str
    reward_sha256: str
    regime: str
    shared_ratio: float
    donor_digest: Optional[str]
    own_replay_id: str
    shared_sidecar_id: str
    resource_authorization_id: str
    absolute_committed_fidelity: int

    def as_dict(self) -> dict:
        return {
            "search_id": self.search_id,
            "candidate_id": self.candidate_id,
            "reward_id": self.reward_id,
            "reward_sha256": self.reward_sha256,
            "regime": self.regime,
            "shared_ratio": float(self.shared_ratio),
            "donor_digest": self.donor_digest,
            "own_replay_id": self.own_replay_id,
            "shared_sidecar_id": self.shared_sidecar_id,
            "resource_authorization_id": self.resource_authorization_id,
            "absolute_committed_fidelity": int(self.absolute_committed_fidelity),
        }


def build_binding(
    state: SearchState,
    candidate_id: str,
    *,
    authorization_id: str,
    own_replay_id: str,
    shared_sidecar_id: str = "",
) -> SharedBindingIdentity:
    arm = state.arms[candidate_id]
    return SharedBindingIdentity(
        search_id=state.search_id,
        candidate_id=candidate_id,
        reward_id=arm.spec.reward_id,
        reward_sha256=arm.spec.reward_sha256,
        regime=arm.regime.value,
        shared_ratio=float(arm.spec.shared_ratio),
        donor_digest=arm.donor_digest or (state.donor.donor_digest if state.donor else None),
        own_replay_id=own_replay_id,
        shared_sidecar_id=shared_sidecar_id,
        resource_authorization_id=authorization_id,
        absolute_committed_fidelity=int(arm.age),
    )


def validate_restore_binding(stored: dict, expected: SharedBindingIdentity) -> None:
    """Reject incompatible shared/isolated restores."""
    checks = [
        ("search_id", expected.search_id),
        ("candidate_id", expected.candidate_id),
        ("reward_sha256", expected.reward_sha256),
        ("regime", expected.regime),
    ]
    for key, value in checks:
        if stored.get(key) != value:
            raise ValueError(f"restore binding mismatch on {key}: {stored.get(key)!r} != {value!r}")
    if abs(float(stored.get("shared_ratio", -1)) - float(expected.shared_ratio)) > 1e-12:
        raise ValueError("restore binding mismatch on shared_ratio")
    if expected.regime == ReplayRegime.FROZEN_SHARED_REPLAY.value:
        if not expected.donor_digest:
            raise ValueError("shared restore requires donor_digest")
        if stored.get("donor_digest") != expected.donor_digest:
            raise ValueError("restore rejected: different donor")
    if stored.get("resource_authorization_id") != expected.resource_authorization_id:
        raise ValueError("restore rejected: invalid resource authorization")


@dataclass
class LiveAdapterConfig:
    authorization_path: Optional[Path] = None
    require_live_flag: bool = True
    device: str = "cpu"
    workers: int = 1
    repo_root: Optional[Path] = None


@dataclass
class LiveExecutionAdapter:
    """Authorized progressive worker switcher (not executable without signed scope)."""

    state: SearchState
    root: Path
    config: LiveAdapterConfig = field(default_factory=LiveAdapterConfig)
    active_candidate: Optional[str] = None
    bindings: dict[str, SharedBindingIdentity] = field(default_factory=dict)
    _bank_cache: dict[str, Any] = field(default_factory=dict, repr=False)

    def _require_authorization(self, *, preflight_only: bool = False) -> dict:
        if self.config.require_live_flag and not self.state.live_execution_enabled:
            raise LiveExecutionDenied("H2 live adapter denied: search.live_execution_enabled is false")
        if self.config.authorization_path is None or not Path(self.config.authorization_path).is_file():
            raise LiveExecutionDenied("H2 live adapter denied: missing separate signed authorization file")
        auth = json.loads(Path(self.config.authorization_path).read_text(encoding="utf-8"))
        if auth.get("fixture_only") is True and not preflight_only:
            raise LiveExecutionDenied("offline fixture cannot authorize live execution")
        if not auth.get("authorized") or auth.get("scope") != "H2_LIVE_OR_SMOKE":
            raise LiveExecutionDenied("H2 live adapter denied: authorization scope invalid")
        if auth.get("live_execution_enabled") is not True:
            raise LiveExecutionDenied("H2 live adapter denied: live_execution_enabled not true in auth")
        # Scientific live paths always require an immutable authorization digest.
        # Presence of interaction_limits or LIVE_SMOKE mode cannot be bypassed by
        # clearing require_immutable_digest.
        from cardx.auth_seal import AuthorizationImmutabilityError, verify_authorization_digest

        mode = auth.get("execution_mode")
        if mode not in (None, "LIVE_SMOKE", "LIVE_SCIENTIFIC_PILOT"):
            raise LiveExecutionDenied(f"H2 live adapter denied: unsupported execution_mode={mode}")
        if mode in ("LIVE_SMOKE", "LIVE_SCIENTIFIC_PILOT") or auth.get("interaction_limits") or auth.get("require_immutable_digest"):
            if not auth.get("authorization_sha256"):
                raise LiveExecutionDenied("H2 live adapter denied: missing authorization_sha256")
            try:
                verify_authorization_digest(auth)
            except AuthorizationImmutabilityError as exc:
                raise LiveExecutionDenied(f"H2 live adapter denied: {exc}") from exc
            if auth.get("interaction_limits") and auth.get("require_immutable_digest") is False:
                raise LiveExecutionDenied(
                    "H2 live adapter denied: require_immutable_digest=false cannot bypass "
                    "scientific interaction_limits admission"
                )
        # Narrow H4 modular qualification: require nested qualification fields when enabled.
        if auth.get("modular_live_enabled") is True or auth.get("modular_candidate_ids"):
            if auth.get("h4_qualification") != "H4_LIVE_ENGINEERING_QUALIFICATION":
                raise LiveExecutionDenied(
                    "H2 live adapter denied: modular_live_enabled requires "
                    "h4_qualification=H4_LIVE_ENGINEERING_QUALIFICATION"
                )
            if auth.get("modular_live_enabled") is not True:
                raise LiveExecutionDenied("H2 live adapter denied: modular_candidate_ids without modular_live_enabled")
            by_cand = auth.get("modular_by_candidate") or {}
            if by_cand:
                for cid in auth.get("modular_candidate_ids") or []:
                    entry = by_cand.get(cid) or {}
                    if not entry.get("identity") or not entry.get("spec_sha256") or not entry.get("artifact"):
                        raise LiveExecutionDenied(
                            f"H2 live adapter denied: modular_by_candidate[{cid}] incomplete"
                        )
            else:
                if not auth.get("modular_reward_identity") or not auth.get("modular_spec_sha256"):
                    raise LiveExecutionDenied("H2 live adapter denied: missing sealed modular reward identity")
                if not auth.get("modular_artifact"):
                    raise LiveExecutionDenied("H2 live adapter denied: missing modular_artifact path")
            donor = auth.get("donor") or {}
            if not donor.get("expected_digest"):
                raise LiveExecutionDenied("H2 live adapter denied: missing donor.expected_digest for H4 modular")
        return auth

    def register_binding(self, candidate_id: str, *, authorization_id: str) -> SharedBindingIdentity:
        arm = self.state.arms[candidate_id]
        bind = build_binding(
            self.state,
            candidate_id,
            authorization_id=authorization_id,
            own_replay_id=f"{self.state.search_id}:{candidate_id}:own",
            shared_sidecar_id=(
                f"{self.state.search_id}:{candidate_id}:shared:{arm.donor_digest or 'none'}"
                if arm.regime != ReplayRegime.ISOLATED_REPLAY
                else ""
            ),
        )
        self.bindings[candidate_id] = bind
        return bind

    def _persist_binding(self, candidate_id: str, bind: SharedBindingIdentity) -> Path:
        cand_root = self.root / "candidates" / candidate_id
        bind_path = cand_root / "h2_binding.json"
        bind_path.parent.mkdir(parents=True, exist_ok=True)
        # Refresh absolute fidelity from runtime age.
        payload = bind.as_dict()
        payload["absolute_committed_fidelity"] = int(self.state.arms[candidate_id].age)
        write_json(bind_path, payload)
        return bind_path

    def train_until(self, candidate_id: str, target: int) -> dict[str, Any]:
        """Execute absolute train_until via LearnerSession — blocked unless authorized.

        When authorization.execution_mode is LIVE_SMOKE or LIVE_SCIENTIFIC_PILOT,
        executes Shared-SAC training through cardx.h2.live_train (requires active
        BudgetJournal reservation). Otherwise returns the session construction
        payload only (unit-test path).
        """
        auth = self._require_authorization()
        if int(target) > H:
            raise ValueError("target exceeds reference horizon")
        bind = self.bindings.get(candidate_id) or self.register_binding(
            candidate_id, authorization_id=str(auth.get("authorization_id") or auth.get("id") or "unknown")
        )
        self._persist_binding(candidate_id, bind)
        self.active_candidate = candidate_id
        arm = self.state.arms[candidate_id]
        arm.lifecycle = Lifecycle.ACTIVE
        arm.paused = False

        if auth.get("execution_mode") in ("LIVE_SMOKE", "LIVE_SCIENTIFIC_PILOT"):
            return self._execute_live_path(candidate_id, int(target), auth, bind)

        from cardx.session import LearnerSession, absolute_train_until

        cand_root = self.root / "candidates" / candidate_id
        session = LearnerSession(
            root=cand_root,
            config_file=Path(auth["learner_config"]),
            panels=None,
            reward_file=Path(auth["reward_file"]) if auth.get("reward_file") else None,
        )
        return {"session": session, "binding": bind.as_dict(), "target": int(target), "helper": absolute_train_until}

    def _donor_bundle(
        self,
        reward_id: str,
        *,
        authorization: dict | None = None,
        modular_artifact: str | None = None,
        candidate_id: str | None = None,
    ):
        """Bank is cached once; reward specs are per reward_id (no redundant donor reload)."""
        from cardx.h2.live_train import load_frozen_donor_bank_only, load_h15_campaign_bank, reward_spec_for_authorized

        repo = Path(self.config.repo_root or Path.cwd())
        donor = (authorization or {}).get("donor", {})
        h15 = donor.get("environment_contract") is not None
        bank_key = donor["expected_digest"] if h15 else "_frozen_donor_bank"
        if bank_key not in self._bank_cache:
            self._bank_cache[bank_key] = (
                load_h15_campaign_bank(donor, smoke_digest=(authorization or {}).get("h15_qualification_parent"))
                if h15 else load_frozen_donor_bank_only(repo)
            )
        return self._bank_cache[bank_key], reward_spec_for_authorized(
            reward_id,
            authorization=authorization,
            modular_artifact=modular_artifact,
            candidate_id=candidate_id,
        )

    def _execute_live_path(
        self,
        candidate_id: str,
        target: int,
        auth: dict,
        bind: SharedBindingIdentity,
    ) -> dict[str, Any]:
        from cardx.config import Config
        from cardx.h2.live_train import execute_shared_segment
        from cardx.resources import current_attempt

        mode = auth.get("execution_mode")
        if current_attempt() is None:
            raise LiveExecutionDenied(f"H2 {mode} denied: no journaled BudgetJournal reservation")
        arm = self.state.arms[candidate_id]
        if arm.regime != ReplayRegime.FROZEN_SHARED_REPLAY:
            raise ValueError(f"{mode} path currently supports FROZEN_SHARED_REPLAY only")
        cfgs = auth["candidate_configs"][candidate_id]
        config = Config(**cfgs["config"])
        scenario = dict(cfgs["scenario"])
        horizon = int(cfgs["horizon"])
        if int(target) > horizon:
            raise ValueError("target exceeds candidate horizon")
        modular_ids = set(auth.get("modular_candidate_ids") or [])
        modular_artifact = None
        if candidate_id in modular_ids or str(arm.spec.reward_id).startswith("h4_modular_v1"):
            modular_artifact = cfgs.get("modular_artifact") or auth.get("modular_artifact")
            if not modular_artifact:
                raise LiveExecutionDenied("modular candidate missing sealed modular_artifact path")
        bank, spec = self._donor_bundle(
            arm.spec.reward_id,
            authorization=auth if modular_artifact else None,
            modular_artifact=modular_artifact,
            candidate_id=candidate_id,
        )
        cand_root = self.root / "candidates" / candidate_id
        resume = (cand_root / "checkpoint_link.json").is_file()
        fingerprint_steps = set(int(x) for x in (cfgs.get("fingerprint_steps") or []))
        fingerprint_steps.add(int(target))
        prior_age = int(arm.age)
        recovery_every = int(cfgs.get("recovery_every") or auth.get("recovery_every") or 1000)
        result = execute_shared_segment(
            repo_root=Path(self.config.repo_root or Path.cwd()),
            candidate_root=cand_root,
            config=config,
            reward_id=arm.spec.reward_id,
            scenario=scenario,
            shared_ratio=float(arm.spec.shared_ratio),
            target=int(target),
            horizon=horizon,
            authorization_sha256=str(auth.get("authorization_sha256") or auth.get("authorization_id")),
            attempt_id=str(auth.get("attempt_id") or "smoke"),
            candidate_id=candidate_id,
            execution_id=str(cfgs.get("execution_id") or auth.get("execution_id") or "unknown"),
            resume=resume,
            bank=bank,
            reward_spec=spec,
            fingerprint_steps=fingerprint_steps,
            recovery_every=recovery_every,
            modular_artifact=modular_artifact,
            modular_identity=(
                ((auth.get("modular_by_candidate") or {}).get(candidate_id) or {}).get("identity")
                or auth.get("modular_reward_identity")
            )
            if modular_artifact
            else None,
            authorization=auth if modular_artifact else None,
        )
        arm.age = int(result["step"])
        bind = self.register_binding(
            candidate_id,
            authorization_id=str(auth.get("authorization_id") or auth.get("id") or "unknown"),
        )
        self._persist_binding(candidate_id, bind)
        delta = max(0, int(arm.age) - prior_age)
        from cardx.h2.accounting import apply_train_delta, persist_ledger, sample_peak_ram_bytes
        from cardx.h2.contracts import gradients_for_committed

        updates_delta = max(
            0,
            gradients_for_committed(int(arm.age)) - gradients_for_committed(prior_age),
        )
        # Prefer measured update counters when present (continuation may differ from formula only if interrupted).
        measured_updates = int(result.get("updates") or 0)
        if prior_age > 0 and measured_updates:
            updates_delta = max(0, measured_updates - gradients_for_committed(prior_age))
        elif measured_updates and prior_age == 0:
            updates_delta = measured_updates
        recon_delta = int((result.get("reconstruction_delta") or 0))
        apply_train_delta(
            self.state.cost,
            train_delta=delta,
            updates_delta=updates_delta,
            reconstruction_delta=recon_delta,
            wall_delta=float(result.get("wall_seconds") or 0.0),
            peak_ram_bytes=sample_peak_ram_bytes(self.state.cost.peak_ram_bytes),
            checkpoints=1,
        )
        persist_ledger(
            self.root / "search_cost_ledger.json",
            self.state.cost,
            extra={"search_id": self.state.search_id, "revision": self.state.revision + 1},
        )
        self.state.revision += 1
        self.state.decisions.append({
            "action": "TRAIN_UNTIL",
            "candidate_id": candidate_id,
            "target": int(target),
            "age": arm.age,
            "execution_mode": mode,
            "train_delta": delta,
            "updates_delta": updates_delta,
        })
        return {"binding": bind.as_dict(), "target": int(target), "result": result, "mode": mode}

    # Backward-compatible alias for historical smoke callers/tests.
    def _execute_live_smoke(self, candidate_id: str, target: int, auth: dict, bind: SharedBindingIdentity):
        return self._execute_live_path(candidate_id, target, auth, bind)

    def pause_active(self, reason: str = "worker_switch") -> Optional[str]:
        cid = self.active_candidate
        if cid is None:
            return None
        pause_candidate(self.state, cid, reason)
        self.state.cost.checkpoint_persist_ops += 0  # already published by train path
        self.release_active()
        return cid

    def release_active(self) -> None:
        self.active_candidate = None

    def restore_candidate(self, candidate_id: str, *, expected: SharedBindingIdentity) -> None:
        auth = self._require_authorization()
        cand_root = self.root / "candidates" / candidate_id
        stored = json.loads((cand_root / "h2_binding.json").read_text(encoding="utf-8"))
        validate_restore_binding(stored, expected)
        if expected.regime == ReplayRegime.FROZEN_SHARED_REPLAY.value:
            if expected.donor_digest != (self.state.donor.donor_digest if self.state.donor else None):
                raise ValueError("restore rejected: search donor changed")
            sealed_donor = (auth.get("donor") or {}).get("expected_digest")
            if sealed_donor and expected.donor_digest != sealed_donor:
                raise ValueError("restore rejected: donor differs from authorization")
        resume_candidate(self.state, candidate_id, "restore_for_continuation")
        self.state.cost.restore_ops += 1
        self.active_candidate = candidate_id
        self.bindings[candidate_id] = expected
        self.state.decisions.append({
            "action": "RESTORE",
            "candidate_id": candidate_id,
            "age": self.state.arms[candidate_id].age,
        })
