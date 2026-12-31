"""Align observed controller outputs to native samples without driving ROS."""
from cardx.gazebo import TICK_NS, TICKS, require, vector
from cardx.scenarios import canonical_digest


def synchronize(request, capture):
    """One gated transaction with buffers drained before dispatch."""
    token = canonical_digest(request)
    reset = request["op"] == "reset"
    start, end = capture["before"], capture["clock"]
    require(capture["request_sha256"] == token and capture["command_count"] == 1)
    require(capture["command_token"] == token)
    require(all(s["episode"] == capture["episode"] and s["command_token"] == token for s in capture["human"]))
    if reset and "reset_ticks" in capture:
        n = capture["reset_ticks"]
        require(type(n) is int and 1 <= n <= TICKS and end-start == n*TICK_NS)
        require(capture["command_ns"] == end-TICK_NS)
    else:
        require(capture["command_ns"] == (end if reset else start))
    require(len(capture["commands"]) == 1)
    command, = capture["commands"]
    require(command["stamp"] == capture["command_ns"])
    require(vector(command["velocity"], 2) == vector([0., 0.] if reset else request["velocity"], 2))
    require(len(capture["native"]) == (1 if reset else TICKS))
    limited = capture["outputs"]
    require(limited and all(a["stamp"] < b["stamp"] for a, b in zip(limited, limited[1:])))
    require(limited[0]["stamp"] == capture["command_ns"] and limited[-1]["stamp"] <= end)
    require(all(capture["command_ns"] <= o["stamp"] <= end for o in capture["overlaps"]))
    rows = []
    cursor = 0
    for sample in capture["native"]:
        now = sample["stamp"]
        while cursor+1 < len(limited) and limited[cursor+1]["stamp"] <= now:
            cursor += 1
        require(sample["command_token"] == token)
        require(0 <= now-limited[cursor]["stamp"] <= 2*TICK_NS)
        alarm = any(now-TICK_NS < o["stamp"] <= now or (now == start+TICK_NS and o["stamp"] == start)
                    for o in capture["overlaps"])
        rows.append(dict(sample, limited=limited[cursor]["velocity"],
                         arena_overlap=alarm))
    return dict(capture, native=rows, stamped_command=command["velocity"])


class Transcript:
    """Read-only replay of raw G2 captures. Never a live grant."""
    offline = True

    def __init__(self, captures):
        self.captures = iter(captures)

    def transaction(self, request):
        return synchronize(request, next(self.captures))

    def close(self):
        self.captures = iter(())
