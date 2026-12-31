"""Independent G2 starts, with runtime numeric handles resolved by scoped names."""
from pathlib import Path
from cardx.scenarios import canonical_digest
from cardx.gazebo import require
from cardx.integrated.external_llm_interface import load_json_strict


def scenes():
    data = load_json_strict(Path(__file__).resolve().parents[2]/"g2/independent_reset_v2.json")
    result = {}
    for key, row in data["cases"].items():
        phase, count, seed = key.split("/")
        humans = row["humans"]
        require(row["seed"] == int(seed) and len(humans) == int(count) and row["planner"] == "sfm")
        start = dict(robot=row["robot"], goal=row["goal"], seed=int(seed),
                     people={name: person["start"][:2]+[0., 0., person["radius"]] for name, person in humans.items()},
                     goals={name: person["goal"][:2] for name, person in humans.items()})
        result[key] = dict(row, start_sha256=canonical_digest(start), map_translation=[0., 0.],
                           human_dt_ns=50000000, interior_obstacles=[])
    return result


def bind_reset(scene, row, samples):
    """Only entity handles come from Gazebo. The expected geometry never comes from the reply."""
    require(row["model_name"].split("::")[-1] == "env_0/jackal")
    require(type(row["model"]) is int and row["model"] > 0)
    require(row["shapes"] and len(set(row["shapes"])) == len(row["shapes"]))
    walls = {f"env_0/wall_{i}" for i in range(2, 6)}
    seen = set()
    require(len(row["actors"]) == len(scene["humans"]))
    for key, collider in row["colliders"].items():
        require(str(int(key)) == key and int(key) > 0 and int(key) not in row["shapes"])
        parts = collider["name"].split("::")
        require(len(parts) >= 3)
        name = parts[-3]
        if name in ("env_0/floor_0", "ground_plane"):
            require(collider["kind"] == "ground")
        elif name.startswith("cardx_human_"):
            require(collider["kind"] == "human" and row["bodies"][name[12:]]["id"] == int(key))
        else:
            require(name in walls | {"env_0/ceiling_1"} and collider["kind"] == "obstacle")
        seen.add(name)
    require(walls <= seen and "env_0/floor_0" in seen)
    if scene["humans"]:
        require(len(samples) == 1)
    by_id = samples[0]["after"] if samples else {}
    require(len(by_id) == len(scene["humans"]))
    actors, labels = {}, {}
    for label, person in scene["humans"].items():
        names = [n for n in row["actors"] if n.split("/")[-1] == label]
        keys = [k for k, v in by_id.items() if v[:2] == person["start"][:2] and v[5:] == person["goal"][:2]]
        require(len(names) == len(keys) == 1 and keys[0] not in labels)
        actors[keys[0]], labels[keys[0]] = names[0], label
    return dict(scene, model=row["model"], model_name=row["model_name"], shapes=row["shapes"],
                actor_names=actors, labels=labels, colliders=row["colliders"])


def verify_start(scene, start):
    if "labels" in scene:
        start = dict(start)
        for field in ("people", "goals"):
            start[field] = {scene["labels"][key]: value for key, value in start[field].items()}
    require(canonical_digest(start) == scene["start_sha256"])
