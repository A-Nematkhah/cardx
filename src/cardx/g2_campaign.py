"""One-owner six-phase G2 coordinator. Offline fixtures cannot issue or consume grants."""
import argparse
from contextlib import contextmanager
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Event, Thread
import time
from uuid import uuid4


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def atomic(path, row):
    tmp = path.with_suffix("." + uuid4().hex + ".tmp")
    with tmp.open("x", encoding="utf8") as f:
        json.dump(row, f, allow_nan=False, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def identity():
    if os.name == "nt":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        clocks = [ctypes.c_ulonglong() for _ in range(4)]
        require(kernel.GetProcessTimes(ctypes.c_void_p(-1), *(ctypes.byref(x) for x in clocks)),
                "Missing process creation time")
        created = clocks[0].value
    else:
        created = int(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19])
    return dict(pid=os.getpid(), creation=created, nonce=os.environ.get("CARDX_LAUNCH_ID") or uuid4().hex, executable=sys.executable)


def launch(argv, folder):
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / (uuid4().hex+".log")
    flags = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS) if os.name == "nt" else 0
    with log.open("xb") as out:
        proc = subprocess.Popen([sys.executable, "-B", "-u", "-m", "cardx.g2_campaign", *argv],
                                stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                close_fds=True, creationflags=flags, start_new_session=os.name != "nt",
                                env=dict(os.environ, CARDX_LAUNCH_ID=log.stem))
    print(json.dumps(dict(wrapper_pid=proc.pid, nonce=log.stem, log=str(log), state="spawned")))
    return proc


def audit(root, pin, fixture):
    """Only a reconciled, contiguous prefix is resumable. Never reopen uncertain work."""
    from cardx import g2_grant as g
    done = []
    charges = {}
    updates = 0
    for index, phase in enumerate(g.PHASES):
        path = root/phase
        if not path.exists():
            continue
        require(index == len(done) and (path/"attempts.jsonl").is_file(), "Incomplete phase sequence")
        snap = g.ledger(path, phase, pin).snapshot()
        require(not snap["unknown_reserved"] and set(snap["settlements"]) == {phase}, "Ambiguous attempt")
        row = snap["settlements"][phase]
        receipt = path/"receipt.json"
        require(row["status"] == "complete" and row.get("receipt_sha256") == g.file_sha256(receipt),
                "Failed or altered phase")
        result = g.load_json_strict(receipt)
        require(result["pin"] == pin and result["phase"] == phase and result["offline"] is fixture
                and result["passed"] is True and snap["metadata"][phase] == dict(purpose=phase, pin=pin)
                and result["used"] == snap["attempted"] == snap["committed"]
                and result["updates"] == row["updates_started"] == row["updates_completed"]
                and 0 <= result["updates"] <= g.PHASES[phase][-1], "Phase accounting mismatch")
        require(set(result["artifacts"]) == {f.name for f in path.glob("*.ckpt")}, "Checkpoint roster")
        if not fixture:
            dispatches = {f.stem for f in path.glob("*.dispatch")}
            require(dispatches == {f.stem for f in path.glob("*.claimed")} and
                    len(dispatches) == sum(snap["attempted"].values()), "Incomplete dispatch evidence")
            for token in dispatches:
                request = g.load_json_strict(path/(token+".dispatch"))
                require(request["phase"] == phase and request["pin"] == pin and
                        request["request_sha256"] == token and
                        (path/(token+".claimed")).read_text(encoding="ascii") == token,
                        "Altered dispatch claim")
        for name, sha in result["artifacts"].items():
            require(Path(name).name == name and g.file_sha256(path/name) == sha, "Artifact changed")
        charges[phase] = snap["attempted"]
        updates += result["updates"]
        done.append(phase)
    count = sum(sum(x.values()) for x in charges.values())
    require(count <= 20000 and updates <= 4050, "Cumulative limit exceeded")
    return dict(completed=done, buckets=charges, interactions=count, updates=updates)


@contextmanager
def offline_phase(root, phase, pin):
    from cardx import g2_grant as g
    folder = root/phase
    folder.mkdir()
    journal = g.ledger(folder, phase, pin)
    with journal.reserve(phase, maxima=journal.limits, metadata=dict(purpose=phase, pin=pin),
                         durable_progress=True, update_limit=g.PHASES[phase][-1] or None) as attempt:
        yield attempt
        attempt.receipt_sha256 = g.file_sha256(folder/"receipt.json")


def run_phases(root, pin, fixture, guard, notify, stop_after=None):
    from cardx import g2_grant as g
    from cardx.g2_steps import execute
    state = audit(root, pin, fixture)
    checkpoint = root/"checkpoint.json"
    if checkpoint.exists():
        old = g.load_json_strict(checkpoint)
        n = len(old["completed"])
        require(old["pin"] == pin and old["completed"] == state["completed"][:n]
                and old["interactions"] == sum(sum(v.values()) for v in old["buckets"].values())
                and old["updates"] == sum(g.load_json_strict(root/p/"receipt.json")["updates"]
                                          for p in old["completed"])
                and old["buckets"] == {p: state["buckets"][p] for p in old["completed"]},
                "Checkpoint disagrees with journal")
    atomic(checkpoint, dict(state, pin=pin))
    for phase in list(g.PHASES)[len(state["completed"]):]:
        guard()
        if (root/"STOP").exists():
            return "STOPPED"
        notify("RUNNING", phase)
        ctx = offline_phase(root, phase, pin) if fixture else g.reservation(phase)
        with ctx as attempt:
            folder = root/phase
            result = execute(phase, folder, attempt, fixture)
            guard()
            attempt.guard()
            require(result and sum(attempt.used.values()) > 0 and
                    attempt.update_iterations_started == attempt.update_iterations_completed
                    <= g.PHASES[phase][-1], "Incomplete phase")
            artifacts = {f.name: g.file_sha256(f) for f in folder.glob("*.ckpt")}
            receipt = dict(phase=phase, pin=pin, offline=fixture, passed=True, result=result,
                           used=attempt.used, updates=attempt.update_iterations_started, artifacts=artifacts)
            g.persist_once(folder/"receipt.json", receipt)
            attempt.mark_committed(**attempt.used)
        state = audit(root, pin, fixture)
        atomic(checkpoint, dict(state, pin=pin))
        notify("SETTLED", phase)
        if fixture and stop_after == phase:
            return "STOPPED"
    guard()
    return "COMPLETE"


