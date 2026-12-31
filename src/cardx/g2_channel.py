"""Budgeted, one-at-a-time G2 exchanges with a separately supervised session."""
from contextvars import ContextVar
from queue import Empty, Queue
from threading import Thread
import json
import os
from subprocess import TimeoutExpired

from cardx.resources import account_step, account_reset, current_attempt, require_physical_execution
from cardx.g2_sync import synchronize
from cardx.gazebo import require
from cardx.integrated.external_llm_interface import parse_json_strict

_ACTIVE = ContextVar("g2_phase", default=None)


class Session:
    """The supervisor must own a native simulator process group and enforce its own deadline."""
    offline = False

    def __init__(self, process, bucket):
        self.process = process
        self.bucket = bucket
        self.attempt = current_attempt()
        self.phase = (_ACTIVE.get() or (None, None))[1]
        self.closed = False
        self.check()

    def check(self):
        require_physical_execution("G2 simulator", bucket=self.bucket)
        if (self.closed or os.environ.get("CARDX_EXECUTION_SCOPE") != "reserved"
                or self.attempt is None or self.attempt is not (_ACTIVE.get() or (None,))[0]
                or self.attempt is not current_attempt()):
            raise PermissionError("No active G2 reservation")
        self.attempt.guard()

    def publish_dispatch(self, request, charge):
        from cardx.g2_grant import APPROVAL, ROOT, persist_once
        if self.phase == "train50":
            from cardx.train50 import APPROVAL, ROOT
        from cardx.scenarios import canonical_digest

        self.check()
        progress = self.attempt.progress
        require(progress is not None and progress.path.parent == ROOT/self.phase)
        progress.save(self.attempt)
        token = canonical_digest(request)
        folder = ROOT/self.phase
        if self.phase == "train50":
            folder = folder/"tickets"
        persist_once(folder/(token+".dispatch"), dict(
            phase=self.phase, pin=APPROVAL.read_text(encoding="ascii").strip(),
            progress_token=progress.token, bucket=charge, number=self.attempt.used[charge],
            request_sha256=token))
        return folder/(token+".claimed")

    def transaction(self, request):
        self.check()
        require(request["op"] in ("reset", "step"))
        raw = json.dumps(request, allow_nan=False, separators=(",", ":")).encode() + b"\n"
        # Charge before sending. Failed, lost and ambiguous replies are never retried.
        charge = self.bucket
        if (request["op"] == "reset" and charge == "train_probe"
                and self.phase in ("one_generation", "two_generations", "train50")):
            charge = "reconstruction"  # The engineering lifecycle allocation.
        account_step(charge)
        if request["op"] == "reset":
            account_reset("val" if self.bucket == "development" else "train")
        result = Queue(maxsize=1)

        def transfer():
            try:
                self.process.stdin.write(raw)
                self.process.stdin.flush()
                result.put(self.process.stdout.readline(1024*1024))
            except Exception as exc:
                result.put(exc)

        try:
            claimed = self.publish_dispatch(request, charge)
            Thread(target=transfer, daemon=True).start()
            for _ in range(150):
                self.check()
                try:
                    data = result.get(timeout=.2)
                    break
                except Empty:
                    continue
            else:
                raise TimeoutError("G2 transaction timeout")
            if not isinstance(data, bytes) or not data.endswith(b"\n"):
                raise ConnectionError("Incomplete G2 transaction")
            reply = synchronize(request, parse_json_strict(data.decode("utf8")))
            self.check()
            require(claimed.read_text(encoding="ascii") == claimed.stem)
            return reply
        except BaseException:
            self.close()
            raise

    def close(self):
        if not self.closed:
            self.closed = True
            try:
                self.process.stdin.close()
            except (BrokenPipeError, OSError):
                pass
            try:
                self.process.wait(timeout=10)
            except TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
