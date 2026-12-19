"""Pure H2 scheduler policies — no simulator / SB3 / file IO."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Optional, Sequence

from cardx.h2.contracts import (
    BLOCK,
    H,
    POLICY_MILESTONES,
    Observation,
    SearchState,
    TaskMode,
    feasible_task_a,
    feasible_task_b,
    priority_key,
)


@dataclass(frozen=True)
class Intent:
    action: str  # TRAIN | PAUSE | RESUME | LOCK | ABSTAIN | EVALUATE | STOP
    candidate_id: Optional[str]
    target: Optional[int]
    reason: str
    revision: int


def rank_ids(state: SearchState, ids: Sequence[str], age: int) -> list[str]:
    scored = []
    for cid in ids:
        arm = state.arms[cid]
        look = arm.visible_look(age)
        if look is None:
            raise ValueError(f"missing observation for {cid} at {age}")
        scored.append((priority_key(look.clean, look.unsafe, arm.spec.ordinal), cid))
    scored.sort()
    return [cid for _, cid in scored]


def finalize_search(state: SearchState) -> Intent:
    horizon = int(getattr(state, "horizon", H) or H)
    if state.task == TaskMode.A_BEST_FEASIBLE_AT_H:
        eligible = []
        for cid, arm in state.arms.items():
            if arm.age < horizon and not arm.spec.is_donor:
                # donor at horizon may still be eligible if age==horizon
                pass
            look = arm.visible_look(horizon)
            if look is None:
                continue
            if feasible_task_a(look.clean, look.unsafe):
                eligible.append((priority_key(look.clean, look.unsafe, arm.spec.ordinal), cid))
        if not eligible:
            return Intent("ABSTAIN", None, None, "NO_ELIGIBLE_OBSERVED", state.revision)
        eligible.sort()
        return Intent("LOCK", eligible[0][1], horizon, "TASK_A_MIN_PRIORITY_AT_H", state.revision)
    if state.task == TaskMode.C_BUDGET_CONSTRAINED:
        latest = []
        for cid, arm in state.arms.items():
            if not arm.looks:
                continue
            t = max(arm.looks)
            look = arm.looks[t]
            if feasible_task_a(look.clean, look.unsafe):
                latest.append((priority_key(look.clean, look.unsafe, arm.spec.ordinal), cid, t))
        if not latest:
            return Intent("ABSTAIN", None, None, "TASK_C_NO_ELIGIBLE_LATEST", state.revision)
        latest.sort()
        return Intent("LOCK", latest[0][1], latest[0][2], "TASK_C_LATEST_POLICY", state.revision)
    return Intent("ABSTAIN", None, None, "TASK_B_NO_HIT", state.revision)


class OfflineScheduler:
    """Deterministic block planner producing TRAIN intents only (offline replay)."""

    def __init__(self, policy: str, *, allow_partial_thin: bool = False):
        self.policy = policy
        self.allow_partial_thin = allow_partial_thin
        self._plan: list[tuple[str, int, str]] = []
        self._idx = 0
        self._initialized = False

    def _append_rounds(self, ids: Sequence[str], n_blocks: int, reason: str, ages_from: dict[str, int]):
        for _ in range(n_blocks):
            for cid in ids:
                ages_from[cid] = ages_from.get(cid, 0) + BLOCK
                self._plan.append((cid, ages_from[cid], reason))

    def build_static_plan(self, ordinals: Sequence[str]) -> None:
        """Build Astra four-candidate plans that do not depend on outcomes (A/RR19/U3)."""
        ages = {c: 0 for c in ordinals}
        self._plan.clear()
        self._idx = 0
        if self.policy == "A":
            self._append_rounds(ordinals, 6, "uniform", ages)
        elif self.policy == "RR19":
            self._append_rounds(ordinals, 4, "uniform", ages)
            first3 = list(ordinals)[:3]
            self._append_rounds(first3, 1, "remainder", ages)
        elif self.policy == "U3":
            first3 = list(ordinals)[:3]
            self._append_rounds(first3, 6, "uniform-subset", ages)
        elif self.policy == "SHARED_UNIFORM_FULL":
            # all ordinals to H (including donor if present — caller filters)
            self._append_rounds(ordinals, 6, "shared-uniform", ages)
        else:
            raise ValueError(f"static plan not available for {self.policy}")
        self._initialized = True

    def next_intent(self, state: SearchState, reveal: Callable[[str, int], Observation]) -> Intent:
        """Adaptive policies reveal observations only when the corresponding age is reached."""
        if self.policy in ("A", "RR19", "U3", "SHARED_UNIFORM_FULL"):
            if not self._initialized:
                self.build_static_plan(state.ordered())
            if self._idx >= len(self._plan):
                return finalize_search(state)
            cid, target, reason = self._plan[self._idx]
            self._idx += 1
            return Intent("TRAIN", cid, target, reason, state.revision)

        if self.policy == "B":
            return self._next_sh(state, reveal)
        if self.policy == "D":
            return self._next_d(state, reveal, probe=True)
        if self.policy == "D_no_probe":
            return self._next_d(state, reveal, probe=False)
        if self.policy == "C":
            return self._next_orso(state, reveal)
        if self.policy == "SHARED_PPT_V1":
            return self._next_shared_ppt(state, reveal, probe=True)
        if self.policy == "SHARED_PPT_NO_PROBE_V1":
            return self._next_shared_ppt(state, reveal, probe=False)
        if self.policy in ("SHARED_THIN_3_V1", "SHARED_THIN_3_SMOKE_V1"):
            return self._next_shared_thin_3(state, reveal)
        raise ValueError(f"unknown policy {self.policy}")

    # --- Successive Halving (B) ---
    def _next_sh(self, state: SearchState, reveal: Callable[[str, int], Observation]) -> Intent:
        if not hasattr(self, "_sh"):
            self._sh = {"phase": "warm", "round": 0, "queue": [], "active": list(state.ordered()), "ages": {c: 0 for c in state.ordinals}}
        st = self._sh
        if st["queue"]:
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        ages = st["ages"]
        active = [c for c in st["active"] if not state.arms[c].closed]

        def enqueue_rounds(ids, n, reason):
            for _ in range(n):
                for cid in state.ordered(ids):
                    ages[cid] += BLOCK
                    st["queue"].append((cid, ages[cid], reason))

        if st["phase"] == "warm":
            enqueue_rounds(active, 2, "warm")
            st["phase"] = "after100"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        if st["phase"] == "after100":
            # ensure reveals at 100k
            for cid in active:
                reveal(cid, 100_000)
            ranked = rank_ids(state, active, 100_000)
            keep = ranked[:2]
            drop = ranked[2:]
            for cid in drop:
                state.arms[cid].closed = True
                state.arms[cid].close_reason = "B_eliminated"
            st["active"] = keep
            enqueue_rounds(keep, 2, "promote")
            st["phase"] = "after200"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        if st["phase"] == "after200":
            for cid in st["active"]:
                reveal(cid, 200_000)
            ranked = rank_ids(state, st["active"], 200_000)
            keep = ranked[:1]
            for cid in ranked[1:]:
                state.arms[cid].closed = True
                state.arms[cid].close_reason = "B_eliminated"
            st["active"] = keep
            enqueue_rounds(keep, 2, "finish")
            st["phase"] = "done"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        return finalize_search(state)

    # --- Protected Progressive Training (D) ---
    def _next_d(self, state: SearchState, reveal: Callable[[str, int], Observation], *, probe: bool) -> Intent:
        if not hasattr(self, "_d"):
            self._d = {
                "phase": "warm",
                "queue": [],
                "ages": {c: 0 for c in state.ordinals},
                "active": list(state.ordered()),
                "probe": probe,
            }
        st = self._d
        if st["queue"]:
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        ages = st["ages"]

        def enqueue_rounds(ids, n, reason):
            for _ in range(n):
                for cid in state.ordered(ids):
                    ages[cid] += BLOCK
                    st["queue"].append((cid, ages[cid], reason))

        if st["phase"] == "warm":
            enqueue_rounds(st["active"], 3, "warm")
            st["phase"] = "gate150"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        if st["phase"] == "gate150":
            for cid in st["active"]:
                reveal(cid, 150_000)
            ranked = rank_ids(state, st["active"], 150_000)
            i1, i2, i3, i4 = ranked
            state.arms[i4].paused = True
            state.arms[i4].close_reason = "D_paused_no_probe"
            if st["probe"]:
                state.arms[i3].probe_due = True
                state.arms[i3].paused = True
            else:
                state.arms[i3].paused = True
                state.arms[i3].close_reason = "D_no_probe_paused"
            st["leaders"] = [i1, i2]
            st["probe_id"] = i3
            enqueue_rounds([i1, i2], 1, "promote")
            st["phase"] = "after200prep"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        if st["phase"] == "after200prep":
            if st["probe"]:
                pid = st["probe_id"]
                state.arms[pid].paused = False
                ages[pid] += BLOCK
                st["queue"].append((pid, ages[pid], "protected-probe"))
                st["phase"] = "gate200"
                cid, target, reason = st["queue"].pop(0)
                return Intent("TRAIN", cid, target, reason, state.revision)
            st["phase"] = "gate200"
            # fall through
        if st["phase"] == "gate200":
            cohort = list(st["leaders"])
            if st["probe"]:
                cohort.append(st["probe_id"])
            for cid in cohort:
                reveal(cid, 200_000)
            ranked = rank_ids(state, cohort, 200_000)
            finalists = ranked[:2]
            for cid in ranked[2:]:
                state.arms[cid].paused = True
                state.arms[cid].close_reason = "D_paused_after_second_gate"
            st["finalists"] = finalists
            enqueue_rounds(finalists, 2, "finish")
            st["phase"] = "done"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        return finalize_search(state)

    # --- ORSO-inspired C ---
    def _next_orso(self, state: SearchState, reveal: Callable[[str, int], Observation]) -> Intent:
        if not hasattr(self, "_c"):
            ids = list(state.ordered())
            self._c = {
                "calls": 0,
                "n": {c: 0 for c in ids},
                "m": {c: 0.0 for c in ids},
                "d": {c: 1.0 for c in ids},
                "ages": {c: 0 for c in ids},
                "warm_queue": [(c, BLOCK, "warm") for c in ids],
                "warm_done": False,
            }
        st = self._c
        if st["warm_queue"]:
            cid, target, reason = st["warm_queue"].pop(0)
            # target absolute
            st["ages"][cid] = target
            return Intent("TRAIN", cid, target, reason, state.revision)

        # update stats for any arm that just received a look and n matches age/BLOCK
        for cid, arm in state.arms.items():
            expected_n = arm.age // BLOCK
            while st["n"][cid] < expected_n:
                t = (st["n"][cid] + 1) * BLOCK
                look = reveal(cid, t)
                st["n"][cid] += 1
                v = (look.clean + 20 - look.unsafe) / 40.0
                n = st["n"][cid]
                st["m"][cid] += (v - st["m"][cid]) / n
                st["calls"] = max(st["calls"], sum(st["n"].values()))

        if all(st["n"][c] >= 1 for c in st["n"]) and not st["warm_done"]:
            st["warm_done"] = True
            # apply double-d rule after warm
            self._orso_update_d(st)

        if sum(st["n"].values()) >= 19:
            return finalize_search(state)

        L = 19 - sum(st["n"].values())
        unfinished = [c for c in state.ordered() if st["n"][c] < 6]
        if not unfinished:
            return finalize_search(state)
        max_n = max(st["n"].values())
        if max_n < 6 and L == 6 - max_n:
            # force longest then ordinal
            unfinished.sort(key=lambda c: (-st["n"][c], state.arms[c].spec.ordinal))
            chosen = unfinished[0]
        else:
            unfinished.sort(key=lambda c: (st["d"][c] ** 2 * st["n"][c], state.arms[c].spec.ordinal))
            chosen = unfinished[0]
        st["ages"][chosen] += BLOCK
        return Intent("TRAIN", chosen, st["ages"][chosen], "balance", state.revision)

    def _orso_update_d(self, st: dict) -> None:
        hs = {}
        for c, n in st["n"].items():
            hs[c] = 0.1 * math.sqrt(math.log(40 * math.log(max(2, n))) / n)
        for i in st["n"]:
            rhs = max(st["m"][a] - hs[a] for a in st["n"])
            lhs = st["m"][i] + st["d"][i] / math.sqrt(st["n"][i]) + hs[i]
            if lhs < rhs:
                st["d"][i] = 2.0 * st["d"][i]

    # --- Shared PPT ---
    def _next_shared_ppt(self, state: SearchState, reveal: Callable[[str, int], Observation], *, probe: bool) -> Intent:
        if not hasattr(self, "_sp"):
            donor_ids = [c for c, a in state.arms.items() if a.spec.is_donor]
            recipients = [c for c in state.ordered() if not state.arms[c].spec.is_donor]
            self._sp = {
                "phase": "donor" if donor_ids else "screen50",
                "donor_ids": donor_ids,
                "recipients": recipients,
                "queue": [],
                "ages": {c: 0 for c in state.ordinals},
                "probe": probe,
            }
            # If donor already sealed / age at H, skip acquisition
            if donor_ids and all(state.arms[d].age >= H or state.donor and state.donor.mode.value == "EXISTING_FROZEN" for d in donor_ids):
                if state.donor and state.donor.mode.value == "EXISTING_FROZEN":
                    self._sp["phase"] = "screen50"
                elif donor_ids and state.arms[donor_ids[0]].age >= H:
                    self._sp["phase"] = "screen50"
        st = self._sp
        if st["queue"]:
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        ages = st["ages"]

        def enqueue_rounds(ids, n, reason):
            for _ in range(n):
                for cid in state.ordered(ids):
                    ages[cid] += BLOCK
                    st["queue"].append((cid, ages[cid], reason))

        if st["phase"] == "donor":
            # train donor to H under isolated semantics (6 blocks)
            enqueue_rounds(st["donor_ids"], 6, "donor-acquisition")
            st["phase"] = "screen50"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        if st["phase"] == "screen50":
            enqueue_rounds(st["recipients"], 1, "shared-screen-50k")
            st["phase"] = "gate50"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        if st["phase"] == "gate50":
            for cid in st["recipients"]:
                reveal(cid, 50_000)
            ranked = rank_ids(state, st["recipients"], 50_000)
            top2 = ranked[:2]
            if st["probe"]:
                probe_id = ranked[2]
                pause = ranked[3:]
                advance = top2 + [probe_id]
                st["probe_id"] = probe_id
            else:
                pause = ranked[2:]
                advance = top2
                st["probe_id"] = None
            for cid in pause:
                state.arms[cid].paused = True
                state.arms[cid].close_reason = "SHARED_PPT_paused_after_50k"
            st["advance"] = advance
            st["top2"] = top2
            # Same absolute targets / ordinal order as before; label probe block for accounting.
            for cid in state.ordered(advance):
                ages[cid] += BLOCK
                reason = (
                    "shared-protected-probe"
                    if st["probe"] and cid == st.get("probe_id")
                    else "shared-continue-100k"
                )
                st["queue"].append((cid, ages[cid], reason))
            st["phase"] = "gate100"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        if st["phase"] == "gate100":
            for cid in st["advance"]:
                reveal(cid, 100_000)
            ranked = rank_ids(state, st["advance"], 100_000)
            finalists = ranked[:2]
            for cid in ranked[2:]:
                state.arms[cid].paused = True
                state.arms[cid].close_reason = "SHARED_PPT_paused_after_100k"
            st["finalists"] = finalists
            # continue finalists 100k -> 300k = 4 blocks
            enqueue_rounds(finalists, 4, "shared-finish")
            st["phase"] = "done"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        return finalize_search(state)

    # --- Shared Thin-3 (exactly 3 recipients; at most 1 full-horizon finalist) ---
    def _next_shared_thin_3(self, state: SearchState, reveal: Callable[[str, int], Observation]) -> Intent:
        miles = POLICY_MILESTONES[self.policy]
        screen = int(miles["screen"])
        promote = int(miles["promote"])
        full = int(miles["full"])
        if not hasattr(self, "_thin3"):
            recipients = [c for c in state.ordered() if not state.arms[c].spec.is_donor]
            if len(recipients) != 3 and not (self.allow_partial_thin and 1 <= len(recipients) < 3):
                raise ValueError(f"{self.policy} requires exactly 3 non-donor candidates, got {len(recipients)}")
            self._thin3 = {
                "phase": "screen",
                "recipients": recipients,
                "queue": [],
                "ages": {c: int(state.arms[c].age) for c in state.ordinals},
            }
            state.horizon = full
        st = self._thin3
        if st["queue"]:
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        ages = st["ages"]

        if st["phase"] == "screen":
            for cid in state.ordered(st["recipients"]):
                ages[cid] = screen
                st["queue"].append((cid, ages[cid], "thin3-screen"))
            st["phase"] = "gate_screen"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        if st["phase"] == "gate_screen":
            for cid in st["recipients"]:
                reveal(cid, screen)
            ranked = rank_ids(state, st["recipients"], screen)
            top2 = ranked[:2]
            for cid in ranked[2:]:
                state.arms[cid].paused = True
                state.arms[cid].close_reason = "THIN3_paused_after_screen"
            st["top2"] = top2
            for cid in state.ordered(top2):
                ages[cid] = promote
                st["queue"].append((cid, ages[cid], "thin3-promote"))
            st["phase"] = "gate_promote"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        if st["phase"] == "gate_promote":
            for cid in st["top2"]:
                reveal(cid, promote)
            ranked = rank_ids(state, st["top2"], promote)
            eligible = []
            for cid in ranked:
                look = state.arms[cid].visible_look(promote)
                if look is not None and feasible_task_a(look.clean, look.unsafe):
                    eligible.append(cid)
            for cid in ranked:
                if cid not in eligible[:1]:
                    state.arms[cid].paused = True
                    state.arms[cid].close_reason = "THIN3_paused_after_promote"
            if not eligible:
                st["phase"] = "done"
                return Intent("ABSTAIN", None, None, "THIN3_NO_ELIGIBLE_FINALIST", state.revision)
            finalist = eligible[0]
            st["finalist"] = finalist
            ages[finalist] = full
            st["queue"].append((finalist, ages[finalist], "thin3-full"))
            st["phase"] = "done"
            cid, target, reason = st["queue"].pop(0)
            return Intent("TRAIN", cid, target, reason, state.revision)
        return finalize_search(state)


def select_next_training_block(state: SearchState, policy: str, reveal: Callable[[str, int], Observation]) -> Intent:
    if not hasattr(state, "_scheduler") or state._scheduler.policy != policy:  # noqa: SLF001
        state._scheduler = OfflineScheduler(policy)  # type: ignore[attr-defined]
    return state._scheduler.next_intent(state, reveal)  # type: ignore[attr-defined]
