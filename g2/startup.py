"""Private paused launch and native per-tick authorization for G2."""
import hashlib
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
RUNTIME_SOURCE = WORK/"cardx_environment/install/arena_runtime"
ENV_LAUNCH = Path("share/arena_runtime/launch/env.launch.py")


def markerless_launch():
    source = (RUNTIME_SOURCE/ENV_LAUNCH).read_bytes()
    marker = b"human_launch, pedestrian_marker_node, arena_env_node"
    if source.count(marker) != 1:
        raise RuntimeError("Unknown Arena marker launch")
    rendered = source.replace(marker, b"human_launch, arena_env_node")
    compile(rendered, str(ENV_LAUNCH), "exec")
    return rendered, dict(source=hashlib.sha256(source).hexdigest(),
                          launch=hashlib.sha256(rendered).hexdigest())


def private_runtime(root, expected):
    rendered, identity = markerless_launch()
    if identity != expected:
        raise PermissionError("Arena marker launch changed")
    dirs = (Path("."), *reversed(ENV_LAUNCH.parents[:-1]))
    for relative in dirs:
        dest = root/relative
        dest.mkdir()
        for entry in (RUNTIME_SOURCE/relative).iterdir():
            child = relative/entry.name
            if child != ENV_LAUNCH and child not in dirs:
                (root/child).symlink_to(entry, target_is_directory=entry.is_dir())
    (root/ENV_LAUNCH).write_bytes(rendered)
    return str(root)+os.pathsep+os.environ["AMENT_PREFIX_PATH"]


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

    def begin(self, token, *, ticks=10):
        with self.lock:
            if self.failed or self.active or token in self.seen or type(ticks) is not int or not 1 <= ticks <= 5000:
                raise PermissionError("Duplicate or overlapping native credit")
            self.seen.add(token)
            self.active = token
            self.remaining = self.limit = ticks

    def close_startup(self, token, expected_stamp):
        with self.lock:
            if (self.failed or self.active != token or self.last is None
                    or self.last[1] != expected_stamp or self.last[0] != self.limit-self.remaining):
                self.failed = True
                raise PermissionError("Startup clock differs from native tick accounting")
            self.active = None
            self.remaining = 0
            return self.last[0]

    def assert_idle(self, expected_stamp):
        with self.lock:
            if self.failed or self.active or self.remaining or self.last is None or self.last[1] != expected_stamp:
                raise PermissionError("Native physics advanced after startup was closed")

    def tick(self, iteration, stamp):
        with self.lock:
            expected = (1, 10000000) if self.last is None else (self.last[0]+1, self.last[1]+10000000)
            if self.failed or not self.remaining or (iteration, stamp) != expected:
                self.failed = True
                raise PermissionError(f"Unpaid, skipped or repeated native tick: observed={(iteration, stamp)}, expected={expected}, remaining={self.remaining}")
            self.remaining -= 1
            self.last = expected

    def finish(self, token, count):
        with self.lock:
            if self.failed or self.active != token or count != self.limit-self.remaining or not 1 <= count <= self.limit:
                self.failed = True
                raise PermissionError("Unreconciled native ticks")
            self.active = None
            self.remaining = 0


def owned_peer(owner, pid, uid):
    """Arena Supervisor.spawn starts its runtime in a private child session."""
    import psutil
    import re
    if uid != os.getuid() or owner.pgid == os.getpgrp() or pid <= 1:
        raise PermissionError("Invalid Gazebo peer credentials")
    group = os.getpgid(pid)
    if group == owner.pgid:
        return group
    # Bind the exact recorded child, never an arbitrary same-user process.
    log = (owner.authority.workspace/"launch.log").read_bytes()
    matches = re.findall(rb"^arena launch: spawned runtime [(]pid=([0-9]+)[)]$", log, re.M)
    peer = psutil.Process(pid)
    parents = [p.pid for p in peer.parents()]
    if (matches != [str(group).encode()] or group <= 1 or os.getsid(pid) != group
            or group not in parents or owner.pgid not in parents
            or parents.index(group) >= parents.index(owner.pgid)
            or os.getpgid(owner.pgid) != owner.pgid or os.getsid(owner.pgid) != owner.pgid
            or peer.uids().effective != uid):
        raise PermissionError(f"Unowned Gazebo peer pid={pid} group={group} launcher={owner.pgid}")
    env = peer.environ()
    if (env.get("CARDX_G2_SOCKET") != str(owner.authority.workspace/"gate.sock")
            or env.get("GZ_PARTITION") != owner.partition
            or str(GATE) not in {m.path for m in peer.memory_maps(grouped=True)}):
        raise PermissionError("Gazebo peer does not match the private gate or partition")
    return group


def supervise(listener, owner, credit, ready):
    """The simulator exits before physics on a missing or malformed response."""
    try:
        with listener.accept()[0] as peer:
            pid, uid, _ = struct.unpack("3i", peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            owner.server_pgid = owned_peer(owner, pid, uid)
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
