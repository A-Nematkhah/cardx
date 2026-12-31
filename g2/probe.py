"""Read-only fingerprint of the selected G1 runtime and private G2 overlay."""
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree
from overlay import ROOT, WORK, OVERLAY, digest

G1 = WORK / "cardx_environment"
ARENA = WORK / "src/Arena"
from startup import verify, GATE, PREFIX, markerless_launch
from deployment import BUILD, BASE, MODEL, PED
NATIVE = BUILD / "libcardx_witness.so"


def output(*cmd):
    return subprocess.check_output(cmd, text=True, timeout=20).strip()


def tree(root):
    rows = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in (".py", ".so", ".yaml", ".xml", ".xacro", ".sdf", ".rig"):
            rows[str(path.relative_to(root))] = digest(path)
    if not rows:
        raise ValueError("Missing runtime tree")
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def inspect():
    from reset_manifest import verify_catalog, drive
    startup = verify()
    sys.path.insert(0, str(OVERLAY))
    for name in ("arena_humansim.core.agent_manager", "arena_runtime.sim._control",
                 "arena_runtime.sim.gazebo_simulator.gazebo_simulator", "g2_hooks"):
        if not Path(importlib.import_module(name).__file__).resolve().is_relative_to(OVERLAY):
            raise RuntimeError("Overlay shadowed")
    if any("not found" in output("ldd", str(p)) for p in (NATIVE, BUILD/PED, GATE)):
        raise RuntimeError("Unresolved Gazebo witness library")
    output(str(BUILD / "body_test"))
    output(str(BUILD / "contact_test"))
    assets = ARENA / "arena_simulation_setup/assets/Common/Human/mannequin"
    files = [G1 / "scripts" / name for name in ("setup_environment.sh", "launch_scenario.sh")]
    files += [ARENA / "arena_bringup/launch/simulator/sim/sim.launch.py", NATIVE, BUILD/PED, BASE/"body.sdf", BASE/"PedSkeletonPlugin.cc"]
    from endpoint import DART_PATHS
    engines = {str(p): digest(p) for p in DART_PATHS}
    if len(set(engines.values())) != 1:
        raise RuntimeError("Ambiguous DART installation")
    identity = dict(reset_catalog=verify_catalog(), expected_drive=drive(), startup=startup, bringup=tree(PREFIX), dart=engines,
        python=sys.version, gazebo=output("gz", "sim", "--versions"),
        packages=output("dpkg-query", "-W", "ros-jazzy-diff-drive-controller",
                        "ros-jazzy-gz-sim-vendor", "ros-jazzy-gz-physics-vendor", "ros-jazzy-rclpy"),
        commits={str(p.relative_to(WORK)): output("git", "-C", str(p), "rev-parse", "HEAD")
                 for p in (ARENA, ARENA/"humansim", ARENA/"arena_robots", WORK/"src/gazebo/arena_gz_plugins")},
        files={str(p.relative_to(Path.home())): digest(p) for p in files},
        overlay=tree(OVERLAY), mannequin=tree(assets), experimental=tree(MODEL), worlds=tree(G1/"worlds"),
        robot=tree(ARENA/"arena_robots/arena_robots/robots/jackal"),
        task_generator=tree(ARENA/"task_generator"), plugins=tree(WORK/"install/arena_gz_plugins"))
    archive = G1 / "diagnostics/stability-y3cclT"
    rss = [sum(int(row["rss"].split()[0]) for row in json.loads(f.read_text())["processes"])
           for f in archive.glob("process-sample-*.json")]
    mem = {line.split(":")[0]: int(line.split()[1])*1024 for line in Path("/proc/meminfo").read_text().splitlines()
           if line.startswith(("MemAvailable:", "MemTotal:"))}
    identity["markerless_runtime"] = markerless_launch()[1]
    identity["startup_rss_limit"] = max(rss)*1024
    gpu = output("glxinfo", "-B")
    return dict(identity=identity, memory=mem, archived_max_tree_rss=max(rss)*1024,
                accelerated="Accelerated: yes" in gpu and "NVIDIA" in gpu,
                native_human_collisions=[len(ElementTree.parse(BASE/"body.sdf").findall("./model/link/collision/geometry/cylinder"))],
                actor_only_counts=[len(ElementTree.parse(p).findall(".//collision"))
                                   for p in (assets/"mannequin.sdf", assets/"rig/mannequin.sdf")])


if __name__ == "__main__":
    print(json.dumps(inspect(), sort_keys=True))
