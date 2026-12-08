from collections import Counter
import ctypes
import json
from pathlib import Path
import socket
from time import perf_counter, process_time
import xml.etree.ElementTree as ET

import pytest
import torch
from stable_baselines3 import SAC
from cardx import checkpoint, llm

ROOT = Path.cwd()
OUT = ROOT / "handover/phase_00/evidence"
COUNTS = Counter()
PER_TEST = {}
CASE = None
step = checkpoint.PilotEnvironment.step
update = SAC.train
complete = llm.Client.complete


def record(key, value=1):
    COUNTS[key] += value
    if CASE:
        PER_TEST.setdefault(CASE, Counter())[key] += value


def offline(*args, **kwargs):
    record("blocked_socket_calls")
    raise AssertionError("Live network disabled in Phase 0 test launcher")


def track_step(self, action):
    record("reconstruction_steps_attempted" if self.reconstructing
           else "train_steps_attempted" if self.env.sim.phase == "train"
           else "development_eval_steps_attempted" if self.env.sim.phase == "val"
           else "unexpected_phase_steps")
    return step(self, action)


def track_update(self, *args, **kwargs):
    result = update(self, *args, **kwargs)
    record("optimizer_iterations_completed", kwargs["gradient_steps"])
    return result


def track_complete(self, prompt, kind):
    record("mock_generations" if self.config.provider == "mock" else "provider_transport_fixture_invocations")
    return complete(self, prompt, kind)


class Counts:
    def pytest_runtest_setup(self, item):
        global CASE
        CASE = item.nodeid


class ProcessMemory(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
        (field, ctypes.c_size_t) for field in ("peak", "current", "quota0", "quota1", "quota2", "quota3",
                                              "page", "peak_page")]


socket.socket.connect = offline
socket.socket.connect_ex = offline
checkpoint.PilotEnvironment.step = track_step
SAC.train = track_update
llm.Client.complete = track_complete
xml = OUT / "REGRESSION.junit.xml"
start, cpu = perf_counter(), process_time()
status = pytest.main(["-v", "-p", "no:cacheprovider", "--basetemp", ".t/p0t",
                      "--junitxml", str(xml), "tests"], plugins=[Counts()])
wall, cpu = perf_counter() - start, process_time() - cpu
mem = ProcessMemory(ctypes.sizeof(ProcessMemory))
ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
handle = ctypes.windll.kernel32.GetCurrentProcess()
ok = ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(handle), ctypes.byref(mem), ctypes.sizeof(mem))
tree = ET.parse(xml)
suite = tree.getroot().find("testsuite")
suite.attrib.pop("hostname", None)
tree.write(xml, encoding="utf-8", xml_declaration=True)
report = {"pytest_exit": int(status), "junit_totals": dict(suite.attrib), "test_counts": COUNTS,
          "per_test_counts": PER_TEST, "wall_seconds": wall, "process_cpu_seconds": cpu,
          "peak_working_set_bytes": mem.peak if ok else None, "backend": torch.__version__,
          "scratch_disk_bytes_after": sum(p.stat().st_size for p in (ROOT / ".t/p0t").rglob("*") if p.is_file()),
          "actual_paid_provider_requests": 0,
          "phase_boundary_note": "Explicit regression suite only. No new standalone smoke campaign. All socket connection calls blocked."}
(OUT / "REGRESSION_RESOURCES.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
raise SystemExit(status)
