"""Evidence endpoint for an already reserved and supervised native Gazebo process."""
import json
import os
from pathlib import Path

from deployment import BUILD, PED
from startup import GATE
from driver import Driver, check, ns

DART = Path("/opt/ros/jazzy/opt/gz_physics_vendor/lib/libgz-physics7-dartsim-plugin.so").resolve()


DART_PATHS = {DART, (DART.parent/"gz-physics-7/engine-plugins"/DART.name).resolve()}


def check_maps(lines):
    libraries = set()
    for line in lines:
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[5].startswith("/") and "x" in fields[1]:
            libraries.add(Path(fields[5].strip()).resolve())
    check(len(libraries & DART_PATHS) == 1)
    dart, = libraries & DART_PATHS
    wanted = {dart, GATE, BUILD/PED, BUILD/"libcardx_witness.so"}
    check(wanted <= libraries)
    for lib in libraries - wanted:
        check(not (lib.name.startswith(("libgz-physics7-", "libmujoco", "libPedSkeletonPlugin",
                                        "libcardx_witness")) and
                   ("-plugin.so" in lib.name or not lib.name.startswith("libgz-physics7-"))))
    return "gz-physics7-dartsim"


class Endpoint:
    def __init__(self, lease, node, server, scene, seeds, contract):
        self.lease, self.node, self.server = lease, node, server
        self.session_uid = lease.authority.workspace.name
        self.scene, self.seeds, self.contract = scene, seeds, contract
        self.guard()
        self.loaded_physics()
        self.driver = Driver(self)

    def guard(self):
        self.lease.guard()
        check(self.server.poll() is None and self.server.pid > 1 and self.server.pid == self.lease.server_pid)
        check(os.getpgid(self.server.pid) == self.lease.server_pgid != os.getpgrp())
        check(os.environ["GZ_PARTITION"] == self.lease.partition and self.lease.partition.startswith("cardx_g2_"))
        check(os.environ["GZ_IP"] == "127.0.0.1" and os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] == "LOCALHOST")
        check(int(os.environ["ROS_DOMAIN_ID"]) == self.lease.domain == self.node.context.get_domain_id())

    def loaded_physics(self):
        self.guard()
        proc = Path("/proc")/str(self.server.pid)
        env = (proc/"environ").read_bytes().split(b"\0")
        for key in ("GZ_PARTITION", "GZ_IP", "ROS_DOMAIN_ID", "CARDX_G2_NATIVE_LOG", "CARDX_G2_TRANSACTION"):
            check(f"{key}={os.environ[key]}".encode() in env)
        return check_maps((proc/"maps").read_text().splitlines())

    def consume_dispatch(self, token):
        self.guard()
        self.lease.consume_dispatch(token)

    def finish_dispatch(self, token, count):
        self.lease.finish_dispatch(token, count)

    def spin_once(self, seconds):
        import rclpy
        rclpy.spin_once(self.node, timeout_sec=seconds)

    def idle_clock(self):
        obs = self.driver.obs
        check(self.driver.driven())
        tick = ns(obs.status.tick)
        obs.status = None
        self.driver.wait(lambda: obs.status is not None)
        check(self.driver.driven() and ns(obs.status.tick) == tick)
        check(not obs.clocks or obs.clocks[-1] == tick)
        return tick

    def observed_drive(self):
        row, = Path(os.environ["CARDX_G2_DRIVE_LOG"]).read_text().splitlines()
        return json.loads(row)

    def verify_clear(self, packet):
        row, = packet["native"]
        check(len(row["wheels"]) == 4 and len(row["robot"]) == 6)
        values = [*row["wheels"].values(), *(row["robot"][i] for i in (2, 3, 5))]
        check(all(abs(v) < 1e-5 for v in values))
        return self.lease.controller_reset_confirmed(packet)

    def close(self):
        self.lease.close()
