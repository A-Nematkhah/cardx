"""Supervise a single private G2 native process group. No standalone entry point."""
import json
import os
import psutil
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from startup import Credit, verify, supervise, WORK, GATE, private_runtime
from driver import check
from dispatch import Dispatch
from reset_manifest import WORLDS


def command(count, seed, *, optim="no_camera"):
    check(optim in ("no_camera", "no_camera,no_lidar"))
    check(type(count) is int and count in (0, 1, 5, 10, 15, 20))
    check(type(seed) is int and seed >= 0)
    args = [sys.executable, "-B", "-m", "arena_cli", "launch", "robot:=jackal", "robot.mobile:=external",
            "viz:=false", f"optim:={optim}", "sim:=gazebo", "sim.physics:=gazebo", "headless:=true",
            "env.n:=1", "lockstep:=true", "lockstep.paused:=true", "sim.dt.physics:=0.01",
            "sim.dt.ros:=0.01", "task.episode.auto_reset:=false", "task.episode.silence_timeout:=-1", f"run_seed:={seed:x}"]
    args.extend(["world:=g1_s10_random_traffic", "task.robots:=scenario", "task.obstacles:=scenario",
                 f"task.scenario.file:=n{count}_seed{seed}_sfm", "human:=arena" if count else "human:=dummy"])
    return args


def resident_processes(processes):
    for process in processes:
        try:
            yield process, process.memory_info().rss
        except psutil.NoSuchProcess:
            continue


def report_memory(processes):
    """PSS apportions shared pages. Keep RSS as the independent hard guard."""
    rows = []
    for process, rss in resident_processes(processes):
        try:
            info = process.memory_full_info()
            rows.append(dict(pid=process.pid, name=process.name(), rss=rss, pss=info.pss, uss=info.uss))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    print(json.dumps(dict(event="arena_ready_memory", processes=rows)), file=sys.stderr, flush=True)


def paused_stats(text):
    # gz.msgs.WorldStatistics omits zero-valued sec/nsec fields in text output.
    stamp, = re.findall(r"(?m)^sim_time\s*\{([^}]*)\}", text)
    check(re.findall(r"(?m)^paused:\s*(\w+)\s*$", text) == ["true"])
    seconds = re.findall(r"\bsec:\s*(\d+)", stamp)
    nanos = re.findall(r"\bnsec:\s*(\d+)", stamp)
    check(len(seconds) <= 1 and len(nanos) <= 1 and int((nanos or ["0"])[0]) < 1_000_000_000)
    return int((seconds or ["0"])[0])*1_000_000_000 + int((nanos or ["0"])[0])


def prove_startup_idle(endpoint, token):
    from arena_runtime_msgs.srv import LockstepStart
    from controller_manager_msgs.srv import ListControllers

    driver = endpoint.driver
    driver.deadline = time.monotonic()+40
    service = "/arena/env_0/arena_env_node/jackal/controller_manager/list_controllers"
    client = endpoint.node.create_client(ListControllers, service)
    try:
        driver.wait(client.service_is_ready)
        while True:
            future = client.call_async(ListControllers.Request())
            driver.wait(future.done)
            rows = future.result().controller
            if [row.state for row in rows if row.name == "jackal_velocity_controller"] == ["active"]:
                break
            endpoint.spin_once(.1)
    finally:
        endpoint.node.destroy_client(client)
    driver.call(driver.start, LockstepStart.Request(driven=True, ungated=False))
    driver.wait(driver.driven)
    driver.wait(lambda: driver.cmd.get_subscription_count() == 1)
    clock = endpoint.idle_clock()
    ticks = endpoint.lease.credit.close_startup(token, clock)
    for _ in range(2):
        endpoint.guard()
        stats = subprocess.check_output(["gz", "topic", "-e", "-t", "/world/default/stats", "-n", "1"],
                                        text=True, timeout=5)
        check(paused_stats(stats) == clock == endpoint.idle_clock())
        endpoint.lease.credit.assert_idle(clock)
    # Startup data is never eligible for a training transition.
    driver.obs.native.drain()
    driver.obs.people.drain()
    driver.obs.clocks, driver.obs.outputs, driver.obs.commands, driver.obs.overlaps = [], [], [], []
    driver.obs.pose = None
    driver.startup_clock = clock
    return ticks, clock


