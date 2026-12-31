"""Install only in the private G2 prefix. No changes to G1 source or install tree."""
import os
from pathlib import Path
from overlay import ROOT, WORK, OVERLAY, digest
from experiment import BASE, HERE, MODEL, ORIGINAL

PREFIX = ROOT / "experiment-prefix"
BUILD = ROOT / "exp-build"
G1 = WORK / "install/arena_gz_plugins"
PED = "libPedSkeletonPlugin.so"


def link(path, target):
    if path.is_symlink() and path.resolve() == target.resolve():
        return
    path.symlink_to(target)


def install():
    (PREFIX / "lib").mkdir(parents=True, exist_ok=True)
    index = PREFIX / "share/ament_index/resource_index/packages"
    index.mkdir(parents=True, exist_ok=True)
    (index/"arena_gz_plugins").touch(exist_ok=True)
    # Keep the share directory local so package resolution cannot fall back to G1's lib.
    (PREFIX/"share/arena_gz_plugins").mkdir(exist_ok=True)
    for p in (G1/"share/arena_gz_plugins").iterdir():
        link(PREFIX/"share/arena_gz_plugins"/p.name, p)
    for p in (G1/"lib").iterdir():
        link(PREFIX/"lib"/p.name, BUILD/PED if p.name == PED else p)
    link(PREFIX/"lib/libcardx_witness.so", BUILD/"libcardx_witness.so")


def activate():
    for key, path in (("AMENT_PREFIX_PATH", PREFIX), ("GZ_SIM_SYSTEM_PLUGIN_PATH", PREFIX/"lib"),
                      ("PYTHONPATH", OVERLAY)):
        os.environ[key] = str(path) + os.pathsep + os.environ.get(key, "")
    os.environ["CARDX_G2_MANNEQUIN"] = str(BASE)
    from ament_index_python.packages import get_package_share_directory
    share = Path(get_package_share_directory("arena_gz_plugins"))
    if (share.parent.parent/"lib"/PED).resolve(strict=True) != BUILD/PED:
        raise RuntimeError("Unexpected actor plugin")
    for name in ("body.sdf", "Body.hh", "body_test.cc"):
        if digest(HERE/name) != digest(BASE/name):
            raise RuntimeError("Stale experimental geometry")
    for file in ORIGINAL.rglob("*"):
        if file.is_file() and digest(file) != digest(MODEL/file.relative_to(ORIGINAL)):
            raise RuntimeError("Experimental mannequin drift")


if __name__ == "__main__":
    install()
    activate()
    print(PREFIX)
