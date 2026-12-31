"""Build a private actor/physics pair from installed Arena sources, never in place."""
from pathlib import Path
import shutil
from overlay import WORK, ROOT, digest

BASE = ROOT / "mannequin-exp"
MODEL = BASE / "mannequin"
SRC = WORK / "src/gazebo/arena_gz_plugins"
HERE = Path(__file__).parent
ORIGINAL = WORK / "src/Arena/arena_simulation_setup/assets/Common/Human/mannequin"


def prepare():
    BASE.mkdir(mode=0o700, exist_ok=True)
    if not MODEL.exists():
        shutil.copytree(ORIGINAL, MODEL)
    for path in ORIGINAL.rglob("*"):
        if path.is_file() and digest(path) != digest(MODEL/path.relative_to(ORIGINAL)):
            raise ValueError("Experimental visual differs from checked-in mannequin")
    source = SRC / "src/PedSkeletonPlugin.cc"
    if digest(source) != "7962c80c90f4bae8de9ab9c20b2db826b229c861ab78c025763d604416528ccb":
        raise ValueError("Unreviewed G1 plugin source")
    text = source.read_text()

    def change(old, new, count=1):
        nonlocal text
        if text.count(old) != count:
            raise ValueError(old)
        text = text.replace(old, new)

    change("#include <sdf/Root.hh>", '#include <sdf/Root.hh>\n#include "Body.hh"')
    change("struct PedPose\n{", "struct PedPose\n{\n  double radius{0.0};")
    change("  // World entity new actors", "  g2::Bodies bodies;\n  // World entity new actors")
    change("            PedPose & state = pedState[name];",
           """            PedPose & state = pedState[name];
            state.radius = msg->radius.at(i);""")
    change("              pedModelPath[name] = msg->model_uri[i];",
           "              pedModelPath[name] = g2::visual(msg->model_uri[i]);")
    change("  if (snapshot.empty() && removals.empty())",
           """  dataPtr->bodies.prune(snapshot, _ecm);
  if (snapshot.empty() && removals.empty())""")
    # Defer entity creation until after the ECM iteration.
    mark = "      SetComponent<gz::sim::components::TrajectoryPose>(_ecm, entity, worldPose);"
    change(mark, mark + """
      dataPtr->bodies.place(pedName, ped.radius, worldPose.Pos().X(), worldPose.Pos().Y(), ped.z);""", 2)
    change("  // Drop per-ped state", """  dataPtr->bodies.flush(_ecm, *dataPtr->eventMgr, dataPtr->worldEntity);
  // Drop per-ped state""")
    (BASE/"PedSkeletonPlugin.cc").write_text(text)
    for item in ("Body.hh", "body.sdf", "body_test.cc"):
        shutil.copyfile(HERE/item, BASE/item)
    print(BASE)


if __name__ == "__main__":
    prepare()
