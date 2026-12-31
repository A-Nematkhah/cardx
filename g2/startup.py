"""Private paused launch and native per-tick authorization for G2."""
import os
from pathlib import Path
import shutil
import socket
import struct
import threading
from deployment import activate, BUILD
from overlay import WORK, ROOT, digest

SOURCE = WORK/"cardx_environment/install/arena_bringup"
PREFIX = ROOT/"paused-bringup"
LAUNCH = Path("share/arena_bringup/launch/simulator/sim/gazebo/gazebo.launch.py")
GATE = BUILD/"libcardx_tick_gate.so"


def render():
    text = (SOURCE/LAUNCH).read_text()
    old = 'gz_args = resolved_world + f" -r --render-engine {engine}"'
    anchor = "clock_el = ET.SubElement(world_el, 'plugin')"
    if text.count(old) != 1 or text.count(anchor) != 1:
        raise RuntimeError("Unknown Gazebo startup path")
    return text.replace(old, old.replace(" -r ", " ")).replace(
        anchor, f"ET.SubElement(world_el, 'plugin', filename={str(GATE)!r}, name='g2::TickGate')\n        "+anchor)


def install():
    if not PREFIX.exists():
        shutil.copytree(SOURCE, PREFIX, symlinks=False, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (PREFIX/LAUNCH).write_text(render())
    verify()


def verify():
    activate()
    os.environ["AMENT_PREFIX_PATH"] = str(PREFIX)+os.pathsep+os.environ["AMENT_PREFIX_PATH"]
    from ament_index_python.packages import get_package_prefix
    if (Path(get_package_prefix("arena_bringup")) != PREFIX or (PREFIX/LAUNCH).is_symlink()
            or (PREFIX/LAUNCH).read_text() != render()):
        raise RuntimeError("Unverified paused bringup")
    for f in SOURCE.rglob("*"):
        rel = f.relative_to(SOURCE)
        if f.is_file() and rel != LAUNCH and "__pycache__" not in rel.parts and f.suffix != ".pyc":
            if digest(f) != digest(PREFIX/rel):
                raise RuntimeError("Private bringup differs from G1")
    compile(render(), str(PREFIX/LAUNCH), "exec")
    return dict(gate=digest(GATE), launch=digest(PREFIX/LAUNCH), source=digest(SOURCE/LAUNCH))


class Credit:
    """One already charged dispatch permits at most ten consecutive 10 ms ticks."""
    def __init__(self):
        self.lock = threading.Lock()
        self.last = self.active = None
        self.remaining = 0
        self.seen = set()
        self.failed = False

    def begin(self, token):
        with self.lock:
            if self.failed or self.active or token in self.seen:
                raise PermissionError("Duplicate or overlapping native credit")
            self.seen.add(token)
            self.active = token
            self.remaining = 10

    def tick(self, iteration, stamp):
        with self.lock:
            expected = (1, 10000000) if self.last is None else (self.last[0]+1, self.last[1]+10000000)
            if self.failed or not self.remaining or (iteration, stamp) != expected:
                self.failed = True
                raise PermissionError("Unpaid, skipped or repeated native tick")
            self.remaining -= 1
            self.last = expected

    def finish(self, token, count):
        with self.lock:
            if self.failed or self.active != token or count != 10-self.remaining or not 1 <= count <= 10:
                self.failed = True
                raise PermissionError("Unreconciled native ticks")
            self.active = None
            self.remaining = 0


def supervise(listener, owner, credit, ready):
    """The simulator exits before physics on a missing or malformed response."""
    try:
        with listener.accept()[0] as peer:
            pid, uid, _ = struct.unpack("3i", peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != os.getuid() or os.getpgid(pid) != owner.pgid or owner.pgid == os.getpgrp():
                raise PermissionError("Unowned Gazebo peer")
            owner.guard()
            if peer.recv(128) != b"READY":
                raise ConnectionError("Missing native ready signal")
            owner.server_pid = pid
            peer.sendall(b"OK READY")
            ready.set()
            while True:
                request = peer.recv(128)
                if not request:
                    break
                owner.guard()
                kind, iteration, stamp = request.split()
                if kind != b"TICK":
                    raise ValueError("Bad native gate packet")
                credit.tick(int(iteration), int(stamp))
                peer.sendall(b"OK "+request)
    finally:
        with credit.lock:
            credit.failed = True
        ready.clear()


if __name__ == "__main__":
    install()
    print(PREFIX)
