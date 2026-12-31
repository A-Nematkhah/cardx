"""Independent expected starts and handle binding without any physical interaction."""
import pytest
from cardx.g2_scene import bind_reset, verify_start, scenes
from cardx.gazebo import ProtocolError
from cardx.g2_grant import protocol
from cardx.scenarios import canonical_digest


def test_scene_catalog():
    catalog = scenes()
    cfg = protocol()
    assert len(catalog) == 24
    for phase in ("contract", "benchmark"):
        for n in cfg["populations"]:
            key = f"{phase}/{n}/{cfg['seeds'][phase]}"
            scene = catalog[key]
            assert len(scene["humans"]) == n
            assert cfg["scene_bindings"][key] == canonical_digest(scene)
            assert scene["planner"] == "sfm" and scene["human_dt_ns"] == 50000000


def test_scoped_handles():
    scene = scenes()["contract/1/42"]
    person = scene["humans"]["ped_00"]
    colliders = {str(i): dict(kind="obstacle", name=f"world::env_0/wall_{i}::link::shape") for i in range(2, 6)}
    colliders["1"] = dict(kind="ground", name="world::env_0/floor_0::link::floor")
    colliders["6"] = dict(kind="human", name="world::cardx_human_env_0/ped_00::body::shape")
    row = dict(model=8, model_name="world::env_0/jackal", shapes=[9], colliders=colliders,
               actors={"env_0/ped_00": person["start"][:2]}, bodies={"env_0/ped_00": dict(id=6)})
    initial = person["start"][:2]+[0., 0., .3]
    goals = person["goal"][:2]
    sample = dict(after={"17": initial+goals})
    bound = bind_reset(scene, row, [sample])
    state = dict(robot=scene["robot"], goal=scene["goal"], seed=42, people={"17": initial}, goals={"17": goals})
    verify_start(bound, state)
    with pytest.raises(ProtocolError):
        verify_start(bound, dict(state, robot=[0., 0., 0.]))
    with pytest.raises(ProtocolError):
        bind_reset(scene, dict(row, model_name="other"), [sample])
    with pytest.raises(ProtocolError):
        bind_reset(scene, row, [dict(after={"17": initial+[0., 0.]})])
    colliders["1"]["kind"] = "obstacle"
    with pytest.raises(ProtocolError):
        bind_reset(scene, row, [sample])
