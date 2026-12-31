"""Offline overlay and ROS message tests, with no ROS graph or simulator."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np
from overlay import OVERLAY
sys.path.insert(0, str(OVERLAY))
import g2_hooks
from observer import Observer
from arena_runtime_msgs.msg import EpisodeRecord, LockstepStatus
from geometry_msgs.msg import PoseStamped, TwistStamped
from rosgraph_msgs.msg import Clock
from arena_runtime.sim import _control
from arena_humansim.core import agent_manager


class Node:
    def __init__(self):
        self.callbacks = {}

    def create_subscription(self, cls, topic, handler, qos):
        self.callbacks[topic.rsplit("/", 1)[-1]] = handler


class TestOverlay(unittest.TestCase):
    def test_installation(self):
        for module in (g2_hooks, _control, agent_manager):
            self.assertTrue(Path(module.__file__).resolve().is_relative_to(OVERLAY))
        xml = '<robot name="jackal"><link name="base_link"/></robot>'
        modified = g2_hooks.instrument(xml)
        self.assertIn("libcardx_witness.so", modified)
        with self.assertRaises(ValueError):
            g2_hooks.instrument(modified)

    def test_capture(self):
        with tempfile.TemporaryDirectory() as root:
            for key in ("DRIVE", "NATIVE", "PEOPLE"):
                path = Path(root)/key
                path.touch()
                os.environ["CARDX_G2_"+key+"_LOG"] = str(path)
            key = Path(root)/"transaction"
            key.write_text("a"*64 + " 5")
            os.environ["CARDX_G2_TRANSACTION"] = str(key)
            params = {"wheel_radius": .098}
            g2_hooks.observe_drive({"jackal_velocity_controller": {"ros__parameters": params}})
            self.assertTrue(json.loads((Path(root)/"DRIVE").read_text())["publish_limited_velocity"])
            node = Node()
            obs = Observer(node)
            try:
                pool = SimpleNamespace(pos=np.array([[.1, .2]]), vel=np.zeros((1, 2)), agent_ids=[7],
                                       goal_pos=np.ones((1, 2)), agent_radius=[.3])
                manager = SimpleNamespace(_pool=pool, _own_rows=lambda: [0], _tick_count=1, _dt=.02,
                                          _header=lambda: PoseStamped().header)
                before = g2_hooks.people(manager)
                pool.pos[0, 0] = 2.
                g2_hooks.record(manager, before, g2_hooks.people(manager))
                (Path(root)/"NATIVE").write_text('{"iteration":1}\n')
                cb = node.callbacks
                cb["clock"](Clock())
                cb["pose"](PoseStamped())
                cb["cmd_vel"](TwistStamped())
                cb["cmd_vel_out"](TwistStamped())
                cb["episode"](EpisodeRecord(episode_id=5, outcome_state=EpisodeRecord.RUNNING))
                cb["lockstep"](LockstepStatus(active=True, driven=True))
                row = obs.take()
                self.assertEqual(row["human"][0]["before"]["7"][0], .1)
                self.assertEqual(row["human"][0]["after"]["7"][0], 2.)
                self.assertEqual(row["native"], [{"iteration": 1}])
                with self.assertRaises(RuntimeError):
                    obs.take()
            finally:
                obs.close()


if __name__ == "__main__":
    unittest.main()
