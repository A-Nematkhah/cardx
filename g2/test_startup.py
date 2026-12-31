"""Paused launch and real native gate IPC tests without a simulator or ROS graph."""
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
from types import SimpleNamespace
import unittest
from dispatch import validate_credit
from startup import Credit, BUILD, render, supervise, verify
from owned_world import command, OwnedWorld
from unittest.mock import Mock, patch


class TestStartup(unittest.TestCase):
    def test_dispatch(self):
        role = "development"
        row = dict(kind="reserve", attempt_id="contract", metadata=dict(pin="p", purpose="contract"),
                   limits={role: 2000}, reserved={role: 2000}, progress_token="uid")
        progress = dict(attempt_id="contract", token="uid", used={role: 1}, upper={role: 32})
        packet = dict(phase="contract", bucket=role, number=1, request_sha256="r", pin="p", progress_token="uid")
        validate_credit(row, progress, packet, "contract", "p", "r")
        for bad in (dict(number=2), dict(number=0), dict(pin="other"), dict(phase="other"),
                    dict(progress_token="old"), dict(request_sha256="stale")):
            with self.assertRaises(RuntimeError):
                validate_credit(row, progress, dict(packet, **bad), "contract", "p", "r")

    def test_prefix(self):
        self.assertTrue(verify()["gate"])
        self.assertNotIn(' -r --render-engine', render())
        self.assertEqual(render().count("g2::TickGate"), 1)
        for count in (0, 1, 5, 10, 15, 20):
            args = command(count, 42)
            self.assertIn("lockstep.paused:=true", args)
            self.assertIn("sim.physics:=gazebo", args)

    def test_resource_stop(self):
        authority = Mock()
        authority.document = dict(manifest=dict(guards=dict(ram_floor=4096)),
                                  environment=dict(startup_rss_limit=1000))
        world = OwnedWorld(authority)
        world.process = Mock(pid=1234)
        world.guard = Mock()
        world.close = Mock()
        with patch("owned_world.psutil") as ps:
            ps.Process.return_value.memory_info.return_value.rss = 600
            ps.virtual_memory.return_value.available = 8192
            with self.assertRaises(RuntimeError):
                world.monitor()
        world.close.assert_called_once()
        self.assertEqual(world.peak_rss, 1200)

    def test_no_grant(self):
        authority = Mock()
        authority.guard.side_effect = PermissionError
        owner = OwnedWorld(authority)
        with self.assertRaises(PermissionError):
            owner.launch(15, 42)
        self.assertIsNone(owner.process)

    def test_credit(self):
        c = Credit()
        c.begin("first")
        for n in range(1, 11):
            c.tick(n, n*10000000)
        c.finish("first", 10)
        with self.assertRaises(PermissionError):
            c.begin("first")
        with self.assertRaises(PermissionError):
            c.tick(11, 110000000)
        for args in [(1, 0), (2, 10000000)]:
            c = Credit()
            c.begin("bad")
            with self.assertRaises(PermissionError):
                c.tick(*args)

    def native(self, paid):
        with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as sock:
            path = str(Path(tmp)/"gate.sock")
            sock.bind(path)
            sock.listen(1)
            sock.settimeout(4)
            credit = Credit()
            if paid:
                credit.begin("test")
            with subprocess.Popen([BUILD/"gate_test"], env=dict(os.environ, CARDX_G2_SOCKET=path),
                                  start_new_session=True, stderr=subprocess.PIPE) as child:
                owner = SimpleNamespace(pgid=child.pid, guard=lambda: None)
                if paid:
                    supervise(sock, owner, credit, threading.Event())
                    self.assertEqual(credit.last, (10, 100000000))
                else:
                    with self.assertRaises(PermissionError):
                        supervise(sock, owner, credit, threading.Event())
                    self.assertIsNone(credit.last)
                self.assertEqual(child.wait(timeout=4), 0 if paid else 78)

    def test_nested_runtime(self):
        from startup import owned_peer
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = str(root/"gate.sock")
            env = dict(os.environ, CARDX_G2_SOCKET=path, GZ_PARTITION="cardx_g2_fixture")
            script = "import subprocess,sys; sys.exit(subprocess.call(sys.argv[1:]))"
            launch = ("import subprocess,sys; p=subprocess.Popen(sys.argv[1:],start_new_session=True); "
                      "print('arena launch: spawned runtime (pid=%s)'%p.pid,flush=True); sys.exit(p.wait())")
            cmd = [sys.executable, "-c", launch, sys.executable, "-c", script, BUILD/"gate_test"]
            with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as sock, (root/"launch.log").open("wb") as log:
                sock.bind(path)
                sock.listen(1)
                sock.settimeout(5)
                with subprocess.Popen(cmd, env=env, start_new_session=True, stdout=log) as child:
                    owner = SimpleNamespace(pgid=child.pid, authority=SimpleNamespace(workspace=root),
                                            partition=env["GZ_PARTITION"], guard=lambda: None)
                    credit = Credit()
                    credit.begin("paid")
                    # The standalone test binary embeds the gate instead of loading its .so.
                    with patch("startup.GATE", BUILD/"gate_test"):
                        supervise(sock, owner, credit, threading.Event())
                    self.assertEqual(child.wait(timeout=4), 0)
                    self.assertNotEqual(owner.server_pgid, owner.pgid)
                    self.assertEqual(credit.last, (10, 100000000))
            with self.assertRaises(PermissionError):
                owned_peer(owner, os.getpid(), os.getuid())
            with self.assertRaises(PermissionError):
                owned_peer(owner, os.getpid(), os.getuid()+1)

    def test_gate_paid(self):
        self.native(True)

    def test_gate_unpaid(self):
        self.native(False)


if __name__ == "__main__":
    unittest.main()
