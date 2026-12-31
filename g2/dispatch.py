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
        single = phase == "train50"
        self.root = Path("/mnt/d/CXG/test50-03") if single else ROOT
        self.approval = "TEST50_03" if single else "G2_ENGINEERING"
        self.prefix = "TEST50-" if single else "G2-"
        self.folder = self.root/phase
        self.tickets = self.folder/"tickets" if single else self.folder
        self.phase = phase
        check(phase in document["manifest"]["phases"])
        self.limits = document["manifest"]["phases"][phase]["limits"]
        self.grant = read(self.root/"grant.json")
        kind = "CARDX_GAZEBO_TEST50_V1" if single else "CARDX_G2_ENGINEERING_V1"
        check(self.grant["kind"] == document["manifest"]["kind"] == kind and self.grant["request_sha256"] == self.pin)
        self.startup_units = document["manifest"].get("startup_units", 0)
        check(self.startup_units == (500 if single else 0))
        if single:
            check(self.limits == dict(train_probe=50000, development=0, reconstruction=5000))
        check(self.grant["expires"] == self.grant["issued"] + 10800)
        self.deadline = time.monotonic()+self.grant["expires"]-time.time()
        self.guard()

    def guard(self):
        check(os.environ.get("CARDX_EXECUTION_SCOPE") == "reserved")
        check(self.grant["issued"] <= time.time() < self.grant["expires"] and time.monotonic() < self.deadline)
        check((PINS/(self.approval+"_APPROVED_SHA256.txt")).read_text().strip() == self.pin)
        check(self.grant == read(PINS/(self.prefix+self.pin+".consumed")) == read(self.root/"grant.json"))
        line, = (self.folder/"attempts.jsonl").read_text().splitlines()
        row = json.loads(line)
        check(row["kind"] == "reserve" and row["limits"] == self.limits and row["attempt_id"] == self.phase)
        check(row["metadata"]["pin"] == self.pin)
        return row

    def consume_startup(self, session_uid):
        check(self.phase == "train50" and re.fullmatch("[0-9a-f]{32}", session_uid))
        token = digest(dict(op="startup", uid=session_uid, units=self.startup_units))
        self.consume_dispatch(token, startup=True)
        return token

    def consume_dispatch(self, token, *, startup=False):
        check(re.fullmatch("[0-9a-f]{64}", token))
        row = self.guard()
        uid = row["progress_token"]
        check(re.fullmatch("[0-9a-f]{32}", uid))
        ticket = read(self.tickets/(token+".dispatch"))
        if startup:
            check(self.phase == "train50" and ticket["bucket"] == "reconstruction"
                  and ticket["number"] == self.startup_units)
        validate_credit(row, read(self.folder/(uid+".json")), ticket, self.phase, self.pin, token)
        # Exclusive publication precedes any tick, including an ambiguous failed exchange.
        with (self.tickets/(token+".claimed")).open("xb") as file:
            file.write(token.encode())
            file.flush()
            os.fsync(file.fileno())
