"""Generate expected reset inputs outside Arena. Never read a simulator observation."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import tempfile

import yaml

from overlay import WORK, ROOT, digest

GEN = WORK/"cardx_environment/scenarios/generate.py"
WORLDS = ROOT/"reset-worlds-v2"
MANIFEST = Path(__file__).with_name("independent_reset_v2.json")
COUNTS = (0, 1, 5, 10, 15, 20)


def drive():
    import xml.etree.ElementTree as ET
    path = WORK/"src/Arena/arena_robots/arena_robots/robots/jackal"
    def load(name):
        return yaml.safe_load((path/name).read_text())
    ctrl = "jackal_velocity_controller"
    params = load("control.yaml")[ctrl]["ros__parameters"]
    params.update(load("control.gazebo.yaml")[ctrl]["ros__parameters"])
    mobile = load("caps.yaml")["mobile"]
    for axis, prefix in (("linear", "linear.x"), ("angular", "angular.z")):
        lo, hi = mobile["planar"]["velocity"][axis]
        accel = mobile["planar"]["acceleration"][axis]
        params[prefix+".min_velocity"] = lo
        params[prefix+".max_velocity"] = hi
        params[prefix+".min_acceleration"] = -accel
        params[prefix+".max_acceleration"] = accel
    props = {e.get("name"): e.get("value") for e in ET.parse(path/"urdf/jackal.urdf.xacro").getroot()
             if e.tag.endswith("}property")}
    params.update(base_frame_id=load("model_params.yaml")["base_frame"], odom_frame_id=mobile["odom_frame"],
                  wheel_radius=float(props["wheel_radius"]), wheel_separation=float(props["track"]),
                  publish_limited_velocity=True)
    return params


def cases():
    for count in COUNTS:
        yield "contract", count, 42
        yield "benchmark", count, 60000
    for phase, seeds in (("independent", [10000, 30000]), ("one_generation", [12000, 32000, 50000]),
                         ("two_generations", [15000, 18000, 32000, 34000, 50000, 51000]),
                         ("recovery", [70000])):
        for seed in seeds:
            yield phase, 15, seed


def build(root):
    if digest(GEN) != "b0bfaddc5e1fd5984c843ed536a620866c91cdf4b90a3b99ce0ba1d4e3bbb570":
        raise ValueError("Unexpected G1 generator")
    generate = runpy.run_path(str(GEN))["generate"]
    refs = {}
    for phase, count, seed in cases():
        world, scenario = "g1_s10_random_traffic", f"n{count}_seed{seed}_sfm"
        folder = root/world/"scenarios"/scenario
        if not folder.exists():
            with contextlib.redirect_stdout(io.StringIO()):
                generate(root, 10, count, seed, 20, 12, 1.1, .30, "sfm")
        data = yaml.safe_load((folder/"scenario.yaml").read_text())
        agent = yaml.safe_load((folder/"g1_adult.yaml").read_text())
        robot, = data["robots"]
        if phase in ("one_generation", "two_generations"):
            # The short engineering horizon permits at most one metre of travel.
            robot["phases"][0]["goto"][0] = robot["start"][0] + .7
            (folder/"scenario.yaml").write_text(yaml.safe_dump(data, sort_keys=False))
        humans = {h["name"]: dict(start=h["pose"], goal=h["waypoints"][0],
                                  radius=agent["agent_radius"]["mean"], speed=h["agent"]["desired_velocity"])
                  for h in data["humans"]}
        if len(humans) != count or agent["local_planner"] != "sfm" or robot["model"] != "jackal":
            raise ValueError("Wrong reset population or policy")
        refs[f"{phase}/{count}/{seed}"] = dict(world=world, scenario=scenario, seed=seed,
            robot=robot["start"], goal=robot["phases"][0]["goto"][:2], humans=humans,
            bounds=[0., 0., 20., 12.], planner="sfm")
    return dict(generator=digest(GEN), cases=refs, files=hashes(root))


def hashes(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob("*")) if p.is_file()}


def verify_catalog():
    data = json.loads(MANIFEST.read_text())
    if data["files"] != hashes(WORLDS) or data["generator"] != digest(GEN):
        raise RuntimeError("Independent reset files changed")
    return digest(MANIFEST)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        root = Path(tmp)/"worlds"
        result = build(root)
        if not WORLDS.exists():
            root.rename(WORLDS)
        if hashes(WORLDS) != result["files"]:
            raise RuntimeError("Private worlds differ from generated inputs")
        if MANIFEST.exists():
            if json.loads(MANIFEST.read_text()) != result:
                raise RuntimeError("Reset manifest drift")
        else:
            with MANIFEST.open("x") as f:
                json.dump(result, f, sort_keys=True, separators=(",", ":"))
                f.write("\n")
        print(len(result["cases"]), verify_catalog())
