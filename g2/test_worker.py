"""Offline child admission checks. No ROS graph."""
from unittest import TestCase
from unittest.mock import patch
from worker import controller_clear, main


class WorkerTests(TestCase):
    def test_offline(self):
        with patch.dict("os.environ", {"CARDX_EXECUTION_SCOPE": "offline"}):
            with self.assertRaises(RuntimeError):
                main()

    def test_zero_ack(self):
        echo = dict(token="x", stamp=0, velocity=[0., 0.])
        p = dict(command_token="x", lifecycle="RUNNING", clock=10000000, episode="5",
                 previous_episode="4", commands=[echo], outputs=[echo])
        self.assertTrue(controller_clear(p))
        for bad in (dict(stamp=1), dict(token="prior"), dict(velocity=[.1, 0.])):
            self.assertFalse(controller_clear(dict(p, outputs=[dict(echo, **bad)])))
        self.assertFalse(controller_clear(dict(p, previous_episode="5")))
