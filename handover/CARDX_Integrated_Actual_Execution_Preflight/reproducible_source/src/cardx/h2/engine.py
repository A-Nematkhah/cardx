"""Offline H2 progressive search engine (no simulator / no SAC updates)."""
from __future__ import annotations

from typing import Optional

from cardx.h2.contracts import (
    BLOCK,
    DEV_EPISODES,
    H,
    HARM_STOP_UNSAFE,
    Observation,
    SearchState,
    TaskMode,
    feasible_task_b,
    gradients_for_committed,
)
from cardx.h2.policy import Intent, finalize_search, select_next_training_block
from cardx.h2.replay import PrefixReplayer


class LiveExecutionDenied(PermissionError):
    pass


# Astra synthetic cost model (file 15) — fixture prices only.
WRITE_SECONDS = 4.0
WRITES_PER_BLOCK = 5
EVAL_SECONDS = 10.0
EVAL_STEPS = 3000
SWITCH_SECONDS = 4.0
RESTORE_SECONDS = 6.0
RESTORE_STEPS = 40
CPU_RATIO = 0.98
PEAK_GIB = 2
DISK_MIB_PER_WRITE = 30
DEFAULT_WALL_CAP = 30_000.0
EXHAUSTION_WALL_CAP = 10_000.0


class OfflineSearchEngine:
    """Replays a scheduler against a PrefixReplayer with Astra fault/cost semantics."""

    def __init__(
        self,
        state: SearchState,
        replayer: PrefixReplayer,
        *,
        max_intents: int = 100,
        wall_cap: Optional[float] = None,
        case_name: str = "",
    ):
        if state.live_execution_enabled:
            raise LiveExecutionDenied("engine constructed with live flag; denied")
        self.state = state
        self.replayer = replayer
        self.max_intents = max_intents
        self.case_name = case_name or getattr(replayer, "case", "")
        if wall_cap is None:
            wall_cap = EXHAUSTION_WALL_CAP if self.case_name == "exhaustion" else DEFAULT_WALL_CAP
        self.wall_cap = float(wall_cap)
        self.trace: list[dict] = []
        self.attempt = 0
        self.attempted_train = 0
        self.last_worker: Optional[str] = None
        self.started_learners: set[str] = set()
        self.wall_s = 0.0

    def _role_bucket(self, cid: str, reason: str) -> str:
        arm = self.state.arms[cid]
        if arm.spec.is_donor or reason.startswith("donor"):
            return "donor"
        if "probe" in reason:
            return "probe"
        return "recipient"

    def _add_committed(self, cid: str, delta: int, reason: str) -> None:
        if delta <= 0:
            return
        bucket = self._role_bucket(cid, reason)
        if bucket == "donor":
            self.state.cost.donor_train += delta
        elif bucket == "probe":
            self.state.cost.protected_probe_train += delta
        else:
            self.state.cost.recipient_train += delta

    def _precheck_wall(self, train_s: float, *, evaluate: bool, switching: bool, restoring: bool) -> bool:
        projected = self.wall_s + float(train_s) + WRITES_PER_BLOCK * WRITE_SECONDS
        if evaluate:
            projected += EVAL_SECONDS
        if switching:
            projected += SWITCH_SECONDS
        if restoring:
            projected += RESTORE_SECONDS
        return projected <= self.wall_cap + 1e-9

    def _charge_wall(self, train_s: float, *, evaluate: bool, switching: bool, restoring: bool, durable_writes: int) -> None:
        self.wall_s += float(train_s) + durable_writes * WRITE_SECONDS
        if evaluate:
            self.wall_s += EVAL_SECONDS
            self.state.cost.evaluation_episodes += DEV_EPISODES
            self.state.cost.evaluation_interactions += EVAL_STEPS
        if switching:
            self.wall_s += SWITCH_SECONDS
        if restoring:
            self.wall_s += RESTORE_SECONDS
            self.state.cost.reconstruction_interactions += RESTORE_STEPS
            self.state.cost.restore_ops += 1
        self.state.cost.active_wall_seconds = self.wall_s
        self.state.cost.cpu_seconds = self.wall_s * CPU_RATIO
        self.state.cost.peak_ram_bytes = max(self.state.cost.peak_ram_bytes, int(PEAK_GIB * (1 << 30)))
        self.state.cost.disk_bytes += int(durable_writes * DISK_MIB_PER_WRITE * (1 << 20))

    def _apply_train(self, intent: Intent) -> Optional[Observation]:
        assert intent.candidate_id is not None and intent.target is not None
        cid = intent.candidate_id
        target = int(intent.target)
        arm = self.state.arms[cid]
        prev = arm.age
        if target < prev:
            raise ValueError("train_until target below current age")
        horizon = int(getattr(self.state, "horizon", H) or H)
        if target > horizon:
            raise ValueError("target exceeds horizon")

        switching = self.last_worker is not None and self.last_worker != cid
        restoring = cid in self.started_learners and (arm.paused or switching)
        first_start = cid not in self.started_learners

        # Process one scientific block at a time (scheduler already emits block targets).
        # For smoke milestones shorter than BLOCK, nxt collapses to the absolute target.
        t = prev
        last_ok: Optional[Observation] = None
        while t < target:
            nxt = min(t + BLOCK, target)
            # Authorize/reveal the observation for nxt before committing.
            obs = self.replayer.authorize(cid, nxt)
            train_s = float(obs.seconds_train)

            if not self._precheck_wall(train_s, evaluate=True, switching=switching, restoring=restoring):
                self.state.stopped = True
                self.state.stop_reason = "INCOMPLETE_RESOURCE"
                self.state.abstained = True
                self.state.selected = None
                return last_ok

            event = obs.event
            delta = nxt - t
            self.attempted_train += delta
            self.attempt += 1

            if event == "censored":
                # No observed block — do not commit training beyond available prefix.
                self.state.stopped = True
                self.state.stop_reason = "censored"
                self.state.abstained = True
                self.state.selected = None
                self.trace.append({"attempt": self.attempt, "id": cid, "t": t, "event": "censored", "clean": None, "unsafe": None})
                return last_ok

            if event == "publish_failed":
                # Attempted updates retained; no newly durable committed steps; skip evaluation.
                self.state.cost.failed_attempt_interactions += delta
                self.state.cost.gradient_updates += max(0, gradients_for_committed(nxt) - gradients_for_committed(t))
                self._charge_wall(train_s, evaluate=False, switching=switching, restoring=restoring, durable_writes=0)
                self.state.stopped = True
                self.state.stop_reason = "publish_failed"
                self.state.abstained = True
                self.state.selected = None
                self.trace.append({"attempt": self.attempt, "id": cid, "t": t, "event": "publish_failed", "clean": None, "unsafe": None})
                self.last_worker = cid
                self.started_learners.add(cid)
                return last_ok

            if event == "missing":
                # Train charged; evaluation missing → incomplete stop.
                self._add_committed(cid, delta, intent.reason)
                arm.age = nxt
                arm.looks[nxt] = obs
                if first_start:
                    self.started_learners.add(cid)
                    first_start = False
                g_delta = max(0, gradients_for_committed(nxt) - gradients_for_committed(t))
                self.state.cost.gradient_updates += g_delta
                self.state.cost.checkpoint_persist_ops += 1
                self._charge_wall(train_s, evaluate=True, switching=switching, restoring=restoring, durable_writes=WRITES_PER_BLOCK)
                # missing look is not usable for ranking
                self.state.stopped = True
                self.state.stop_reason = "missing"
                self.state.abstained = True
                self.state.selected = None
                self.trace.append({"attempt": self.attempt, "id": cid, "t": nxt, "event": "missing", "clean": None, "unsafe": None})
                self.last_worker = cid
                return obs

            if event != "ok":
                self.state.stopped = True
                self.state.stop_reason = f"observation_event:{event}"
                self.state.abstained = True
                return last_ok

            # Successful durable block
            self._add_committed(cid, delta, intent.reason)
            arm.age = nxt
            arm.looks[nxt] = obs
            last_ok = obs
            if first_start:
                self.started_learners.add(cid)
                first_start = False
            self.state.cost.gradient_updates += max(0, gradients_for_committed(nxt) - gradients_for_committed(t))
            self.state.cost.checkpoint_persist_ops += 1
            self._charge_wall(train_s, evaluate=True, switching=switching, restoring=restoring, durable_writes=WRITES_PER_BLOCK)
            self.trace.append(
                {
                    "attempt": self.attempt,
                    "id": cid,
                    "t": nxt,
                    "event": intent.reason,
                    "clean": obs.clean,
                    "unsafe": obs.unsafe,
                }
            )
            if obs.unsafe >= HARM_STOP_UNSAFE:
                self.state.stopped = True
                self.state.stop_reason = "HARM_REVIEW"
                self.state.abstained = True
                self.state.selected = None
                return obs

            # Task B early stop
            if self.state.task == TaskMode.B_FIRST_SATISFACTORY:
                looks_sorted = sorted(k for k, v in arm.looks.items() if v.event == "ok")
                if len(looks_sorted) >= 2:
                    a, b = looks_sorted[-2], looks_sorted[-1]
                    la, lb = arm.looks[a], arm.looks[b]
                    if feasible_task_b(la.clean, la.unsafe) and feasible_task_b(lb.clean, lb.unsafe):
                        self.state.selected = cid
                        self.state.stopped = True
                        self.state.stop_reason = "TASK_B_CONFIRMED"
                        return obs

            switching = False
            restoring = False
            t = nxt
            self.last_worker = cid

        self.last_worker = cid
        return last_ok

    def reveal(self, cid: str, t: int) -> Observation:
        obs = self.replayer.reveal_if_authorized(cid, t)
        if obs.event == "ok":
            self.state.arms[cid].looks[int(t)] = obs
        return obs

    def run(self) -> dict:
        while not self.state.stopped and len(self.trace) < self.max_intents:
            intent = select_next_training_block(self.state, self.state.policy, self.reveal)
            self.state.decisions.append(
                {
                    "revision": self.state.revision,
                    "action": intent.action,
                    "candidate_id": intent.candidate_id,
                    "target": intent.target,
                    "reason": intent.reason,
                }
            )
            if intent.action == "TRAIN":
                self._apply_train(intent)
                self.state.revision += 1
                if self.state.stopped:
                    break
                continue
            if intent.action in ("LOCK", "ABSTAIN"):
                if intent.action == "LOCK":
                    self.state.selected = intent.candidate_id
                    self.state.abstained = False
                else:
                    self.state.abstained = True
                    self.state.selected = None
                self.state.stopped = True
                self.state.stop_reason = intent.reason
                break
            if intent.action == "STOP":
                self.state.stopped = True
                self.state.stop_reason = intent.reason
                break
            raise RuntimeError(f"unsupported intent {intent.action}")

        if not self.state.stopped:
            fin = finalize_search(self.state)
            self.state.stopped = True
            self.state.stop_reason = fin.reason
            if fin.action == "LOCK":
                self.state.selected = fin.candidate_id
                self.state.abstained = False
            else:
                self.state.abstained = True
                self.state.selected = None

        self.replayer.close_for_audit()
        horizon = int(getattr(self.state, "horizon", H) or H)
        retained_at_h = sorted(
            cid
            for cid, arm in self.state.arms.items()
            if arm.age >= horizon and not arm.paused and not arm.closed
        )
        return {
            "search_id": self.state.search_id,
            "policy": self.state.policy,
            "case": self.case_name,
            "selected": self.state.selected,
            "abstained": self.state.abstained,
            "stop_reason": self.state.stop_reason,
            "committed_train": self.state.cost.total_train,
            "attempted_train": self.attempted_train,
            "donor_train": self.state.cost.donor_train,
            "recipient_train": self.state.cost.recipient_train,
            "protected_probe_train": self.state.cost.protected_probe_train,
            "gradient_updates": self.state.cost.gradient_updates,
            "evaluation_interactions": self.state.cost.evaluation_interactions,
            "evaluation_episodes": self.state.cost.evaluation_episodes,
            "wall_s": self.wall_s,
            "cpu_s": self.state.cost.cpu_seconds,
            "at_H": "".join(retained_at_h),
            "retained_at_H": retained_at_h,
            "ages": {cid: int(arm.age) for cid, arm in self.state.arms.items()},
            "attempts": self.attempt,
            "trace": self.trace,
            "regime_set": sorted({arm.regime.value for arm in self.state.arms.values()}),
        }


def assert_no_live_training(state: SearchState) -> None:
    if state.live_execution_enabled:
        raise LiveExecutionDenied("live training flag set")
