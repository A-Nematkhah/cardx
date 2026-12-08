"""Versioned diagnostics for the CrowdNav transition contract."""

COLLISION_SEMANTICS_VERSION = "crowdnav-pre-integration-v1"

from math import hypot


def clearance(sim):
    robot = sim.robot
    return min(hypot(robot.px - h.px, robot.py - h.py) - robot.radius - h.radius for h in sim.humans)
