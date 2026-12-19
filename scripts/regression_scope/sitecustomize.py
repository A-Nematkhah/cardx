"""Optional regression-only hard caps shared by pytest and its worker processes."""
import contextvars
from functools import wraps
import importlib.abc
import importlib.machinery
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

_SCOPE = os.environ.get("CARDX_ENGINEERING_BUDGET_DB")
_LIMITS = {"train_probe": 915, "development": 400, "reconstruction": 960}
_ROLE = contextvars.ContextVar("cardx_regression_role", default=None)
_INSIDE_SIMULATOR = contextvars.ContextVar("cardx_regression_in_simulator", default=False)


def reserve(role):
    if role not in _LIMITS:
        raise RuntimeError("Physical regression interaction has no authorized role")
    with sqlite3.connect(_SCOPE, timeout=10) as db:
        db.execute("CREATE TABLE IF NOT EXISTS spend (bucket TEXT PRIMARY KEY, used INTEGER NOT NULL)")
        db.execute("INSERT OR IGNORE INTO spend VALUES (?, 0)", (role,))
        updated = db.execute("UPDATE spend SET used=used+1 WHERE bucket=? AND used<?",
                             (role, _LIMITS[role]))
        if updated.rowcount != 1:
            db.execute("CREATE TABLE IF NOT EXISTS denied (bucket TEXT NOT NULL, test TEXT NOT NULL)")
            db.execute("INSERT INTO denied VALUES (?,?)", (role, os.environ.get("PYTEST_CURRENT_TEST", "")))
            db.commit()
            raise RuntimeError(f"Engineering interaction ceiling exhausted: {role}")


def wrap_simulator_step(method):
    @wraps(method)
    def step(simulator, *args, **kwargs):
        active = kwargs.get("update", args[1] if len(args) > 1 else True)
        if not active or _INSIDE_SIMULATOR.get():
            return method(simulator, *args, **kwargs)
        role = _ROLE.get() or {"train": "train_probe", "val": "development"}.get(simulator.phase)
        reserve(role)
        token = _INSIDE_SIMULATOR.set(True)
        try:
            return method(simulator, *args, **kwargs)
        finally:
            _INSIDE_SIMULATOR.reset(token)
    return step


def patch(module):
    if module.__name__ == "cardx.crowdnav":
        old = module.MeteredCrowdSim.step

        @wraps(old)
        def metered(self, *args, **kwargs):
            token = _ROLE.set(kwargs.get("budget_role"))
            try:
                return old(self, *args, **kwargs)
            finally:
                _ROLE.reset(token)
        module.MeteredCrowdSim.step = metered
    else:
        type_name = "CrowdSimVarNum" if module.__name__.endswith("_var_num") else "CrowdSim"
        simulator = getattr(module, type_name)
        simulator.step = wrap_simulator_step(simulator.step)


class SimulatorMeterFinder(importlib.abc.MetaPathFinder):
    TARGETS = {
        "cardx.crowdnav",
        "cardx._vendor.crowd_sim.envs.crowd_sim",
        "cardx._vendor.crowd_sim.envs.crowd_sim_var_num",
    }

    def find_spec(self, fullname, path=None, target=None):
        if fullname not in self.TARGETS:
            return None
        spec = importlib.machinery.PathFinder.find_spec(fullname, path, target)
        if spec is not None:
            load = spec.loader.exec_module

            def execute(module):
                load(module)
                patch(module)
            spec.loader.exec_module = execute
        return spec


def preserve_subprocess_meter():
    original = subprocess.Popen.__init__
    hook_root = str(Path(__file__).resolve().parent)

    @wraps(original)
    def launch(self, *args, **kwargs):
        env = dict(os.environ if kwargs.get("env") is None else kwargs["env"])
        env["CARDX_ENGINEERING_BUDGET_DB"] = _SCOPE
        python_path = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = hook_root + (os.pathsep + python_path if python_path else "")
        kwargs["env"] = env
        original(self, *args, **kwargs)
    subprocess.Popen.__init__ = launch


def prevent_external_network(event, args):
    if event == "socket.connect":
        raise RuntimeError("Network disabled under the standalone engineering regression authorization")


if _SCOPE:
    sys.meta_path.insert(0, SimulatorMeterFinder())
    preserve_subprocess_meter()
    sys.addaudithook(prevent_external_network)
