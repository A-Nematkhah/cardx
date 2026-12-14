"""Versioned diagnostics for the CrowdNav transition contract."""

COLLISION_SEMANTICS_VERSION = "crowdnav-pre-integration-v1"

from math import hypot


def clearance(sim):
    robot = sim.robot
    return min(hypot(robot.px - h.px, robot.py - h.py) - robot.radius - h.radius for h in sim.humans)


EVENT_CONTRACT = "cardx-endpoint-events-v1"


def event_before(sim):
    robot = sim.robot
    return {"pre_clearance_m": clearance(sim),
            "pre_goal_inside": hypot(robot.px - robot.gx, robot.py - robot.gy) < robot.radius}


def observe_event(before, sim, info, terminated, truncated):
    post = clearance(sim)
    native_collision, timeout, success = (bool(info[name]) for name in ("collided", "timeout", "success"))
    return {**before, "post_clearance_m": post, "native_collision": native_collision, "post_overlap": post < 0,
            "timeout": timeout, "goal": success, "terminated": bool(terminated), "truncated": bool(truncated),
            "timeout_with_pre_overlap": timeout and before["pre_clearance_m"] < 0,
            "timeout_with_pre_goal": timeout and before["pre_goal_inside"],
            "unsafe_event": native_collision or post < 0}
