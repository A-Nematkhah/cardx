"""Prefix-only offline observation exposure for scheduler simulation."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

from cardx.h2.contracts import Observation


@dataclass
class CurveStore:
    """case -> candidate_id -> t -> Observation"""

    data: Dict[str, Dict[str, Dict[int, Observation]]]

    def get(self, case: str, candidate_id: str, t: int) -> Observation:
        try:
            return self.data[case][candidate_id][int(t)]
        except KeyError as exc:
            raise KeyError(f"missing observation case={case} id={candidate_id} t={t}") from exc


def load_a3(path: Path) -> CurveStore:
    data: Dict[str, Dict[str, Dict[int, Observation]]] = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            case = row["case"]
            cid = row["id"]
            if not row.get("t_k"):
                continue
            t = int(row["t_k"]) * 1000
            event = (row.get("event") or "ok").strip()
            clean_raw = (row.get("clean20") or "").strip()
            unsafe_raw = (row.get("unsafe20") or "").strip()
            # Missing/censored looks may omit counts; keep sentinel negatives so ranking rejects them.
            clean = int(clean_raw) if clean_raw else -1
            unsafe = int(unsafe_raw) if unsafe_raw else 99
            obs = Observation(
                candidate_id=cid,
                t=t,
                clean=clean,
                unsafe=unsafe,
                seconds_train=float(row.get("seconds_train") or 0.0),
                event=event or "ok",
            )
            data.setdefault(case, {}).setdefault(cid, {})[t] = obs
    return CurveStore(data)


class PrefixReplayer:
    """Expose only observations whose fidelity has been authorized by TRAIN."""

    def __init__(self, store: CurveStore, case: str):
        self.store = store
        self.case = case
        self._authorized: Dict[str, int] = {}
        self._visible: Dict[Tuple[str, int], Observation] = {}
        self.closed = False
        self.auditor_unlocked = False

    def authorize(self, candidate_id: str, target: int) -> Observation:
        if self.closed and not self.auditor_unlocked:
            raise PermissionError("replayer closed; auditor locked")
        prev = self._authorized.get(candidate_id, 0)
        if int(target) < prev:
            raise ValueError("target regresses authorized age")
        if int(target) == prev and (candidate_id, target) in self._visible:
            return self._visible[(candidate_id, target)]
        obs = self.store.get(self.case, candidate_id, int(target))
        if obs.event not in ("ok",):
            # still record visibility of failure events for incomplete handling
            pass
        self._authorized[candidate_id] = int(target)
        self._visible[(candidate_id, int(target))] = obs
        return obs

    def reveal_if_authorized(self, candidate_id: str, t: int) -> Observation:
        if int(t) > self._authorized.get(candidate_id, 0):
            raise PermissionError(f"future leakage blocked for {candidate_id}@{t}")
        key = (candidate_id, int(t))
        if key not in self._visible:
            # authorize exact look if age already reached (e.g. after multi-block)
            if self._authorized.get(candidate_id, 0) >= int(t):
                obs = self.store.get(self.case, candidate_id, int(t))
                self._visible[key] = obs
                return obs
            raise PermissionError(f"observation not visible {candidate_id}@{t}")
        return self._visible[key]

    def close_for_audit(self) -> None:
        self.closed = True

    def unlock_auditor(self) -> None:
        if not self.closed:
            raise PermissionError("close search before auditor unlock")
        self.auditor_unlocked = True

    def future_suffix_tamper_check(self, candidate_id: str, t: int, new_clean: int) -> None:
        """Test helper: mutating unseen future must not change prior decisions."""
        if int(t) <= self._authorized.get(candidate_id, 0):
            raise ValueError("cannot tamper already authorized observation in this helper")
        # mutate underlying store only beyond frontier
        self.store.data[self.case][candidate_id][int(t)] = Observation(
            candidate_id=candidate_id,
            t=int(t),
            clean=int(new_clean),
            unsafe=self.store.data[self.case][candidate_id][int(t)].unsafe,
            seconds_train=0.0,
            event="ok",
        )
