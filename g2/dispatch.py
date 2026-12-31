"""Read the Windows G2 reservation on DrvFS. Never create a grant."""
import json
import os
from pathlib import Path
import re
import time

from driver import check, digest

ROOT = Path("/mnt/d/CXG/eng01")
PINS = Path(__file__).resolve().parents[1]/"research/architecture_a"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def validate_credit(row, progress, dispatch, phase, pin, token):
    check(row["kind"] == "reserve" and row["metadata"] == {"purpose": phase, "pin": pin})
    check(phase == progress["attempt_id"] == row["attempt_id"] == dispatch["phase"])
    check(row["progress_token"] == progress["token"] == dispatch["progress_token"])
    check(token == dispatch["request_sha256"] and dispatch["pin"] == pin)
    role = dispatch["bucket"]
    check(role in ("train_probe", "development", "reconstruction"))
    n = dispatch["number"]
    check(type(n) is int and 0 < n == progress["used"][role] <= progress["upper"][role]
          <= row["reserved"][role] <= row["limits"][role])


class Dispatch:
    def __init__(self, document, phase):
        self.pin = digest(document)
        self.folder = ROOT/phase
        self.phase = phase
        check(phase in document["manifest"]["phases"])
        self.limits = document["manifest"]["phases"][phase]["limits"]
        self.grant = read(ROOT/"grant.json")
        check(self.grant["kind"] == "CARDX_G2_ENGINEERING_V1" and self.grant["request_sha256"] == self.pin)
        check(self.grant["expires"] == self.grant["issued"] + 10800)
        self.deadline = time.monotonic()+self.grant["expires"]-time.time()
        self.guard()

    def guard(self):
        check(os.environ.get("CARDX_EXECUTION_SCOPE") == "reserved")
        check(self.grant["issued"] <= time.time() < self.grant["expires"] and time.monotonic() < self.deadline)
        check((PINS/"G2_ENGINEERING_APPROVED_SHA256.txt").read_text().strip() == self.pin)
        check(self.grant == read(PINS/("G2-"+self.pin+".consumed")) == read(ROOT/"grant.json"))
        line, = (self.folder/"attempts.jsonl").read_text().splitlines()
        row = json.loads(line)
        check(row["kind"] == "reserve" and row["limits"] == self.limits and row["attempt_id"] == self.phase)
        check(row["metadata"]["pin"] == self.pin)
        return row

    def consume_dispatch(self, token):
        check(re.fullmatch("[0-9a-f]{64}", token))
        row = self.guard()
        uid = row["progress_token"]
        check(re.fullmatch("[0-9a-f]{32}", uid))
        validate_credit(row, read(self.folder/(uid+".json")), read(self.folder/(token+".dispatch")),
                        self.phase, self.pin, token)
        # Exclusive publication precedes any tick, including an ambiguous failed exchange.
        with (self.folder/(token+".claimed")).open("xb") as file:
            file.write(token.encode())
            file.flush()
            os.fsync(file.fileno())
