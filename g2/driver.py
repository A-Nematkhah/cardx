"""Jazzy transaction driver for a supervisor-owned, isolated G2 graph only."""
import hashlib
import json
import math
import os
from pathlib import Path
import time

from arena_runtime_msgs.srv import LockstepStart, LockstepAdvance, ResetEpisode
from geometry_msgs.msg import Twist
from observer import Observer, ns


def digest(obj):
    return hashlib.sha256(json.dumps(obj, allow_nan=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def check(ok):
    if not ok:
        raise RuntimeError("Unverified G2 transaction")


class Driver:
    """No standalone ROS entry point. The parent must own the graph and each reservation."""
    def __init__(self, owner):
        self.owner = owner
        owner.guard()
        self.node = owner.node
        self.obs = Observer(self.node)
        env = "/arena/env_0/arena_env_node"
        base = "/arena/sim_lifecycle/lockstep/"
        self.start = self.node.create_client(LockstepStart, base+"start")
        self.advance = self.node.create_client(LockstepAdvance, base+"advance")
        self.reset = self.node.create_client(ResetEpisode, env+"/lifecycle/reset_episode")
        self.cmd = self.node.create_publisher(Twist, env+"/jackal/cmd_vel", 10)
        self.episode = self.clock = None
        self.sequence = 0
        self.failed = False

    def wait(self, predicate):
        while True:
            self.owner.guard()
            if time.monotonic() >= self.deadline:
                raise TimeoutError("G2 transaction timed out")
            if predicate():
                return
            self.owner.spin_once(.02)

    def call(self, client, message):
        self.wait(client.service_is_ready)
        future = client.call_async(message)
        self.wait(future.done)
        reply = future.result()
        check(reply and reply.success)
        return reply

    def driven(self):
        s = self.obs.status
        return s and s.active and s.driven and not (s.paused or s.ungated or s.pending)

    def mark(self, token, episode):
        marker = Path(os.environ["CARDX_G2_TRANSACTION"])
        tmp = marker.with_suffix(".pending")
        with tmp.open("x", encoding="ascii") as f:
            f.write(f"{token} {episode}\n")
        tmp.replace(marker)

    def exchange(self, req):
        check(not self.failed)
        self.failed = True
        self.deadline = time.monotonic()+25
        self.sequence += 1
        token = digest(req)
        check(req["contract"] == self.owner.contract and req["sequence"] == self.sequence)
        check(req["op"] in ("reset", "step"))
        reset = req["op"] == "reset"
        velocity = [0., 0.] if reset else req["velocity"]
        check(len(velocity) == 2 and all(type(v) in (float, int) and math.isfinite(v)
              and abs(v) <= limit for v, limit in zip(velocity, (1., 2.))))
        if reset:
            check(type(req["seed"]) is int and req["seed"] in self.owner.seeds)
        else:
            check(self.clock is not None and self.clock == req["start"] and
                  self.episode == req["episode"] and req["ticks"] == 10)
        self.owner.consume_dispatch(token)
        obs = self.obs
        if self.sequence == 1:
            self.call(self.start, LockstepStart.Request(driven=True, ungated=False))
        self.wait(self.driven)
        self.wait(lambda: self.cmd.get_subscription_count() == 1)
        before = self.owner.idle_clock()
        previous = self.episode
        if reset:
            prior = obs.episode.episode_id if obs.episode else None
            self.mark(token, "pending")
            self.call(self.reset, ResetEpisode.Request(world=self.owner.scene["world"], seed=req["seed"]))
            self.wait(lambda: obs.episode and obs.episode.episode_id != prior and
                      obs.episode.outcome_state == obs.episode.RUNNING)
            check(obs.episode.seed == req["seed"] and obs.episode.world == self.owner.scene["world"])
            self.episode = str(obs.episode.episode_id)
        else:
            check(before == self.clock and not (obs.commands or obs.outputs or obs.overlaps or obs.clocks))
        self.mark(token, self.episode)
        msg = Twist()
        msg.linear.x, msg.angular.z = map(float, velocity)
        self.owner.guard()
        self.cmd.publish(msg)
        self.wait(lambda: obs.commands)
        check(len(obs.commands) == 1 and obs.commands[0]["velocity"] == velocity)
        if not reset:
            check(obs.commands[0]["stamp"] == before)
            advanced = self.call(self.advance, LockstepAdvance.Request(seconds=.1)).advanced
            check(math.isfinite(advanced) and abs(advanced-.1) < 1e-10)
        self.wait(lambda: self.driven() and obs.clocks and obs.outputs and
                  obs.pose == obs.clocks[-1] == ns(obs.status.tick) and
                  (reset or obs.pose == before+100000000))
        idle = [self.owner.idle_clock(), self.owner.idle_clock()]
        packet = obs.take()
        check(idle == [packet["clock"]]*2 and packet["episode"] == self.episode)
        packet.update(request_sha256=token, before=before, idle_clocks=idle,
                      physics=self.owner.loaded_physics(), scene_sha256=digest(self.owner.scene),
                      drive_sha256=digest(self.owner.observed_drive()))
        if reset:
            packet.update(previous_episode=previous, accepted=True, reset_token=token,
                          controller_cleared=self.owner.verify_clear(packet))
        else:
            packet["advanced_ns"] = round(advanced*1e9)
        self.owner.guard()
        self.owner.finish_dispatch(token, 1 if reset else 10)
        self.clock = packet["clock"]
        self.failed = False
        return packet

    def serve(self, source, sink):
        try:
            while raw := source.readline(4096):
                check(raw.endswith(b"\n") and len(raw) < 4096)
                packet = self.exchange(json.loads(raw))
                sink.write(json.dumps(packet, allow_nan=False, separators=(",", ":")).encode()+b"\n")
                sink.flush()
        finally:
            self.obs.close()
            self.owner.close()
