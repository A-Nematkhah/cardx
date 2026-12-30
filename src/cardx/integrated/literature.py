import math

from cardx.environment_profile import H10, H15, environment_contract, h15_configuration

from cardx.h4.contracts import ARCHIVE_ONLY, PARAM_BOUNDS, WEIGHT_MAX, parse_modular_spec

from cardx.h4.semantic_validation import semantic_key

from cardx.integrated.contracts import H5Error

from cardx.integrated.external_llm_interface import (
    active_component_registry,
    h4_json_schema,
    protected_event_contract,
)

VERSION = "LITERATURE_THIN3_V1"

ARCH_A = "ARCHITECTURE_A_V1"

ARCH_A_V2 = "ARCHITECTURE_A_V2"

SLOTS = ("slot_0", "slot_1", "slot_2")


def reference():
    return dict(
        version=VERSION,
        environment=H15,
        generations=3,
        screen=50000,
        promote=100000,
        full=300000,
        development=20,
        verification=100,
        training_cap=510000,
        evaluation_cap=44000,
        reconstruction_cap=1800,
        update_cap=850000,
        ram_bytes=8 << 30,
        disk_bytes=20 << 30,
        seconds=75600,
    )


def architecture_a(block_id=1):
    return dict(reference(), version=ARCH_A, block_id=block_id)


def canonical_population(envelope, *, semantic=False):
    if not isinstance(envelope, dict) or set(envelope) != set(SLOTS):
        raise H5Error("Exactly three slots required")
    result, seen = {}, set()
    for slot in SLOTS:
        if not isinstance(envelope[slot], dict):
            raise H5Error("H4 slot must be a JSON object")
        try:
            spec = parse_modular_spec(envelope[slot], allow_parent_metadata=False)
        except (ValueError, TypeError, OverflowError) as exc:
            raise H5Error(f"Invalid H4 proposal in {slot}") from exc
        # Reject mere permutations, but retain the submitted arithmetic order.
        identity = tuple(sorted((t.component, tuple(t.params.items()), t.weight) for t in spec.components))
        if semantic:
            identity = semantic_key(spec)
        if identity in seen:
            raise H5Error("Duplicate H4 reward")
        seen.add(identity)
        result[slot] = spec.to_dict()
    if semantic and any(
        t["params"].get("floor_m", 0) != 0 for spec in result.values() for t in spec["components"]
    ):
        raise H5Error("Architecture A requires floor_m=0")
    return result


def task_packet(cfg):
    profile = cfg["environment"]
    env = (
        h15_configuration()
        if profile == H15
        else dict(
            profile=H10,
            human_count=10,
            human_controller="ORCA",
            time_step_s=0.25,
            time_limit_s=50,
            adapter_horizon_steps=200,
            human_randomization=True,
            arena_size_m=6,
            circle_radius_m=6 * math.sqrt(2),
        )
    )
    names = sorted(set(WEIGHT_MAX) - set(ARCHIVE_ONLY))
    schema = h4_json_schema()
    schema.pop("archive_only_forbidden_for_external")
    schema.pop("schema_version")
    formulas = {
        "progress_delta@1": "d_pre - d_post",
        "progress_clip@1": "clip(d_pre - d_post, -clip_m, clip_m)",
        "goal_distance_penalty@1": "-d_post",
        "clearance_linear@1": "-max(0, margin_m - max(c, floor_m))",
        "clearance_normalized@1": "-clip((margin_m - c)/margin_m, 0, 1)",
        "clearance_quadratic@1": "-max(0, margin_m - c)^2 on safe steps",
        "stall@1": "-1 if speed < speed_m_s and d_post > goal_distance_m, else 0",
    }
    schema["properties"]["components"]["items"]["properties"]["component"]["enum"] = names
    registry = active_component_registry()
    bounds = {k: dict(PARAM_BOUNDS.get(k, {})) for k in names}
    if cfg["version"] == ARCH_A:
        bounds["clearance_linear@1"]["floor_m"] = (0.0, 0.0)
    return dict(
        task="CrowdNav circle crossing. Navigate one holonomic robot to its goal among pedestrians.",
        objective="Prioritize safety then clean successes. Avoid collision, geometric overlap, timeout and discomfort.",
        environment=env,
        environment_contract=environment_contract(profile),
        observation="116 floats, meters and m/s. 0:2 robot xy, 2:4 velocity, 4:6 goal xy, 6 radius, "
        "7 clearance, 8 nearest distance, 9:13 nearest relative xy and velocity, "
        "13:15 next distances, 15 detected count, 16:116 padded relative xy, velocity and radius.",
        action="Two values in [-1,1] scaled by preferred speed to holonomic vx,vy in m/s before clipping.",
        protected_events=protected_event_contract(),
        units=registry["units"],
        registry_sha256=registry["registry_sha256"],
        grammar="Sum unique weighted terms. Weight must be positive up to inclusive max. "
        "All parameter bounds inclusive. Use {} if no parameters. No extra fields.",
        definitions="d is distance to goal and c is minimum surface clearance in meters. "
        "Unsafe means collision or overlap. Clean success excludes any unsafe step.",
        components={k: dict(formula=formulas[k], weight_max=WEIGHT_MAX[k], params=bounds[k]) for k in names},
        schema={
            "type": "object",
            "required": list(SLOTS),
            "additionalProperties": False,
            "properties": {k: {"$ref": "#/$defs/reward"} for k in SLOTS},
            "$defs": {"reward": schema},
        },
        instruction="Return only JSON with exactly three distinct H4 proposals. Compare common ages. "
        "If a parent is present, preserve useful terms and improve weaknesses within the grammar. "
        "Activation and magnitude are descriptive, not causal.",
    )
