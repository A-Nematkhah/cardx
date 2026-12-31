"""Architecture A V2. One offline generation, no worker or transport capability."""

from copy import deepcopy

from cardx.environment_profile import H10
from cardx.h2.contracts import DEV_EPISODES, VERIFY_EPISODES, HARM_STOP_UNSAFE, feasible_task_a, priority_key
from cardx.h4.trajectory_screen import CLIP_MAX, digest, motion, screen, screen_id
from cardx.integrated.literature import ARCH_A_V2, SLOTS, architecture_a, canonical_population, task_packet

from cardx.integrated.seed_blocks import allocation

VERSION = ARCH_A_V2
# Each pair is cumulative own age and number of recipients, including passive looks.
SCHEDULES = {
    "short": ((50000, 3),),
    "pilot": ((50000, 3), (100000, 3)),
    "full": ((50000, 3), (100000, 3), (300000, 1)),
    "calibration": ((50000, 3), (100000, 3), (300000, 3)),
    "thin3": ((50000, 3), (100000, 2), (300000, 1)),
}
LIMITS = dict(training=510000, updates=850000, evaluation=44000, reconstruction=1800)
PREFIX = 10000


def stage_cost(count, delta, warmup=0, *, matched=True):
    return {
        "committed_training": count * delta,
        "physical_training_interactions": count * delta + warmup,
        "attempted_gradient_updates": count * (count if matched else 1) * delta,
    }


def profile(method="Im", schedule="pilot", block=1, environment=H10):
    if method not in ("Im", "Pm", "I1", "P1") or not isinstance(schedule, str) or schedule not in SCHEDULES:
        raise ValueError("Unsupported method or schedule")
    return dict(
        version=VERSION,
        fixture_only=True,
        environment=environment,
        block_id=block,
        seeds=allocation(environment, block),
        motion=motion(environment),
        method=method,
        schedule=schedule,
        stages=[list(x) for x in SCHEDULES[schedule]],
        transform="RAW",
        screen_sha256=screen_id(),
        generations=1,
        max_requests=0,
        common_warmup=PREFIX,
        development=DEV_EPISODES,
        verification=VERIFY_EPISODES if schedule in ("thin3", "full") else 0,
    )


def validate(cfg):
    if not isinstance(cfg, dict) or not {"method", "schedule", "block_id", "environment"} <= cfg.keys():
        raise ValueError("Missing V2 profile fields")
    template = profile(cfg["method"], cfg["schedule"], cfg["block_id"], cfg["environment"])
    if digest(template) != digest(cfg):
        raise ValueError("Invalid offline V2 binding")
    return template


def packet(cfg):
    cfg = validate(cfg)
    msg = task_packet(dict(architecture_a(cfg["block_id"]), environment=cfg["environment"]))
    msg.update(
        version=VERSION,
        motion=cfg["motion"],
        stages=cfg["stages"],
        instruction="Fixed offline triplet. No generation or repair.",
        grammar="Positive weights. Inclusive bounds except clip_m < 0.25. floor_m = 0.",
    )
    clip = dict(minimum=0.01, exclusiveMaximum=CLIP_MAX)
    msg["components"]["progress_clip@1"]["params"]["clip_m"] = clip
    item = msg["schema"]["$defs"]["reward"]["properties"]["components"]["items"]
    item["allOf"] = [
        {
            "if": {"properties": {"component": {"const": name}}},
            "then": {"properties": {"params": {"required": [key], "properties": {key: rule}}}},
        }
        for name, key, rule in (
            ("progress_clip@1", "clip_m", dict(type="number", **clip)),
            ("clearance_linear@1", "floor_m", {"const": 0}),
        )
    ]
    return msg


def admission(cfg, triplet):
    validate(cfg)
    report = dict(input_sha256=digest(triplet), screen_sha256=screen_id(), checks={}, accepted=False)
    try:
        specs = canonical_population(triplet, semantic=True)
        for slot in SLOTS:
            report["checks"][slot] = screen(specs[slot])
        if any(row["veto"] for row in report["checks"].values()):
            raise ValueError("Unsafe ordering on frozen trajectories")
    except (ValueError, TypeError, OverflowError) as exc:
        report["reason"] = str(exc)
    else:
        report.update(accepted=True, specs=specs)
    return report


def charge(cfg, stage):
    age, m = cfg["stages"][stage]
    prior = cfg["stages"][stage - 1][0] if stage else 0
    warmup = 0 if stage else cfg["common_warmup"]
    cost = stage_cost(m, age - prior, warmup, matched=cfg["method"].endswith("m"))
    return dict(
        own=cost["committed_training"],
        training=cost["physical_training_interactions"],
        updates=cost["attempted_gradient_updates"],
        evaluation=m * cfg["development"] * 200,
        reconstruction=m * 200 if prior else 0,
        warmup=warmup,
    )


