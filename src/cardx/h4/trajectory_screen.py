"""Frozen V2 analytic examples. No simulator, policy, preference fitting or ranking."""
from functools import lru_cache
from types import MappingProxyType
from hashlib import sha256
import json

from cardx.environment_profile import environment_contract, H15, h15_configuration
from cardx.event_reward import CanonicalEvents
from cardx.h4.composer import compose_modular_reward, composer_source_digest, registry_digest, fixed_task_contract_digest
from cardx.h4.contracts import parse_modular_spec

GAMMA = .99
CLIP_MAX = .25


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def motion(profile):
    contract = environment_contract(profile)
    cfg = h15_configuration() if profile == H15 else dict(robot_max_speed_m_s=1., time_step_s=.25)
    if cfg["robot_max_speed_m_s"] * cfg["time_step_s"] != CLIP_MAX:
        raise ValueError("Requalify motion bound")
    return dict(contract=contract, fixed_goal=True, speed=cfg["robot_max_speed_m_s"],
                dt=cfg["time_step_s"], exclusive_clip_max=CLIP_MAX)


def _path(steps, distance, end, wait=0):
    def obs(x, speed):
        return (-4.+x, 0., speed, 0., 4., 0., .3, 1.) + (0.,)*108

    pre = obs(0., 0.)
    for i in range(1, steps+1):
        last = i == steps
        success = last and end in ("goal", "both")
        hit = last and end in ("hit", "both")
        timeout = last and end == "timeout"
        speed = distance * 4 if i > wait else 0.
        nxt = obs(max(i-wait, 0)*distance, speed)
        events = CanonicalEvents(success, hit, False, timeout, success or hit, timeout,
                                 1., hit, success and not hit)
        yield pre, (speed, 0.), nxt, events
        pre = nxt


@lru_cache(maxsize=1)
def examples():
    return MappingProxyType({name: tuple(_path(*args)) for name, args in {
        "safe": (31, .25, "goal"), "slow": (62, .125, "goal"),
        "wait_then_go": (35, .25, "goal", 4), "collision": (1, .25, "hit"),
        "late_collision": (30, .25, "hit"), "both": (31, .25, "both"),
        "freeze": (200, 0., "timeout"), "timeout": (200, .025, "timeout")
    }.items()})


@lru_cache(maxsize=1)
def screen_id():
    rows = {k: [(a, b, c, e.to_dict()) for a, b, c, e in path] for k, path in examples().items()}
    return digest(dict(rows=rows, gamma=GAMMA, composer=composer_source_digest(), registry=registry_digest(),
                       fixed_task=fixed_task_contract_digest(), veto=["collision", "freeze"], reference="safe", continuation=0))


def screen(proposal):
    spec = parse_modular_spec(proposal, allow_parent_metadata=False)
    for term in spec.components:
        if term.component == "progress_clip@1" and term.params["clip_m"] >= CLIP_MAX:
            raise ValueError("clip_m must be below 0.25")
        if term.params.get("floor_m", 0.) != 0.:
            raise ValueError("floor_m must be zero")
    scores = {}
    for name, path in examples().items():
        scores[name] = sum(GAMMA**i * compose_modular_reward(*row, spec=spec)[0]
                           for i, row in enumerate(path))
    veto = [k for k in ("collision", "freeze") if scores[k] >= scores["safe"]]
    return dict(screen_sha256=screen_id(), spec_sha256=spec.content_digest(), scores=scores,
                veto=veto, timeout_continuation=0, diagnostic_only=["slow", "wait_then_go",
                "late_collision", "both", "timeout"])
