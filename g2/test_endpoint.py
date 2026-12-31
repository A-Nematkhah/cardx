"""Executable mapping and controller failure fixtures."""
import unittest
from unittest.mock import Mock
from endpoint import GATE, Endpoint, check_maps, BUILD, DART, PED


class TestEndpoint(unittest.TestCase):
    def test_maps(self):
        lines = [f"000-001 r-xp 0 0 0 {p}" for p in (GATE, BUILD/PED, BUILD/"libcardx_witness.so", DART)]
        self.assertEqual(check_maps(lines), "gz-physics7-dartsim")
        for bad in (lines[1:], lines[:-1], lines+["000-001 r-xp 0 0 0 /tmp/libmujoco.so"]):
            with self.assertRaises(RuntimeError):
                check_maps(bad)

    def test_clear(self):
        endpoint = Mock()
        endpoint.lease.controller_reset_confirmed.return_value = False
        row = dict(wheels=dict.fromkeys("abcd", 0.), robot=[0.]*6)
        packet = dict(native=[row], episode="5")
        self.assertFalse(Endpoint.verify_clear(endpoint, packet))
        row["robot"][5] = .02
        with self.assertRaises(RuntimeError):
            Endpoint.verify_clear(endpoint, packet)
