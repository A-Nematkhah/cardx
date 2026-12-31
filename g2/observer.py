"""Receive-only Jazzy callback adapter for the G2 transaction consumer."""
from pathlib import Path
import json
import os

from arena_robots_msgs.msg import CollisionEvents
from arena_runtime_msgs.msg import EpisodeRecord, LockstepStatus
from geometry_msgs.msg import TwistStamped, PoseStamped
from rosgraph_msgs.msg import Clock
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data


def ns(stamp):
    return stamp.sec * 10**9 + stamp.nanosec


def witness():
    token, episode = Path(os.environ["CARDX_G2_TRANSACTION"]).read_text(encoding="ascii").split()
    if len(token) != 64 or set(token) - set("0123456789abcdef"):
        raise ValueError("Invalid command token")
    return token, episode


def twist(message):
    v, w = message.twist.linear, message.twist.angular
    if any((v.y, v.z, w.x, w.y)):
        raise ValueError("Non-planar Jackal command")
    return dict(stamp=ns(message.header.stamp), velocity=[v.x, w.z], token=witness()[0])


class Tail:
    """Read only rows produced after a settled boundary, with no silent truncation."""
    def __init__(self, name):
        self.path = Path(os.environ[name])
        self.fd = self.path.open("rb")
        self.fd.seek(0, 2)
        self.identity = os.fstat(self.fd.fileno()).st_ino

    def drain(self):
        stat = self.path.stat()
        if stat.st_ino != self.identity or stat.st_size < self.fd.tell():
            raise RuntimeError("Witness file replaced")
        raw = self.fd.read(2**20)
        if len(raw) == 2**20 or (raw and not raw.endswith(b"\n")):
            raise RuntimeError("Partial or oversized witness interval")
        return [json.loads(line) for line in raw.splitlines()]

    def close(self):
        self.fd.close()


class Observer:
    def __init__(self, node):
        self.native = Tail("CARDX_G2_NATIVE_LOG")
        self.people = Tail("CARDX_G2_PEOPLE_LOG")
        self.clocks, self.commands, self.outputs, self.overlaps = [], [], [], []
        self.status = self.episode = self.pose = None
        env = "/arena/env_0/arena_env_node"
        robot = env + "/jackal"
        drive = robot + "/jackal_velocity_controller"
        retained = QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.handles = []
        for cls, topic, handler, qos in (
            (Clock, "/clock", lambda m: self.clocks.append(ns(m.clock)), qos_profile_sensor_data),
            (TwistStamped, drive+"/cmd_vel", lambda m: self.commands.append(twist(m)), 20),
            (TwistStamped, drive+"/cmd_vel_out", lambda m: self.outputs.append(twist(m)), 20),
            (PoseStamped, robot+"/pose", lambda m: setattr(self, "pose", ns(m.header.stamp)), qos_profile_sensor_data),
            (CollisionEvents, robot+"/collision_events", self.collision, 20),
            (EpisodeRecord, env+"/state/episode", lambda m: setattr(self, "episode", m), retained),
            (LockstepStatus, "/arena/state/lockstep", lambda m: setattr(self, "status", m), retained),
        ):
            self.handles.append(node.create_subscription(cls, topic, handler, qos))

    def collision(self, msg):
        for e in msg.events:
            self.overlaps.append(dict(stamp=ns(msg.header.stamp), kind=e.kind, obstacle=e.obstacle_id))

    def take(self):
        status, ep = self.status, self.episode
        if not (ep and status and self.commands and self.clocks and self.pose == self.clocks[-1]
                and ep.outcome_state == EpisodeRecord.RUNNING and status.active and status.driven
                and not status.ungated and not status.paused and not status.pending
                and self.clocks == sorted(self.clocks)):
            raise RuntimeError("No fresh, completed driven transaction")
        token, episode = witness()
        if episode != str(ep.episode_id) or any(m["token"] != token for m in self.commands+self.outputs):
            raise RuntimeError("Stale transaction callback")
        result = dict(command_token=token, episode=str(ep.episode_id), world=ep.world, seed=ep.seed, lifecycle="RUNNING",
                      driven=status.driven, gated=not status.ungated, clock=self.clocks[-1],
                      fresh_pose_ns=self.pose, commands=self.commands, command_count=len(self.commands),
                      outputs=self.outputs, overlaps=self.overlaps, native=self.native.drain(),
                      human=self.people.drain(), command_ns=self.commands[0]["stamp"])
        self.pose = None
        self.clocks, self.commands, self.outputs, self.overlaps = [], [], [], []
        return result

    def close(self):
        self.native.close()
        self.people.close()
