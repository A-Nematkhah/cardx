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


def alignment(before, settled, people):
    tick = 10_000_000
    check(0 <= settled-before <= 9*tick and before % tick == settled % tick == 0)
    extra = (-settled//tick-1) % 5 if people else 0
    check(settled-before + (extra+1)*tick <= 10*tick)
    return extra


def held_ticks(obs, token, before, after, scene):
    """Reconcile the sensor warmup inside the paid reset, before the new episode sample."""
    delta = after-before
    check(0 <= delta <= 90000000 and delta % 10000000 == 0)
    check(not obs.overlaps and not obs.commands)
    native = obs.native.drain()
    people = obs.people.drain()
    check(len(native) == delta//10000000)
    for i, row in enumerate(native, 1):
        check(row["complete"] is True and row["command_token"] == token)
        check(row["stamp"] == before+i*10000000 and row["dt"] == 10000000)
        expected = native[0] if "scenario" in scene else scene
        check(row["shapes"] == expected["shapes"] and row["colliders"] == expected["colliders"])
        for a, b in row["pairs"]:
            check(a in row["shapes"] or b in row["shapes"])
            other = b if a in row["shapes"] else a
            check(other in row["shapes"] or row["colliders"][str(other)]["kind"] == "ground")
        check(len(row["wheels"]) == 4 and all(abs(v) < 1e-5 for v in row["wheels"].values()))
    for frame in people:
        check(frame["episode"] == "pending" and frame["command_token"] == token)
        check(before < frame["stamp"] <= after and frame["frame"] == "map")
        robot = native[(frame["stamp"]-before-1)//10000000]["robot"]
        x, y = (a+b for a,b in zip(robot[:2], scene["map_translation"]))
        for side in ("before", "after"):
            for person in frame[side].values():
                check(math.dist([x,y], person[:2]) > math.hypot(.229,.207795)+person[4])
    check(all(before < t <= after for t in obs.clocks))
    check(all(before <= m["stamp"] <= after and m["velocity"] == [0.,0.] for m in obs.outputs))
    obs.clocks, obs.outputs, obs.pose = [], [], None
    if native and "scenario" in scene:
        obs.held_identity = {k: native[0][k] for k in ("model", "model_name", "shapes", "colliders")}
    return len(native)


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
        self.startup_clock = None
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
        if getattr(self.owner, "session_uid", None) is not None:
            check(req.get("session") == self.owner.session_uid)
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
        if self.sequence == 1 and self.startup_clock is not None:
            check(reset and self.owner.idle_clock() == self.startup_clock)
            self.owner.lease.credit.assert_idle(self.startup_clock)
        self.owner.consume_dispatch(token)
        obs = self.obs
        if self.sequence == 1 and self.startup_clock is None:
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
            self.wait(self.driven)
            settled = self.owner.idle_clock()
            extra = alignment(before, settled, self.owner.scene.get("humans"))
            if extra:
                seconds = extra*.01
                moved = self.call(self.advance, LockstepAdvance.Request(seconds=seconds)).advanced
                check(math.isfinite(moved) and abs(moved-seconds) < 1e-10)
                settled += extra*10000000
                self.wait(lambda: self.driven() and obs.clocks and obs.clocks[-1] == settled)
                check(self.owner.idle_clock() == settled)
            warmup = held_ticks(obs, token, before, settled, self.owner.scene)
        else:
            check(before == self.clock and not (obs.commands or obs.outputs or obs.overlaps or obs.clocks))
        self.mark(token, self.episode)
        msg = Twist()
        msg.linear.x, msg.angular.z = map(float, velocity)
        self.owner.guard()
        self.cmd.publish(msg)
        self.wait(lambda: obs.commands)
        check(len(obs.commands) == 1 and obs.commands[0]["velocity"] == velocity)
        if reset:
            check(obs.commands[0]["stamp"] == settled)
            fresh = self.call(self.advance, LockstepAdvance.Request(seconds=.01)).advanced
            check(math.isfinite(fresh) and abs(fresh-.01) < 1e-10)
        else:
            check(obs.commands[0]["stamp"] == before)
            advanced = self.call(self.advance, LockstepAdvance.Request(seconds=.1)).advanced
            check(math.isfinite(advanced) and abs(advanced-.1) < 1e-10)
        self.wait(lambda: self.driven() and obs.clocks and obs.outputs and
                  obs.pose == obs.clocks[-1] == ns(obs.status.tick) and
                  obs.pose == (settled+10000000 if reset else before+100000000))
        idle = [self.owner.idle_clock(), self.owner.idle_clock()]
        packet = obs.take()
        check(idle == [packet["clock"]]*2 and packet["episode"] == self.episode)
        packet.update(request_sha256=token, before=before, idle_clocks=idle,
                      physics=self.owner.loaded_physics(), scene_sha256=digest(self.owner.scene),
                      drive_sha256=digest(self.owner.observed_drive()))
        if reset:
            if warmup and "scenario" in self.owner.scene:
                check(all(packet["native"][0][k] == v for k,v in obs.held_identity.items()))
            packet.update(reset_ticks=warmup+1, previous_episode=previous, accepted=True, reset_token=token)
            packet["controller_cleared"] = self.owner.verify_clear(packet)
        else:
            packet["advanced_ns"] = round(advanced*1e9)
        self.owner.guard()
        self.owner.finish_dispatch(token, warmup+1 if reset else 10)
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
