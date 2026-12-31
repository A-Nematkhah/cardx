"""Join native Jackal, controller, lifecycle and HumanSim evidence before Gym sees a row."""
import math

from cardx.gazebo import RADIUS, TICKS, TICK_NS, require, vector
from cardx.scenarios import canonical_digest


def wheel_proof(commands, limited, drive):
    """Compare the observed motor targets against the drive's reported limited Twist."""
    v, w = vector(limited, 2)
    require(abs(v) <= 1.00001 and abs(w) <= 2.00001)
    radius, separation, multiplier = vector(
        [drive["wheel_radius"], drive["wheel_separation"], drive["wheel_separation_multiplier"]], 3)
    require(min(radius, separation, multiplier) > 0 and drive["publish_limited_velocity"] is True)
    expected = {f"{axle}_{side}_wheel_joint": (v + sign * w * separation * multiplier / 2) / radius
                for axle in ("front", "rear") for side, sign in (("left", -1), ("right", 1))}
    require(commands.keys() == expected.keys())
    for name, target in expected.items():
        value, = vector([commands[name]], 1)
        require(math.isclose(value, target, abs_tol=1e-5, rel_tol=1e-5))


def mannequin_proof(row, scene, people, elapsed):
    actors, bodies = row["actors"], row["bodies"]
    names = scene["actor_names"]
    require(names.keys() == people.keys() and len(set(names.values())) == len(people))
    require(actors.keys() == bodies.keys() == set(names.values()))
    require(row["colliders"] == scene["colliders"])
    ids = {k for k, v in row["colliders"].items() if v["kind"] == "human"}
    require(len(ids) == len(people))
    dx, dy = vector(scene["map_translation"], 2)
    for key, name in names.items():
        body = bodies[name]
        require(type(body["id"]) is int and str(body["id"]) in ids)
        ids.remove(str(body["id"]))
        actor = vector(actors[name], 2)
        require(math.dist(actor, vector(body["xy"], 2)) <= 1e-4)
        x, y, vx, vy, radius = vector(people[key], 5)
        require(abs(vector([body["radius"]], 1)[0] - radius) <= 1e-6)
        # Permit the skeleton's constant-velocity extrapolation between resolver ticks.
        mapped = (actor[0]+dx, actor[1]+dy)
        require(min(math.dist(mapped, (x, y)),
                    math.dist(mapped, (x+vx*elapsed, y+vy*elapsed))) <= 1e-4)


def contacts(row, scene):
    ids = row["shapes"]
    require(ids and all(type(i) is int and i > 0 for i in ids))
    require(ids == scene["shapes"] and row["model"] == scene["model"])
    require(row["model_name"] == scene["model_name"] and type(row["pairs"]) is list)
    kinds = set()
    for a, b in row["pairs"]:
        require(type(a) is int and type(b) is int and min(a, b) > 0 and a != b)
        require(a in ids or b in ids)
        if a in ids and b in ids:
            continue
        other = str(b if a in ids else a)
        name = row["names"][other]
        require(name and name == scene["colliders"][other]["name"])
        kind = scene["colliders"][other]["kind"]
        require(kind in ("ground", "obstacle", "human"))
        kinds.add(kind)
    return "human" in kinds, "obstacle" in kinds


def people_at(sample, robot, previous):
    """Sample the resolver on its own clock. Never interpolate a hidden overlap away."""
    before, after = sample["before"], sample["after"]
    require(sample["frame"] == "map" and before.keys() == after.keys())
    if previous is not None:
        require(previous.keys() == before.keys())
    distance, people = math.inf, {}
    for key in before:
        pre = vector(before[key], 7)
        post = vector(after[key], 7)
        require(pre[4] > 0 and pre[4:] == post[4:])
        if previous is not None:
            require(previous[key][4] == pre[4])
        if previous is not None:
            a = previous[key]
            x, y = a[0]-robot[0], a[1]-robot[1]
            dx, dy = pre[0]-a[0], pre[1]-a[1]
            norm = dx*dx + dy*dy
            t = max(0., min(1., -(x*dx+y*dy)/norm)) if norm else 0.
            distance = min(distance, math.hypot(x+t*dx, y+t*dy)-RADIUS-pre[4])
        for p in (pre, post):
            distance = min(distance, math.dist(robot[:2], p[:2]) - RADIUS - p[4])
        people[key] = list(post[:5])
    return people, distance if people else 15.


