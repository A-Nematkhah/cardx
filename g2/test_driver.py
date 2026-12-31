"""ROS service and topic fixtures. No graph, physics or authorization."""
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from driver import held_ticks, Driver, LockstepAdvance, LockstepStart, ResetEpisode
from test_overlay import Node, EpisodeRecord, LockstepStatus, PoseStamped, TwistStamped, Clock


class ResetAlignment(unittest.TestCase):
    def test_paid_window(self):
        from driver import alignment
        for start in range(5):
            for warm in range(10):
                before = start*10000000
                at = before+warm*10000000
                if warm+1+(-(start+warm)-1) % 5 > 10:
                    with self.assertRaises(RuntimeError):
                        alignment(before, at, True)
                else:
                    extra = alignment(before, at, True)
                    self.assertEqual((start+warm+extra+1) % 5, 0)
                    self.assertLessEqual(warm+extra+1, 10)
        self.assertEqual(alignment(0, 0, False), 0)
        with self.assertRaises(RuntimeError):
            alignment(0, 1, True)


class TestDriver(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = {"CARDX_G2_"+k: str(Path(tmp.name)/k) for k in ("TRANSACTION", "NATIVE_LOG", "PEOPLE_LOG")}
        for file in env.values():
            Path(file).touch()
        scope = patch.dict(os.environ, env)
        scope.start()
        self.addCleanup(scope.stop)
        self.now = 0
        self.advance = .1
        self.node = Node()
        self.node.create_client = lambda cls, path: SimpleNamespace(
            service_is_ready=lambda: True, call_async=self.request)
        self.node.create_publisher = lambda *a: SimpleNamespace(
            get_subscription_count=lambda: 1, publish=self.publish)
        self.owner = Mock(session_uid=None, node=self.node, contract="test-only", scene={"world": "test"}, seeds={42})
        self.owner.idle_clock.side_effect = lambda: self.now
        self.owner.observed_drive.return_value = {}
        self.owner.spin_once.side_effect = AssertionError("Unexpected wait")
        self.d = Driver(self.owner)
        self.addCleanup(self.d.obs.close)
        self.reset = dict(op="reset", contract="test-only", seed=42, sequence=1)
        self.step = dict(op="step", contract="test-only", velocity=[.3, -.5],
                         sequence=2, start=10000000, episode="5", ticks=10)

    def publish(self, msg):
        command = TwistStamped(twist=msg)
        command.header.stamp.nanosec = self.now
        self.node.callbacks["cmd_vel"](command)
        self.node.callbacks["cmd_vel_out"](command)


    def frame(self):
        clock = Clock()
        clock.clock.nanosec = self.now
        pose = PoseStamped()
        pose.header.stamp = clock.clock
        self.node.callbacks["clock"](clock)
        self.node.callbacks["pose"](pose)
        self.node.callbacks["lockstep"](LockstepStatus(active=True, driven=True, tick=clock.clock))

    def request(self, msg):
        if isinstance(msg, LockstepStart.Request):
            self.assertTrue(msg.driven and not msg.ungated)
            self.node.callbacks["lockstep"](LockstepStatus(active=True, driven=True))
        elif isinstance(msg, ResetEpisode.Request):
            self.node.callbacks["episode"](EpisodeRecord(episode_id=5, seed=msg.seed, world=msg.world,
                                                         outcome_state=EpisodeRecord.RUNNING))
        else:
            self.assertIsInstance(msg, LockstepAdvance.Request)
            self.assertEqual(msg.seconds, .01 if self.d.sequence == 1 else .1)
            self.now += round(msg.seconds*1e9)
            self.frame()
        return SimpleNamespace(done=lambda: True, result=lambda: SimpleNamespace(success=True, advanced=.01 if self.d.sequence == 1 else self.advance))

    def test_exchange(self):
        self.assertEqual(self.d.exchange(self.reset)["episode"], "5")
        packet = self.d.exchange(self.step)
        self.assertEqual(packet["commands"][0]["velocity"], self.step["velocity"])
        self.assertEqual(packet["advanced_ns"], 100000000)
        self.assertEqual(self.owner.consume_dispatch.call_count, 2)

    def test_wrong_interval_poisons_driver(self):
        self.d.exchange(self.reset)
        self.advance = .09
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                self.d.exchange(self.step)
        self.assertEqual(self.owner.consume_dispatch.call_count, 2)

    def test_warmup(self):
        obs = self.d.obs
        row = dict(complete=True, stamp=10000000, dt=10000000, command_token="test",
                   shapes=[1], colliders={"2": {"kind": "ground"}}, pairs=[[1, 2]],
                   wheels=dict.fromkeys("abcd", 0.))
        scene = dict(shapes=row["shapes"], colliders=row["colliders"])
        obs.native.drain = lambda: [row]
        self.assertEqual(held_ticks(obs, "test", 0, 10000000, scene), 1)
        row["colliders"]["2"]["kind"] = "human"
        for end in (10000000, 100000000):
            with self.assertRaises(RuntimeError):
                held_ticks(obs, "test", 0, end, scene)

    def test_first_reset_rejects_moving_startup_clock(self):
        self.d.startup_clock = 10000000
        with self.assertRaises(RuntimeError):
            self.d.exchange(self.reset)
        self.owner.consume_dispatch.assert_not_called()

    def test_seed_scope(self):
        with self.assertRaises(RuntimeError):
            self.d.exchange(dict(self.reset, seed=41))
        self.owner.consume_dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