def grant(cfg, *, limits=None):
    """Planning receipt only. Never accepted by the live grant validator."""
    cfg = validate(cfg)
    limits = deepcopy(LIMITS if limits is None else limits)
    if set(limits) != set(LIMITS) or any(
        type(v) is not int or not 0 <= v <= LIMITS[k] for k, v in limits.items()
    ):
        raise ValueError("Cannot expand the V1 envelope")
    charges = [charge(cfg, i) for i in range(len(cfg["stages"]))]
    maximum = {k: sum(stage[k] for stage in charges) for k in charges[0]}
    maximum["evaluation"] += cfg["verification"] * 200
    return dict(
        profile=cfg,
        fixture_only=True,
        live_authorized=False,
        limits=limits,
        charges=charges,
        maximum=maximum,
        exceeded=sorted(k for k in limits if maximum[k] > limits[k]),
    )


def require_headroom(receipt):
    if digest(receipt) != digest(grant(receipt["profile"], limits=receipt["limits"])):
        raise ValueError("Invalid budget receipt")
    if receipt["exceeded"]:
        raise ValueError("Over budget: " + ", ".join(receipt["exceeded"]))


def incumbent(prior, feedback, decision, panel, checkpoint):
    if decision["action"] != "LOCK":
        return prior
    cid = decision["selected"]
    candidate = feedback["slots"][cid]
    row = candidate["looks"][-1]
    if (
        row["age"] != 300000
        or not feasible_task_a(row["clean"], row["unsafe"])
        or prior
        and prior["panel"] != panel
    ):
        raise ValueError("Ineligible or unmatched incumbent")
    score = [row["clean"], -row["unsafe"]]
    if prior and score <= prior["score"]:
        return prior
    return dict(
        generation=feedback["generation"],
        slot=cid,
        spec=candidate["spec"],
        sha256=candidate["sha256"],
        score=score,
        panel=panel,
        receipt=checkpoint,
    )


def decide(cfg, stage, active, panel):
    cfg = validate(cfg)
    if type(stage) is not int or not 0 <= stage < len(cfg["stages"]):
        raise ValueError("Invalid stage")
    age, count = cfg["stages"][stage]
    order = cfg["seeds"]["slot_order"]
    if (
        not isinstance(panel, dict)
        or len(active) != count
        or len(set(active)) != count
        or not set(active) <= set(SLOTS)
        or set(panel) != set(active)
    ):
        raise ValueError("Wrong active cohort")
    for x in panel.values():
        if (
            not isinstance(x, dict)
            or set(x) != {"clean", "unsafe", "episodes", "age"}
            or any(type(v) is not int or v < 0 for v in x.values())
            or x["age"] != age
            or x["episodes"] != cfg["development"]
            or x["clean"] + x["unsafe"] > x["episodes"]
        ):
            raise ValueError("Invalid development look")

    def key(cid):
        clean, unsafe = panel[cid]["clean"], panel[cid]["unsafe"]
        if cfg["schedule"] == "thin3":
            return unsafe >= HARM_STOP_UNSAFE, priority_key(clean, unsafe, order.index(cid))
        return -clean, unsafe, order.index(cid)

    ranked = sorted(active, key=key)
    eligible = [k for k in ranked if feasible_task_a(panel[k]["clean"], panel[k]["unsafe"])]
    result = dict(age=age, ranked=ranked, eligible=eligible, active_next=[], selected=None)
    harmful = [cid for cid in ranked if panel[cid]["unsafe"] >= HARM_STOP_UNSAFE]
    if cfg["schedule"] == "thin3":
        result["harmful"] = harmful
        if len(harmful) == len(active):
            return dict(result, action="ABSTAIN", reason="ALL_HARMFUL")
    elif harmful:
        return dict(result, action="HARM_STOP")
    if stage + 1 == len(cfg["stages"]):
        if not cfg["verification"]:
            return dict(result, action="OBSERVED")
        return (
            dict(result, action="LOCK", selected=eligible[0]) if eligible else dict(result, action="ABSTAIN")
        )
    n = cfg["stages"][stage + 1][1]
    if n == count:
        return dict(result, action="OBSERVE", active_next=list(active))
    if n == 1 and not eligible:
        return dict(result, action="ABSTAIN")
    return dict(result, action="PROMOTE", active_next=(eligible if n == 1 else ranked)[:n])
