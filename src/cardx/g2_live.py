"""Launch one grant-bound WSL endpoint and record the paired Windows RAM trace."""
from contextlib import contextmanager
from queue import Queue, Empty
import json
import os
from subprocess import PIPE, Popen
from threading import Thread
from uuid import uuid4

from cardx.g2_channel import Session, _ACTIVE
from cardx.g2_grant import ROOT, REPO, blockers, capacity, persist_once
from cardx.g2_memory import HostWindow
from cardx.resources import BudgetExceeded
from cardx.scenarios import canonical_digest


def wait_ready(process, session, probe, window):
    replies = Queue(1)
    Thread(target=lambda: replies.put(process.stdout.readline(128)), daemon=True).start()
    for _ in range(800):
        session.check()
        if window.report()["minimum"] < session.minimum_ram:
            raise BudgetExceeded("Host floor reached during launch")
        try:
            if replies.get(timeout=.2) != b"G2_READY\n":
                raise ConnectionError("No supervised G2 endpoint")
            result = capacity(probe, live=window.report(), ram_floor=session.minimum_ram)
            if blockers(probe, result, active=True):
                raise BudgetExceeded("Insufficient capacity after startup")
            return result
        except Empty:
            continue
    raise TimeoutError("G2 startup did not settle")


@contextmanager
def live_environment(profile, reward, bucket, seed):
    from cardx.backends import make_environment
    from cardx.g2_evidence import EvidenceBridge

    state = _ACTIVE.get()
    if not state or len(state) != 4:
        raise PermissionError("Missing G2 reservation")
    attempt, phase, document, probe = state
    session = Session(None, bucket)
    session.minimum_ram = document["manifest"]["guards"]["ram_floor"]
    from cardx.g2_scene import scenes
    key = f"{phase}/{profile.count}/{seed}"
    if phase == "train50":
        from cardx.train50 import ROOT as root, SCENE
        scene = scenes()[SCENE]
    else:
        root = ROOT
        scene = scenes().get(key)
    drive = document["environment"]["expected_drive"]
    spec = dict(profile=profile.contract(), seed=seed, scene=scene, drive=drive, phase=phase)
    cfg = document["manifest"]
    if (type(seed) is not int or profile.contract() not in
            (cfg["contract_matrix"] if phase in ("contract", "benchmark") else
             [cfg["engineering" if phase in ("one_generation", "two_generations") else "target"]])):
        raise PermissionError("Profile outside the G2 phase")
    if not scene or canonical_digest(scene) != cfg["scene_bindings"].get(key):
        raise PermissionError("No independently bound scene and controller")
    if blockers(probe, capacity(probe, ram_floor=session.minimum_ram), active=True):
        raise BudgetExceeded("G2 startup preflight failed")
    uid = uuid4().hex
    session.uid = uid
    folder = root/phase
    config = dict(document=document, spec=spec, uid=uid)
    startup_claim = None
    if phase == "train50":
        from cardx.resources import account_step
        units = cfg["startup_units"]
        if attempt.used["reconstruction"] != 0 or (root/"STOP").exists():
            raise PermissionError("Test50 startup requires a fresh reservation")
        for _ in range(units):
            account_step("reconstruction")
        startup_claim = session.publish_dispatch(dict(op="startup", uid=uid, units=units), "reconstruction")
    session.check()
    with (folder/(uid+".log")).open("xb") as log, HostWindow() as window:
        cmd = ["wsl.exe", "-d", "Ubuntu-24.04", "--cd", str(REPO), "--", "bash", "-lc",
               "source ~/arena_ws/cardx_environment/scripts/setup_environment.sh >&2 && exec python -B g2/worker.py"]
        env = os.environ.copy()
        env["WSLENV"] = "CARDX_EXECUTION_SCOPE/u"
        process = Popen(cmd, env=env, stdin=PIPE, stdout=PIPE, stderr=log)
        session.process = process
        admitted = None
        try:
            process.stdin.write(json.dumps(config, allow_nan=False).encode()+b"\n")
            process.stdin.flush()
            admitted = wait_ready(process, session, probe, window)
            if startup_claim is not None:
                from cardx.g2_grant import load_json_strict
                receipt = load_json_strict(folder/(uid+".startup.json"))
                ticks = receipt.get("native_ticks")
                if (startup_claim.read_text(encoding="ascii") != startup_claim.stem
                        or type(ticks) is not int or not 0 < ticks <= units*10
                        or receipt != dict(uid=uid, token=startup_claim.stem, charged_units=units,
                                           native_ticks=ticks, paused_clock_ns=ticks*10_000_000)):
                    raise PermissionError("Unverified Test50 startup receipt")
            bridge = EvidenceBridge(profile, session, scene, drive)
            yield make_environment("gazebo", profile=profile, reward=reward, transport=bridge)
        finally:
            try:
                session.close()
            finally:
                persist_once(folder/(uid+".memory.json"), dict(
                    request_sha256=canonical_digest(document), phase=phase,
                    admission=admitted, host=window.report(), samples=window.rows.copy()))
