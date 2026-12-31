"""Jazzy side of a local offline codec check. No nodes, DDS connections or physics."""
import json
import math
import sys

from arena_people_msgs.msg import PedestrianFrame
from arena_runtime_msgs.msg import EpisodeRecord
from arena_runtime_msgs.srv import LockstepAdvance, LockstepStart, ResetEpisode
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.serialization import deserialize_message, serialize_message
from rosgraph_msgs.msg import Clock


def roundtrip(msg):
    return deserialize_message(serialize_message(msg), type(msg))


def stamp(msg):
    return msg.sec * 1_000_000_000 + msg.nanosec


def sample(pose, odom, people):
    """Require aligned map coordinates. Never infer a missing TF transform."""
    headers = [msg.header for msg in (pose, odom, people)]
    if {h.frame_id for h in headers} != {"map"} or len({stamp(h.stamp) for h in headers}) != 1:
        raise ValueError("Unaligned map telemetry")
    if odom.child_frame_id != "base_link":
        raise ValueError("Expected body twist")
    p, q = pose.pose.position, pose.pose.orientation
    if abs(q.x) + abs(q.y) > 1e-6 or abs(q.z*q.z + q.w*q.w - 1) > 1e-5:
        raise ValueError("Expected planar unit quaternion")
    yaw = 2 * math.atan2(q.z, q.w)
    v = odom.twist.twist.linear
    vx = math.cos(yaw) * v.x - math.sin(yaw) * v.y
    vy = math.sin(yaw) * v.x + math.cos(yaw) * v.y
    n = len(people.id)
    if (len(set(people.id)) != n or len(people.radius) != n
            or len(people.linear) != 3*n or len(people.position) != 3*n):
        raise ValueError("Inconsistent pedestrian frame")
    roster = {str(key): [*people.position[3*i:3*i+2], *people.linear[3*i:3*i+2], people.radius[i]]
              for i, key in enumerate(people.id)}
    return dict(frame="map", stamp=stamp(pose.header.stamp), people=roster,
                robot=[p.x, p.y, vx, vy, yaw, odom.twist.twist.angular.z])


def probe(request, reply):
    # Test the wire types against synthetic data, including the ROS float32 radius.
    if not request["contract"].startswith("fixture-gazebo-"):
        raise ValueError("Offline codec only")
    if request["op"] == "reset":
        start = roundtrip(LockstepStart.Request(driven=True, ungated=False))
        reset = roundtrip(ResetEpisode.Request(world="fixture", seed=request["seed"]))
        episode = roundtrip(EpisodeRecord(episode_id=int(reply["episode"]), seed=reset.seed))
        if not start.driven or start.ungated or episode.seed != request["seed"]:
            raise ValueError("Lifecycle codec mismatch")
        reply.update(episode=str(episode.episode_id), seed=episode.seed)
    elif request["op"] == "step":
        cmd = Twist()
        cmd.linear.x, cmd.angular.z = request["velocity"]
        cmd = roundtrip(cmd)
        advance = roundtrip(LockstepAdvance.Request(seconds=request["ticks"] * .01))
        if [cmd.linear.x, cmd.angular.z] != request["velocity"] or advance.seconds != .1:
            raise ValueError("Action codec mismatch")
    else:
        raise ValueError("Unknown operation")
    clock = Clock()
    clock.clock.sec, clock.clock.nanosec = divmod(reply["clock"], 10**9)
    reply["clock"] = stamp(roundtrip(clock).clock)
    for frame in reply["frames"]:
        pose, odom, people = PoseStamped(), Odometry(), PedestrianFrame()
        pose.header.frame_id = frame["frame"]
        pose.header.stamp.sec, pose.header.stamp.nanosec = divmod(frame["stamp"], 10**9)
        odom.header = people.header = pose.header
        odom.child_frame_id = "base_link"
        x, y, vx, vy, yaw, omega = frame["robot"]
        pose.pose.position.x, pose.pose.position.y = x, y
        pose.pose.orientation.z = math.sin(yaw / 2)
        pose.pose.orientation.w = math.cos(yaw / 2)
        v = odom.twist.twist.linear
        v.x = math.cos(yaw)*vx + math.sin(yaw)*vy
        v.y = -math.sin(yaw)*vx + math.cos(yaw)*vy
        odom.twist.twist.angular.z = omega
        for name, (px, py, dx, dy, radius) in frame["people"].items():
            people.id.append(int(name))
            people.position.extend([px, py, 0.])
            people.linear.extend([dx, dy, 0.])
            people.radius.append(radius)
        frame.update(sample(roundtrip(pose), roundtrip(odom), roundtrip(people)))
    return reply


if __name__ == "__main__":
    print(json.dumps([probe(**pair) for pair in json.load(sys.stdin)], allow_nan=False))
