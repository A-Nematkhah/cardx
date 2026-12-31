"""Bounded development-only projection. No transport, result files or verification inputs."""

import json

from cardx.h4.composer import compose_modular_reward
from cardx.h4.contracts import parse_modular_spec
from cardx.h4.trajectory_screen import examples
from cardx.integrated.architecture_a import SLOTS, packet
from cardx.integrated.contracts import H5Error

MAX_INPUT = 10_000

CHAT_FRAMING_TOKENS = 256


def byte_token_upper_bound(prompt):
    """UTF-8 bytes plus a fixed chat-framing allowance. Valid because BPE tokens are non-empty."""
    if not isinstance(prompt, str) or not prompt:
        raise H5Error("Prompt is empty")
    return len(prompt.encode("utf-8")) + CHAT_FRAMING_TOKENS


def fixture_stats(spec, panel):
    """Illustrative development episodes. Outcomes are mutually exclusive in this fixture."""
    from collections import Counter

    counts = Counter(safe=panel["clean"], collision=panel["unsafe"])
    counts["timeout"] = panel["episodes"] - sum(counts.values())
    sums = {t.component: 0.0 for t in spec.components}
    n = 0
    for name, count in counts.items():
        if not count:
            continue
        for row in examples()[name]:
            _, values = compose_modular_reward(*row, spec=spec)
            n += count
            for key in sums:
                sums[key] += count * values["w::" + key]
    return dict(
        timeout=counts["timeout"], steps=n, mean_weighted={k: round(v / n, 8) for k, v in sums.items()}
    )


def reflection(generation, triplet, stages, ages):
    """Project allowlisted fields only. Missing observations never become zero scores."""
    slots = {}
    for cid in SLOTS:
        spec = parse_modular_spec(triplet[cid], allow_parent_metadata=False)
        looks = []
        for stage in stages:
            row = stage["panel"].get(cid)
            if row is not None:
                looks.append(
                    dict(
                        age=row["age"],
                        clean=row["clean"],
                        unsafe=row["unsafe"],
                        episodes=row["episodes"],
                        **(stage["telemetry"][cid] if "telemetry" in stage else fixture_stats(spec, row)),
                    )
                )
        reason = "not_promoted" if len(looks) < len(stages) else stages[-1]["decision"]["action"]
        slots[cid] = dict(
            spec=spec.to_dict(),
            sha256=spec.content_digest(),
            looks=looks,
            missing=[dict(age=age, reason=reason) for age in ages[len(looks) :]],
        )
    last = stages[-1]["decision"]
    ref = last["selected"] or last["ranked"][0]
    return dict(
        generation=generation,
        slots=slots,
        reference=ref,
        reference_status="eligible" if last["selected"] else "failed",
    )


def message(cfg, history, *, limit=MAX_INPUT, parent_only=False, rejection=None, jackal_fixture=False):
    if type(limit) is not int or not 1 <= limit <= MAX_INPUT or len(history) > 2:
        raise ValueError("Invalid input allowance or history")
    task = packet(cfg)
    if jackal_fixture:
        from cardx.gazebo_fixture import describe
        describe(task)
    task["instruction"] = (
        "Return only one JSON object matching schema, with three semantically distinct rewards. "
        "Compare previous feedback at common ages. Improve weaknesses without inventing missing outcomes. "
        "Component means cover observed steps. Use exactly the listed parameters or {} for no parameters."
    )
    task["screen"] = (
        "Discount 0.99, zero continuation. Safe success must strictly beat both immediate "
        "collision and frozen timeout. Slow, wait-then-go, late collision, simultaneous "
        "success/collision and moving timeout are diagnostic only."
    )
    task["components"]["progress_clip@1"]["params"]["clip_m"] = "[0.01,0.25)"
    if rejection:
        task["previous_rejection"] = rejection
    recent = history[-1] if history else None
    if recent and parent_only and recent["slots"]:
        key = recent["reference"]
        recent = {**recent, "slots": {key: recent["slots"][key]}}
    older = {}
    if len(history) == 2 and not parent_only:
        for cid, item in history[0]["slots"].items():
            last = item["looks"][-1]
            older[cid] = dict(
                sha256=item["sha256"], **{k: last[k] for k in ("age", "clean", "unsafe", "timeout")}
            )
    compact = recent
    if recent and recent["slots"]:
        compact = dict(
            recent,
            slots={
                cid: dict(
                    item,
                    looks=[{k: v for k, v in look.items() if k != "mean_weighted"} for look in item["looks"]],
                )
                for cid, item in recent["slots"].items()
            },
        )
    minimal = compact
    if compact and compact["slots"]:
        minimal = dict(compact, slots={cid:{k:v for k,v in item.items() if k!="spec"}
                                       for cid,item in compact["slots"].items()})
    for feedback, summary in ((recent, older), (recent, {}), (compact, {}), (minimal, {})):
        doc = dict(task=task, generation=len(history) + 1, previous=feedback, earlier=summary)
        text = json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False)
        if byte_token_upper_bound(text) <= limit:
            return text
    raise ValueError("Feedback exceeds input limit")