class EvidenceBridge:
    """One synchronous exchange per reservation. Any protocol error poisons the session."""

    def __init__(self, profile, channel, scene, drive):
        require(scene["human_dt_ns"] in (TICK_NS, 2*TICK_NS) or
                ("scenario" in scene and scene["human_dt_ns"] == 5*TICK_NS))
        self.expected_scene = scene
        self.profile, self.channel = profile, channel
        self.contract = "fixture-" + profile.identity if channel.offline else profile.identity
        self.scene, self.drive = scene, drive
        self.clock = self.episode = self.iteration = self.last_people = None
        self.seen = set()
        self.failed = False
        self.seq = 0

    def close(self):
        self.failed = True
        self.channel.close()

    def exchange(self, request):
        require(not self.failed)
        self.failed = True
        self.seq += 1
        require(request["sequence"] == self.seq and request["contract"] == self.contract)
        reset = request["op"] == "reset"
        require(reset or (request["op"] == "step" and request["episode"] == self.episode
                          and self.clock is not None and request["start"] == self.clock
                          and request["ticks"] == TICKS))
        token = canonical_digest(request)
        packet = self.channel.transaction(request)
        require(packet["request_sha256"] == token and packet["physics"] == "gz-physics7-dartsim")
        require(packet["scene_sha256"] == canonical_digest(self.expected_scene))
        require(packet["drive_sha256"] == canonical_digest(self.drive))
        end = packet["clock"]
        require(type(end) is int and end >= 0 and packet["idle_clocks"] == [end, end])
        require(all(type(t) is int for t in packet["idle_clocks"]))
        require(type(packet["fresh_pose_ns"]) is int and type(packet["command_ns"]) is int)
        require(packet["driven"] is True and packet["gated"] is True)
        episode = packet["episode"]
        require(type(episode) is str and episode and packet["lifecycle"] == "RUNNING")
        require(packet["world"] == self.scene["world"] and packet["fresh_pose_ns"] == end)
        require(type(packet["command_count"]) is int and packet["command_count"] == 1 and packet["command_token"] == token)
        rows = packet["native"]
        require(len(rows) == (1 if reset else TICKS))
        if reset:
            require(episode not in self.seen and packet["previous_episode"] == self.episode)
            require(type(packet["seed"]) is int and packet["seed"] == request["seed"] and packet["controller_cleared"] is True)
            require(packet["accepted"] is True and packet["reset_token"] == token)
            self.seen.add(episode)
            self.last_people = None
            self.human_tick = None
            self.iteration = None
            action = [0., 0.]
        else:
            require(episode == self.episode and packet["before"] == self.clock)
            require(end - self.clock == TICKS*TICK_NS and packet["advanced_ns"] == TICKS*TICK_NS)
            action = request["velocity"]
        require(vector(packet["stamped_command"], 2) == vector(action, 2))
        if reset and not self.channel.offline:
            require("reset_ticks" in packet)
        expected_reset = end-TICK_NS if "reset_ticks" in packet else end
        require(packet["command_ns"] == (expected_reset if reset else self.clock))
        samples = packet["human"]
        if reset and "scenario" in self.expected_scene:
            from cardx.g2_scene import bind_reset
            self.scene = bind_reset(self.expected_scene, rows[0], samples)
        require(len({s["stamp"] for s in samples}) == len(samples))
        by_stamp = {s["stamp"]: s for s in samples}
        frames = []
        lo_x, lo_y, hi_x, hi_y = vector(self.scene["bounds"], 4)
        require(lo_x < hi_x and lo_y < hi_y and self.scene["interior_obstacles"] == [])
        previous_limited = [0., 0.] if reset else self.limited
        for i, row in enumerate(rows):
            stamp = end - (len(rows)-1-i)*TICK_NS
            require(type(row["stamp"]) is int and row["stamp"] == stamp and row["complete"] is True and row["dt"] == TICK_NS)
            require(type(row["iteration"]) is int and (self.iteration is None
                                                       or row["iteration"] == self.iteration + 1))
            self.iteration = row["iteration"]
            require(row["command_token"] == token)
            wheel_proof(row["wheels"], row["limited"], self.drive)
            if reset:
                require(max(map(abs, row["limited"])) < 1e-5)
            elif i == 0:
                # A new command echo with unchanged wheel targets is insufficient.
                for old, requested, measured in zip(previous_limited, action, row["limited"]):
                    if abs(requested-old) > 1e-5:
                        require((measured-old)*(requested-old) > 0 and
                                abs(requested-measured) < abs(requested-old))
            self.limited = row["limited"]
            robot = list(vector(row["robot"], 6))
            dx, dy = vector(self.scene["map_translation"], 2)
            robot[0] += dx
            robot[1] += dy
            x, y = robot[:2]
            wall = min(x-lo_x, y-lo_y, hi_x-x, hi_y-y) - RADIUS
            native_human, native_wall = contacts(row, self.scene)
            if self.profile.count and stamp in by_stamp:
                sample = by_stamp.pop(stamp)
                require(type(sample["stamp"]) is int and type(sample["tick"]) is int)
                require(sample["dt"] == self.scene["human_dt_ns"] and sample["episode"] == episode)
                require(self.human_tick is None or (sample["tick"] == self.human_tick + 1
                        and stamp == self.human_stamp + sample["dt"]))
                self.human_tick, self.human_stamp = sample["tick"], stamp
                self.last_people, pre = people_at(sample, robot, self.last_people)
                self.goals = {k: v[5:] for k, v in sample["after"].items()}
            elif self.profile.count:
                require(self.last_people is not None and 0 < stamp-self.human_stamp < self.scene["human_dt_ns"])
                pre = 15.
            else:
                self.last_people, self.goals, pre = {}, {}, 15.
            require(len(self.last_people) == self.profile.count)
            mannequin_proof(row, self.scene, self.last_people,
                            (stamp-self.human_stamp)/1e9 if self.last_people else 0.)
            require(type(row["arena_overlap"]) is bool)
            frames.append(dict(frame="map", episode=episode, stamp=stamp, fresh=True, robot=robot,
                               people=self.last_people, goal=self.scene["goal"], obstacle_gap=wall,
                               human_contact=native_human, obstacle_contact=native_wall,
                               arena_overlap=row["arena_overlap"], pre_resolution_gap=pre))
        require(not by_stamp and (not self.profile.count or self.human_stamp == end))
        if reset:
            start = dict(robot=robot[:2] + [robot[4]], goal=self.scene["goal"],
                         people=self.last_people, goals=self.goals, seed=request["seed"])
            from cardx.g2_scene import verify_start
            verify_start(self.scene, start)
        self.clock, self.episode = end, episode
        self.failed = False
        return dict(request_sha256=token, paused=True, native_dart=True, complete=True,
                    applied_once=True, reset_verified=reset, seed=packet.get("seed"),
                    episode=episode, clock=end, frames=frames)