def supervise(args, folder):
    from cardx import g2_grant as g
    from cardx.transitions import writer_lock
    fixture = args.fixture is not None
    scope = "offline" if fixture else "reserved"
    require(os.environ.get("CARDX_EXECUTION_SCOPE") == scope, "Execution scope mismatch")
    with writer_lock(folder):
        who = identity()
        atomic(folder/"status.json", dict(who, status="ADMITTING", offline=fixture, epoch=time.time()))
        try:
            admitted(args, folder, fixture, who, g)
        except BaseException:
            current = g.load_json_strict(folder/"status.json")
            if current.get("status") == "ADMITTING":
                atomic(folder/"status.json", dict(who, status="ADMISSION_FAILED", offline=fixture, epoch=time.time()))
            raise


def admitted(args, folder, fixture, who, g):
    if fixture:
        root = folder/"fixture"
        pin = g.canonical_digest(dict(offline=True, protocol=g.protocol(), source=g.file_sha256(Path(__file__))))
        if args.resume:
            require((root/"checkpoint.json").is_file(), "Missing offline checkpoint")
            expires = g.load_json_strict(root/"fixture.json")["expires"]
        else:
            root.mkdir()
            expires = time.time()+300
            g.persist_once(root/"fixture.json", dict(expires=expires, offline=True))
    else:
        root = g.ROOT
        doc = g.load_json_strict(args.request)
        pin = g.canonical_digest(doc)
        require(g.APPROVAL.is_file(), "Missing independent approval")
        require(doc["kind"] == "REQUEST_ONLY_NOT_AUTHORIZATION" and doc["manifest"] == g.protocol(),
                "Unexpected request or changed protocol")
        require(pin == g.APPROVAL.read_text(encoding="ascii").strip(), "Independent pin mismatch")
        if args.resume:
            grant = g.load_json_strict(root/"grant.json")
            g.check_clock(grant, pin, time.time())
            require(grant == g.load_json_strict(g.APPROVAL.with_name("G2-"+pin+".consumed")),
                    "Grant claim mismatch")
            g.validate(doc, pin, g.request(g.environment()), grant["issued"], time.time())
        else:
            require(not root.exists() and not list(g.APPROVAL.parent.glob("G2-*.consumed")),
                    "Existing or consumed grant")
            require(not (folder/"STOP").exists(), "Stopped before grant")
            grant = g.issue(args.request)
        expires = grant["expires"]
    deadline = time.monotonic()+expires-time.time()
    state = dict(**who, pin=pin, offline=fixture, expires=expires, status="STARTED", phase=None)
    stop = Event()

    def guard():
        require(time.monotonic() < deadline and time.time() < expires, "Campaign deadline reached")
        if not fixture:
            g.check_clock(grant, pin, time.time())
            require(g.APPROVAL.read_text(encoding="ascii").strip() == pin, "Approval changed")

    def notify(status, phase=None):
        state.update(status=status, phase=phase)
        print(json.dumps(dict(state, epoch=time.time())), flush=True)
        atomic(folder/"status.json", state)

    def heartbeat():
        while not stop.is_set():
            try:
                guard()
                atomic(folder/"heartbeat.json", dict(state, epoch=time.time()))
            except BaseException:
                try:
                    notify("GUARD_STOP", state["phase"])
                finally:
                    os._exit(75)
            stop.wait(.5)

    notify("STARTED")
    beat = Thread(target=heartbeat, daemon=True)
    beat.start()
    try:
        guard()
        status = run_phases(root, pin, fixture, guard, notify, args.stop_after)
        notify(status)
    except BaseException:
        if state["phase"]:
            phase = state["phase"]
            if (root/phase/"attempts.jsonl").is_file():
                snap = g.ledger(root/phase, phase, pin).snapshot()
                atomic(folder/"last_failure.json", dict(phase=phase, pin=pin, attempted=snap["attempted"],
                                                       unknown=snap["unknown_reserved"], nonce=who["nonce"]))
        notify("FAILED", state["phase"])
        raise
    finally:
        stop.set()
        beat.join()
        atomic(folder/"heartbeat.json", dict(state, epoch=time.time()))


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture", type=Path)
    mode.add_argument("--request", type=Path)
    parser.add_argument("--detach", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--stop-after")
    args = parser.parse_args()
    if args.stop_after and not args.fixture:
        parser.error("Fixture interruption only")
    folder = args.fixture.resolve() if args.fixture else Path("D:/CXG/g2-supervisor")
    if args.fixture and (folder == Path("D:/CXG") or Path("D:/CXG") in folder.parents):
        parser.error("Offline fixtures cannot use the physical root")
    folder.mkdir(exist_ok=True, parents=True)
    if args.detach:
        launch([x for x in sys.argv[1:] if x != "--detach"], folder)
    else:
        supervise(args, folder)


if __name__ == "__main__":
    main()
