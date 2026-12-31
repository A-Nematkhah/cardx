"""Prepare a private Python overlay from the installed, qualified G1 packages."""
import hashlib
import json
from pathlib import Path
import shutil

WORK = Path.home() / "arena_ws"
ROOT = Path.home() / "cardx_g2_475316c"
OVERLAY = ROOT / "overlay-v3"
SOURCES = {
    "arena_humansim": WORK / "build/arena_humansim/arena_humansim",
    "arena_runtime": WORK / "cardx_environment/build/arena_runtime/arena_runtime",
}
HUMAN = "arena_humansim/core/agent_manager.py"
GAZEBO = "arena_runtime/sim/gazebo_simulator/gazebo_simulator.py"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    OVERLAY.mkdir(mode=0o700, parents=True, exist_ok=False)
    for package, source in SOURCES.items():
        shutil.copytree(source, OVERLAY / package, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    hook = Path(__file__).with_name("g2_hooks.py")
    shutil.copyfile(hook, OVERLAY / hook.name)

    def instrument(file, expected, old, new):
        path = OVERLAY / file
        text = path.read_text()
        if digest(path) != expected or text.count(old) != 1:
            raise ValueError(f"Unexpected installed source: {file}")
        text = text.replace(old, new)
        compile(text, file, "exec")
        path.write_text(text)

    instrument(HUMAN, "3fe1820ca25eae2e0625244d6ae335d15d36276006a818882047bc58114c00a4",
               "        self._collision.resolve(pool)", """        import g2_hooks
        before = g2_hooks.people(self)
        self._collision.resolve(pool)
        g2_hooks.record(self, before, g2_hooks.people(self))""")
    instrument(GAZEBO, "b497c9df3e9f08db4f22faec379062cc04549000c9db67a64e31b4a88e41fee4",
               "                    ok = await self._spawn_sdf(entity.sim_path, _free_position_joints(served.description), self._placed(entity.pose))",
               """                    import g2_hooks
                    xml = g2_hooks.instrument(_free_position_joints(served.description))
                    ok = await self._spawn_sdf(entity.sim_path, xml, self._placed(entity.pose))""")
    instrument("arena_runtime/sim/_control.py",
               "c2f7876975e89ceabcdeb599fafc708061b49483c7e9a42677aec64065bdc7d0",
               "    return render_ros2_control_yaml(merged, sim_path, frame_prefix)",
               """    import g2_hooks
    g2_hooks.observe_drive(merged)
    return render_ros2_control_yaml(merged, sim_path, frame_prefix)""")
    print(json.dumps({name: digest(OVERLAY / name) for name in (HUMAN, GAZEBO, hook.name)}))


if __name__ == "__main__":
    build()
