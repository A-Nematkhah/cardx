"""ROS service and topic fixtures. No graph, physics or authorization."""
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from driver import Driver, LockstepAdvance, LockstepStart, ResetEpisode
from test_overlay import Node, EpisodeRecord, LockstepStatus, PoseStamped, TwistStamped, Clock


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
        self.owner = Mock(node=self.node, contract="test-only", scene={"world": "test"}, seeds={42})
        self.owner.idle_clock.side_effect = lambda: self.now
        self.owner.observed_drive.return_value = {}
        self.owner.spin_once.side_effect = AssertionError("Unexpected wait")
        self.d = Driver(self.owner)
        self.addCleanup(self.d.obs.close)
        self.reset = dict(op="reset", contract="test-only", seed=42, sequence=1)
        self.step = dict(op="step", contract="test-only", velocity=[.3, -.5],
                         sequence=2, start=0, episode="5", ticks=10)

    def publish(self, msg):
        self.node.callbacks["cmd_vel"](TwistStamped(twist=msg))
        self.node.callbacks["cmd_vel_out"](TwistStamped(twist=msg))
        if self.d.sequence == 1:
            self.frame()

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
            self.assertEqual(msg.seconds, .1)
            self.now = 100000000
            self.frame()
        return SimpleNamespace(done=lambda: True, result=lambda: SimpleNamespace(success=True, advanced=self.advance))

    def test_exchange(self):
        self.assertEqual(self.d.exchange(self.reset)["episode"], "5")
        packet = self.d.exchange(self.step)
        self.assertEqual(packet["commands"][0]["velocity"], self.step["velocity"])
        self.assertEqual(packet["advanced_ns"], self.now)
        self.assertEqual(self.owner.consume_dispatch.call_count, 2)

    def test_wrong_interval_poisons_driver(self):
        self.d.exchange(self.reset)
        self.advance = .09
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                self.d.exchange(self.step)
        self.assertEqual(self.owner.consume_dispatch.call_count, 2)

    def test_seed_scope(self):
        with self.assertRaises(RuntimeError):
            self.d.exchange(dict(self.reset, seed=41))
        self.owner.consume_dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
