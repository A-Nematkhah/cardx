"""Durable per-attempt admission and cumulative simulator caps."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import shutil
from time import perf_counter, process_time, time
from uuid import UUID, uuid4

from cardx.files import atomic_write_bytes, track_publication
from cardx.transitions import read_json, write_json, writer_lock


BUCKETS = ("train_probe", "development", "reconstruction")
_ATTEMPT = ContextVar("cardx_resource_attempt", default=None)


class BudgetExceeded(RuntimeError):
    pass


def _counts(values):
    if set(values) - set(BUCKETS) or any(type(v) is not int or v < 0 for v in values.values()):
        raise ValueError("Invalid simulator budget")
    return {key: values.get(key, 0) for key in BUCKETS}


def _disk_bytes(path):
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def memory_bytes():
    """Return Windows available physical memory and current/peak process working sets."""
    if os.name != "nt":
        return None, None, None
    import ctypes

    class Memory(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong) for name in
            ("physical", "available", "page", "available_page", "virtual", "available_virtual", "extended")]

    class Process(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
            (name, ctypes.c_size_t) for name in
            ("peak", "working", "peak_paged", "paged", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]

    memory, process = Memory(ctypes.sizeof(Memory)), Process(ctypes.sizeof(Process))
    ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise OSError("Unable to measure available memory")
    handle = ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess())
    if not ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(process), ctypes.sizeof(process)):
        raise OSError("Unable to measure process working set")
    return memory.available, process.working, process.peak


@dataclass
class Attempt:
    reserved: dict
    scratch: Path | None
    used: dict = field(default_factory=lambda: _counts({}))
    committed: dict = field(default_factory=lambda: _counts({}))
    reset_calls: int = 0
    update_iterations_started: int = 0
    update_iterations_completed: int = 0
    checkpoint_seconds: float = 0.0
    restore_seconds: float = 0.0
    simulator_seconds: float = 0.0
    replay_array_bytes: int = 0
    publication_retries: int = 0
    publication_retry_seconds: float = 0.0
    runtime_guard: object = None
    progress: object = None
    receipt_sha256: str | None = None

    def begin_updates(self, count):
        if type(count) is not int or count < 1:
            raise ValueError("Invalid gradient count")
        if self.progress:
            self.progress.grant(self, "updates", self.update_iterations_started + count)
        self.update_iterations_started += count

    def guard(self):
        if self.runtime_guard is not None:
            self.runtime_guard()
            return
        if self.scratch is None:
            return
        available, working, _ = memory_bytes()
        if available is not None and (available < 2 << 30 or working >= 8 << 30):
            raise BudgetExceeded("Host memory guard")
        if shutil.disk_usage(self.scratch).free < 10 << 30 or _disk_bytes(self.scratch) >= 1 << 30:
            raise BudgetExceeded("Host disk guard")

    def mark_committed(self, **buckets):
        for key, value in _counts(buckets).items():
            if self.committed[key] + value > self.used[key]:
                raise ValueError("Cannot commit work outside the current attempt")
            self.committed[key] += value
        if self.progress:
            self.progress.save(self)


class _Progress:
    """Grant before use. A killed writer forfeits the unused part of each grant."""

    def __init__(self, path, key, token, startup_wall):
        self.path = path
        self.key = key
        self.token = token
        self.start = time() - startup_wall
        self.upper = {**_counts({}), "updates": 0}

    def grant(self, attempt, key, needed):
        if needed <= self.upper[key]:
            return
        limit = (getattr(self, "update_limit", attempt.reserved["train_probe"]) if key == "updates"
                 else attempt.reserved[key])
        if needed > limit:
            raise BudgetExceeded(f"Reservation exhausted for {key}")
        proposed = dict(self.upper)
        proposed[key] = min(limit, needed + 31)
        self.save(attempt, proposed)
        self.upper = proposed

    def save(self, attempt, proposed=None):
        write_json(self.path, {
            "attempt_id": self.key, "token": self.token, "start": self.start,
            "upper": proposed or self.upper, "used": attempt.used,
            "committed": attempt.committed, "updates_completed": attempt.update_iterations_completed,
        })


class BudgetJournal:
    """A killed process leaves its reservation charged. Successful settlement releases unused work."""

    def __init__(self, root, limits, *, create=True, sealed_authorization=None):
        self.root = Path(root)
        if create:
            self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "attempts.jsonl"
        self.limits = _counts(limits)
        self.reopening = not create or self.path.exists()
        self._sealed_authorization = dict(sealed_authorization) if sealed_authorization else None
        if self._sealed_authorization is not None:
            from cardx.auth_seal import assert_limits_unchanged, assert_journal_reserve_limits_match, verify_authorization_digest

            verify_authorization_digest(self._sealed_authorization)
            sealed_limits = _counts(self._sealed_authorization.get("interaction_limits") or {})
            assert_limits_unchanged(sealed_limits, self.limits)
            # With a sealed authorization, historical reserve ceilings must match exactly.
            if self.path.is_file() and self.path.stat().st_size:
                assert_journal_reserve_limits_match(self.path, self.limits)

    def refuse_budget_extension(self, *_args, **_kwargs):
        """Budget extension of a sealed running journal is unsupported."""
        from cardx.auth_seal import refuse_budget_extension

        refuse_budget_extension()

    def reconcile_interrupted(self, key):
        """Explicit offline settlement only. Never infer usage from a checkpoint."""
        with writer_lock(self.root):
            state = self.snapshot()
            maximum = state["unknown_reserved"].get(key)
            if maximum is None:
                raise ValueError("No outstanding reservation")
            rows = [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines()]
            reserve = next(row for row in rows if row["attempt_id"] == key)
            token = reserve.get("progress_token")
            if not token or UUID(token).hex != token:
                raise ValueError("No durable progress contract")
            progress = read_json(self.root / (token + ".json"))
            if progress["attempt_id"] != key or progress["token"] != token:
                raise ValueError("Progress identity mismatch")
            ceiling = dict(progress["upper"])
            updates = ceiling.pop("updates")
            lower, committed = progress["used"], progress["committed"]
            for values in (lower, committed, ceiling):
                if set(values) != set(BUCKETS) or _counts(values) != values:
                    raise ValueError("Incomplete progress")
            if any(not committed[k] <= lower[k] <= ceiling[k] <= maximum[k] for k in BUCKETS):
                raise ValueError("Progress outside reservation")
            completed = progress["updates_completed"]
            elapsed = time() - progress["start"]
            if (type(updates) is not int or type(completed) is not int
                    or not 0 <= completed <= updates <= reserve.get("update_limit", maximum["train_probe"]) or elapsed < 0):
                raise ValueError("Invalid interrupted progress")
            charged = {k: maximum[k] if k in reserve.get("charge_full", ()) else ceiling[k] for k in BUCKETS}
            self._append({
                "kind": "settle", "attempt_id": key, "status": "interrupted_upper_bound",
                "used": charged, "measured_lower": lower, "committed": committed,
                "physical_upper": ceiling,
                "updates_upper": updates, "updates_completed_lower": completed,
                "wall_seconds": elapsed, "wall_basis": "includes downtime", "cpu_seconds": None,
            })
            return self.snapshot()

    def _append(self, event):
        # Small per-attempt journal. Preserve every byte of the existing prefix.
        prefix = self.path.read_bytes() if self.path.is_file() else b""
        row = json.dumps(event, allow_nan=False, sort_keys=True) + "\n"
        atomic_write_bytes(self.path, prefix + row.encode("utf-8"))

    def snapshot(self):
        reserved, settled, progress_tokens, metadata, full_charge = {}, {}, {}, {}, {}
        if self.reopening and (not self.path.is_file() or not self.path.stat().st_size):
            raise ValueError("Missing or empty resume journal")
        if self.path.is_file():
            data = self.path.read_text(encoding="utf-8")
            if not data.endswith("\n"):
                raise ValueError("Incomplete journal write")
            for line in data.splitlines():
                event = json.loads(line)
                key = event["attempt_id"]
                if event["kind"] == "reserve":
                    if key in reserved or event["limits"] != self.limits:
                        raise ValueError("Attempt journal identity or limits differ")
                    reserved[key] = _counts(event["reserved"])
                    metadata[key] = event.get("metadata") or {}
                    full_charge[key] = event.get("charge_full", ())
                    if set(full_charge[key]) - set(BUCKETS):
                        raise ValueError("Invalid fully charged buckets")
                    if "progress_token" in event:
                        progress_tokens[key] = event["progress_token"]
                else:
                    if event["kind"] != "settle" or key not in reserved or key in settled:
                        raise ValueError("Invalid attempt journal sequence")
                    if any(set(event[field]) != set(BUCKETS) for field in ("used", "committed")):
                        raise ValueError("Incomplete attempt settlement")
                    _counts(event["committed"])
                    for bucket, count in _counts(event["used"]).items():
                        if not 0 <= event["committed"][bucket] <= count <= reserved[key][bucket]:
                            raise ValueError("Invalid attempt settlement")
                    if key in progress_tokens:
                        token = progress_tokens[key]
                        if UUID(token).hex != token:
                            raise ValueError("Invalid progress token")
                        saved = read_json(self.root / (token + ".json"))
                        if saved["token"] != token or saved["attempt_id"] != key:
                            raise ValueError("Progress identity mismatch")
                        if event["status"] == "interrupted_upper_bound":
                            physical = {k: saved["upper"][k] for k in BUCKETS}
                            if event["updates_upper"] != saved["upper"]["updates"]:
                                raise ValueError("Interrupted update charge changed")
                        else:
                            physical = saved["used"]
                            if event["updates_completed"] != saved["updates_completed"]:
                                raise ValueError("Update charge changed")
                        charged = {k: reserved[key][k] if k in full_charge[key] else physical[k] for k in BUCKETS}
                        physical_field = "physical_upper" if event["status"] == "interrupted_upper_bound" else "physical"
                        if (event["used"] != charged or event["committed"] != saved["committed"]
                                or event.get(physical_field, physical) != physical):
                            raise ValueError("Settlement differs from durable progress")
                    settled[key] = event
        unknown = {k: v for k, v in reserved.items() if k not in settled}
        totals = {key: sum(event["used"][key] for event in settled.values()) for key in BUCKETS}
        committed = {key: sum(event["committed"][key] for event in settled.values()) for key in BUCKETS}
        remaining = {key: self.limits[key] - totals[key] - sum(v[key] for v in unknown.values()) for key in BUCKETS}
        if min(remaining.values()) < 0:
            raise ValueError("Attempt journal exceeds authorization")
        by_purpose = {}
        for key, row in settled.items():
            group = by_purpose.setdefault(metadata[key].get("purpose", "unspecified"), _counts({}))
            for bucket in BUCKETS:
                group[bucket] += row["used"][bucket]
        failed = [row for row in settled.values() if row["status"] != "complete"]
        return {"charged_by_purpose": by_purpose,
                "failed_subset": {k: sum(row["used"][k] for row in failed) for k in BUCKETS},
                "uncommitted_upper": {k: totals[k] - committed[k] for k in BUCKETS},
                "attempted": totals, "committed": committed, "unknown_reserved": unknown, "remaining": remaining,
                "reservations": reserved, "metadata": metadata,
                "settlements": settled, "wall_seconds": sum(row["wall_seconds"] for row in settled.values())}

    @contextmanager
    def reserve(self, attempt_id, *, maxima, metadata, scratch=None, runtime_guard=None,
                startup_wall=0.0, startup_cpu=0.0, durable_progress=False, charge_full=(), update_limit=None):
        if _ATTEMPT.get() is not None:
            raise RuntimeError("Nested simulator reservations are unsupported")
        maxima = _counts(maxima)
        if set(charge_full) - set(BUCKETS) or (charge_full and not durable_progress):
            raise ValueError("Full reservation charging requires valid buckets and durable progress")
        if not isinstance(metadata, dict) or not isinstance(metadata.get("purpose", ""), str):
            raise ValueError("Invalid attempt metadata")
        with writer_lock(self.root):
            state = self.snapshot()
            if attempt_id in state["settlements"] or attempt_id in state["unknown_reserved"]:
                raise ValueError("Attempt already reserved")
            if any(maxima[key] > state["remaining"][key] for key in BUCKETS):
                raise BudgetExceeded("Request exceeds remaining simulator budget")
            attempt = Attempt(maxima, Path(scratch) if scratch is not None else None,
                              runtime_guard=runtime_guard)
            extra = {}
            if charge_full:
                extra["charge_full"] = sorted(set(charge_full))
            if durable_progress:
                uid = uuid4().hex
                extra["progress_token"] = uid
                attempt.progress = _Progress(self.root / (uid + ".json"), attempt_id, uid, startup_wall)
                if update_limit is not None:
                    auth = self._sealed_authorization or {}
                    if (auth.get("replay_mode") != "LARES_POPULATION_V1" or type(update_limit) is not int
                            or not 0 < update_limit <= auth.get("attempted_gradient_update_ceiling", 0)):
                        raise BudgetExceeded("Invalid population update reservation")
                    extra["update_limit"] = attempt.progress.update_limit = update_limit
                attempt.progress.save(attempt)
            self._append({**extra, "kind": "reserve", "attempt_id": attempt_id, "reserved": maxima,
                          "limits": self.limits, "metadata": metadata})
            self.reopening = True
            token = _ATTEMPT.set(attempt)
            wall, cpu = perf_counter(), process_time()
            status = "complete"
            failure = None
            try:
                with track_publication(attempt):
                    attempt.guard()
                    yield attempt
            except BaseException as error:
                status = type(error).__name__
                failure = str(error)
                raise
            finally:
                _ATTEMPT.reset(token)
                if attempt.progress:
                    attempt.progress.save(attempt)
                try:
                    _, _, peak = memory_bytes()
                    end_bytes = _disk_bytes(attempt.scratch) if attempt.scratch else None
                except OSError:
                    peak, end_bytes = None, None
                runtime_measurements = getattr(runtime_guard, "receipt", None)
                charged = {k: maxima[k] if k in charge_full else attempt.used[k] for k in BUCKETS}
                self._append({
                    "kind": "settle", "attempt_id": attempt_id, "status": status,
                    "used": charged, "committed": attempt.committed,
                    **({"physical": attempt.used} if charge_full else {}),
                    **({"receipt_sha256": attempt.receipt_sha256, "completed_epoch_seconds": time()}
                       if attempt.receipt_sha256 and status == "complete" else {}),
                    "reset_calls": attempt.reset_calls, "updates_started": attempt.update_iterations_started,
                    "updates_completed": attempt.update_iterations_completed, "checkpoint_seconds": attempt.checkpoint_seconds,
                    "restore_seconds": attempt.restore_seconds, "simulator_seconds": attempt.simulator_seconds,
                    "replay_array_bytes": attempt.replay_array_bytes,
                    "wall_seconds": startup_wall + perf_counter() - wall,
                    "cpu_seconds": startup_cpu + process_time() - cpu, "peak_working_set_bytes": peak,
                    "scratch_bytes_at_end": end_bytes,
                    "publication_retries": attempt.publication_retries,
                    "publication_retry_seconds_subset_of_wall": attempt.publication_retry_seconds,
                    **({"failure": failure} if failure is not None else {}),
                    **({"runtime_measurements": runtime_measurements()} if runtime_measurements else {}),
                })


def require_physical_execution(operation, *, reservation_required=True, bucket=None):
    """Enforce the execution scope at runtime, including in child processes."""
    scope = os.environ.get("CARDX_EXECUTION_SCOPE", "legacy")
    if scope == "offline":
        raise PermissionError(f"Offline authorization denies physical {operation}")
    if scope == "reserved":
        attempt = current_attempt()
        if reservation_required and (attempt is None or (bucket and attempt.reserved[bucket] <= 0)):
            raise PermissionError(f"Physical {operation} requires an active resource reservation")
    elif scope != "legacy":
        raise PermissionError(f"Unknown CARD-X execution scope: {scope}")


def current_attempt():
    return _ATTEMPT.get()


class AuthorizationLedger:
    """Durable attempt seals that survive deletion of experiment output trees.

    A fresh authorization may open once. Subsequent fresh admission under the same
    authorization digest or attempt key is denied even if the run directory was wiped.
    """

    def __init__(self, path):
        self.path = Path(path)

    def _rows(self):
        if not self.path.is_file():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def entries(self):
        return tuple(self._rows())

    def find(self, *, authorization_sha256=None, attempt_key=None):
        rows = self._rows()
        matches = []
        for row in rows:
            if authorization_sha256 is not None and row.get("authorization_sha256") == authorization_sha256:
                matches.append(row)
            elif attempt_key is not None and row.get("attempt_key") == attempt_key:
                matches.append(row)
        return matches

    def require_unused(self, *, authorization_sha256, attempt_key):
        if self.find(authorization_sha256=authorization_sha256) or self.find(attempt_key=attempt_key):
            raise PermissionError("Authorization or attempt already sealed; fresh admission denied")

    def seal_open(self, *, authorization_sha256, attempt_key, interactions, metadata=None):
        """Atomically seal a fresh authorization. Fail-closed if already present."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with writer_lock(self.path.parent):
            self.require_unused(authorization_sha256=authorization_sha256, attempt_key=attempt_key)
            event = {
                "kind": "open",
                "authorization_sha256": authorization_sha256,
                "attempt_key": attempt_key,
                "interactions": _counts(interactions),
                "metadata": metadata or {},
            }
            with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(event, allow_nan=False, sort_keys=True) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            return event


def account_step(bucket):
    attempt = current_attempt()
    if attempt is not None:
        if bucket not in BUCKETS:
            raise BudgetExceeded("Simulator role is not authorized by this budget")
        if attempt.used[bucket] >= attempt.reserved[bucket]:
            raise BudgetExceeded(f"Simulator reservation exhausted: {bucket}")
        if sum(attempt.used.values()) % 32 == 0:
            attempt.guard()
        if attempt.progress:
            attempt.progress.grant(attempt, bucket, attempt.used[bucket] + 1)
        attempt.used[bucket] += 1


def account_reset(phase):
    attempt = current_attempt()
    if attempt is not None:
        if phase not in {"train", "val"}:
            raise BudgetExceeded("Simulator reset role is not authorized by this budget")
        attempt.reset_calls += 1