class OwnedWorld:
    def __init__(self, authority):
        self.authority = authority
        self.dispatch = None
        self.domain = authority.domain
        self.partition = authority.partition
        self.credit = Credit()
        self.ready = threading.Event()
        self.startup_token = None
        self.server_pgid = self.server_pid = self.process = self.listener = None
        self.closed = threading.Event()
        self.peak_rss = 0

    def monitor(self):
        try:
            guards = self.authority.document["manifest"]["guards"]
            parent = psutil.Process(self.process.pid)
            while not self.closed.is_set():
                self.guard()
                children = parent.children(recursive=True)
                processes = [parent, *children, psutil.Process()]
                # A short-lived launcher may exit between enumeration and sampling.
                rss = sum(value for _, value in resident_processes(processes))
                self.peak_rss = max(rss, self.peak_rss)
                check(psutil.virtual_memory().available >= guards["ram_floor"])
                check(0 < rss <= self.authority.document["environment"]["startup_rss_limit"])
                self.closed.wait(.2)
        except Exception:
            self.close()
            raise

    def guard(self):
        check(not self.closed.is_set())
        self.authority.guard()
        self.dispatch.guard()
        check(self.process.poll() is None and not self.credit.failed)
        check(os.getpgid(self.process.pid) == self.pgid != os.getpgrp())

    def launch(self, count, seed):
        self.authority.guard()
        check(self.process is None and seed in self.authority.seeds and count == self.authority.count)
        self.dispatch = Dispatch(self.authority.document, self.authority.phase)
        if self.dispatch.startup_units:
            self.startup_token = self.dispatch.consume_startup(self.authority.workspace.name)
            self.credit.begin(self.startup_token, ticks=self.dispatch.startup_units*10)
        check(self.authority.document["environment"]["startup"] == verify() and GATE.is_file())
        check(os.environ["GZ_PARTITION"] == self.partition and self.partition.startswith("cardx_g2_")
              and int(os.environ["ROS_DOMAIN_ID"]) == self.domain and os.environ["GZ_IP"] == "127.0.0.1"
              and os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] == "LOCALHOST")
        root = self.authority.workspace
        root.mkdir(mode=0o700, exist_ok=False)
        arena = WORK/"src/Arena"
        env = dict(ARENA_WS_DIR=str(WORK), ARENA_DIR=str(arena), ARENA_NATIVE_GAZEBO="1",
                   ARENA_ASSETS_DIR=str(WORK/"data/assets"), ARENA_ASSETS_DIR_LOCAL=str(arena/"_assets/_local"),
                   ARENA_ASSETS_DIR_IMPORTED=str(arena/"_assets/_imported"),
                   ARENA_WORLD_PATH=str(WORLDS), ARENA_MODELS_FORMATS="yaml,png,jpg,mdl,sdf",
                   PYTHONPATH=str(arena/"_meta")+":"+os.environ["PYTHONPATH"],
                   CARDX_G2_SOCKET=str(root/"gate.sock"), ROS_LOG_DIR=str(root/"ros"),
                   GZ_FUEL_CACHE_PATH=str(root/"fuel"), PYTHONDONTWRITEBYTECODE="1")
        for key in ("TRANSACTION", "DRIVE_LOG", "PEOPLE_LOG", "NATIVE_LOG"):
            path = root/key
            path.touch(exist_ok=False)
            env["CARDX_G2_"+key] = str(path)
        if self.authority.document["manifest"].get("arena_markers") is False:
            check(self.authority.phase == "train50")
            env["AMENT_PREFIX_PATH"] = private_runtime(
                root/"runtime", self.authority.document["environment"]["markerless_runtime"])
        os.environ.update(env)
        self.listener = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        try:
            self.listener.bind(env["CARDX_G2_SOCKET"])
            self.listener.listen(1)
            self.listener.settimeout(75)
            self.authority.guard()
            with (root/"launch.log").open("xb") as log:
                optim = self.authority.document["manifest"].get("arena_optim", "no_camera")
                self.process = subprocess.Popen(command(count, seed, optim=optim), cwd=WORK, stdin=subprocess.DEVNULL,
                                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            self.pgid = self.process.pid
            threading.Thread(target=self.monitor, daemon=True).start()
            threading.Thread(target=supervise, args=(self.listener, self, self.credit, self.ready),
                             daemon=True).start()
            limit = time.monotonic()+75
            while not self.ready.wait(.1):
                self.guard()
                check(time.monotonic() < limit)
            self.guard()
            return self.server_pid
        except BaseException:
            self.close()
            raise

    def consume_dispatch(self, token):
        self.guard()
        self.dispatch.consume_dispatch(token)
        self.credit.begin(token)

    def finish_dispatch(self, token, count):
        self.credit.finish(token, count)
        self.guard()

    def controller_reset_confirmed(self, packet):
        return self.authority.controller_reset_confirmed(packet)

    def close(self):
        if self.closed.is_set():
            return
        self.closed.set()
        with self.credit.lock:
            self.credit.failed = True
        if self.listener:
            self.listener.close()
        if self.process and self.process.poll() is None:
            check(os.getpgid(self.process.pid) == self.pgid == self.process.pid != os.getpgrp())
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(self.pgid, sig)
                    self.process.wait(timeout=3)
                    break
                except ProcessLookupError:
                    break
                except subprocess.TimeoutExpired:
                    continue


def serve_owned(authority, node, scene, seed, contract, source, sink):
    """Bind the endpoint to the authenticated peer PID, never to a process by name."""
    from endpoint import Endpoint

    world = OwnedWorld(authority)
    try:
        pid = world.launch(authority.count, seed)
        peer = psutil.Process(pid)
        check(peer in psutil.Process(world.process.pid).children(recursive=True))

        class Server:
            def __init__(self):
                self.pid = pid

            def poll(self):
                return None if peer.is_running() and peer.status() != psutil.STATUS_ZOMBIE else 1

        # READY comes from world configuration, before the Jackal is spawned.
        deadline = time.monotonic()+60
        while True:
            world.guard()
            paths = {os.path.basename(m.path) for m in peer.memory_maps(grouped=True)}
            if {"libcardx_witness.so", "libPedSkeletonPlugin.so", GATE.name} <= paths:
                break
            check(time.monotonic() < deadline)
            if world.closed.wait(.1):
                raise ConnectionError("Native server closed during startup")
        endpoint = Endpoint(world, node, Server(), scene, authority.seeds, contract)
        if authority.phase == "train50":
            ticks, clock = prove_startup_idle(endpoint, world.startup_token)
            uid = authority.workspace.name
            with (world.dispatch.folder/(uid+".startup.json")).open("x", encoding="ascii") as receipt:
                json.dump(dict(uid=uid, token=world.startup_token, charged_units=world.dispatch.startup_units,
                               native_ticks=ticks, paused_clock_ns=clock), receipt)
                receipt.flush()
                os.fsync(receipt.fileno())
            parent = psutil.Process(world.process.pid)
            report_memory([psutil.Process(), parent, *parent.children(recursive=True)])
        sink.write(b"G2_READY\n")
        sink.flush()
        endpoint.driver.serve(source, sink)
    finally:
        world.close()
