"""Windows production-capacity replay allocation and snapshot probe. No environment is created."""
import argparse
import ctypes
import gzip
import io
from pathlib import Path
import pickle
import shutil
from threading import Event, Lock, Thread
from time import perf_counter

import numpy as np
from gymnasium.spaces import Box
from stable_baselines3.common.buffers import ReplayBuffer

from cardx.environment_profile import h15_configuration
from cardx.resources import memory_bytes
from cardx.transitions import write_json

GIB = 1 << 30


class Performance(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong)] + [(n, ctypes.c_size_t) for n in (
        "commit_total", "commit_limit", "commit_peak", "physical_total", "physical_available",
        "system_cache", "kernel_total", "kernel_paged", "kernel_nonpaged", "page_size",
    )] + [(n, ctypes.c_ulong) for n in ("handles", "processes", "threads")]


class ProcessMemory(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [(n, ctypes.c_size_t) for n in (
        "peak_working", "working", "quota_peak_paged", "quota_paged", "quota_peak_nonpaged", "quota_nonpaged",
        "pagefile", "peak_pagefile", "private",
    )]


def memory_sample():
    performance, proc = Performance(), ProcessMemory()
    performance.cb, proc.cb = ctypes.sizeof(performance), ctypes.sizeof(proc)
    psapi = ctypes.windll.psapi
    ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess())
    if not psapi.GetPerformanceInfo(ctypes.byref(performance), performance.cb):
        raise OSError("Unavailable Windows system commit counters")
    if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(proc), proc.cb):
        raise OSError("Unavailable Windows private memory counter")
    return {"working_set": proc.working, "peak_working_set": proc.peak_working, "private_commit": proc.private,
            "host_available": memory_bytes()[0],
            "host_commit_headroom": (performance.commit_limit - performance.commit_total) * performance.page_size}


def guard(path, projected_bytes=0):
    s = memory_sample()
    if (s["host_available"] - projected_bytes < 4 * GIB or s["working_set"] + projected_bytes >= 8 * GIB
            or s["host_commit_headroom"] < projected_bytes
            or shutil.disk_usage(path).free < 70 * GIB):
        raise RuntimeError("Existing H15 memory/disk floor would be crossed")
    return s


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    root = parser.parse_args().out.resolve()
    root.mkdir(exist_ok=False, parents=True)
    cfg = h15_configuration()
    obs = Box(-np.inf, np.inf, shape=(cfg["observation"]["width"],), dtype=np.float32)
    act = Box(-1, 1, shape=(cfg["action_width"],), dtype=np.float32)
    capacity, donor_rows = 1_000_000, 300_000
    bytes_online = capacity * (2 * obs.shape[0] + act.shape[0] + 3) * 4
    bytes_donor = donor_rows * (2 * obs.shape[0] + act.shape[0]) * 4
    initial = memory_sample()
    projected = 2 * bytes_online + bytes_donor
    try:
        samples = [guard(root, projected)]
    except RuntimeError:
        write_json(root / "MEASUREMENTS.json", {"scope": "production_capacity_preflight_blocked",
                   "initial_bytes": initial, "projected_additional_bytes": projected,
                   "required_available_bytes_at_admission": 4 * GIB + projected,
                   "disk_free_bytes": shutil.disk_usage(root).free, "completed": False})
        raise
    started = perf_counter()
    stop = Event()
    sampling_lock = Lock()
    phase = "allocation"
    phase_samples = {name: [] for name in ("allocation", "publication", "restoration")}

    def monitor():
        while not stop.wait(0.05):
            with sampling_lock:
                phase_samples[phase].append(memory_sample())

    thread = Thread(target=monitor, daemon=True)
    thread.start()
    stages = {}
    completed = False
    try:
        replay = ReplayBuffer(capacity, obs, act, device="cpu", optimize_memory_usage=False)
        arrays = {name: arr for name, arr in vars(replay).items() if isinstance(arr, np.ndarray)}
        for value in arrays.values():
            value.fill(0.25)
        replay.full = True
        donor = tuple(np.full((donor_rows, width), 0.125, dtype=np.float32)
                      for width in (obs.shape[0], act.shape[0], obs.shape[0]))
        stages["allocation_seconds"] = perf_counter() - started
        with sampling_lock:
            phase_samples[phase].append(guard(root, bytes_online))
            phase = "publication"
        checkpoint = root / "synthetic_replay.pkl.gz"
        started = perf_counter()
        with gzip.open(checkpoint, "wb", compresslevel=1) as stream:
            with io.BufferedWriter(stream) as buffered:
                pickle.dump(replay, buffered, protocol=pickle.HIGHEST_PROTOCOL)
        stages["serialization_seconds"] = perf_counter() - started
        with sampling_lock:
            phase_samples[phase].append(guard(root, bytes_online))
            phase = "restoration"
        started = perf_counter()
        with gzip.open(checkpoint, "rb") as stream:
            with io.BufferedReader(stream) as buffered:
                restored = pickle.load(buffered)
        stages["restore_seconds"] = perf_counter() - started
        with sampling_lock:
            phase_samples[phase].append(guard(root))
        assert replay.full == restored.full and replay.pos == restored.pos
        for key, array in arrays.items():
            target = getattr(restored, key)
            assert array.shape == target.shape and float(target.flat[-1]) == 0.25
        assert sum(a.nbytes for a in arrays.values()) == bytes_online and sum(a.nbytes for a in donor) == bytes_donor
        completed = True
    finally:
        stop.set()
        thread.join()
        def summarize(rows):
            return {"samples": len(rows),
                    "peak_sampled_working_set_bytes": max(r["working_set"] for r in rows),
                    "peak_private_commit_bytes": max(r["private_commit"] for r in rows),
                    "minimum_available_host_bytes": min(r["host_available"] for r in rows),
                    "minimum_commit_headroom_bytes": min(r["host_commit_headroom"] for r in rows)}

        samples.extend(row for rows in phase_samples.values() for row in rows)
        write_json(root / "MEASUREMENTS.json", {
            "scope": "synthetic_production_capacity_no_simulator_no_sac_training",
            "online_replay_capacity": capacity, "online_replay_bytes": bytes_online,
            "synthetic_donor_rows": donor_rows, "synthetic_donor_observation_action_bytes": bytes_donor,
            "stages": stages, "phase_memory": {name: summarize(rows) for name, rows in phase_samples.items() if rows},
            **summarize(samples),
            "peak_working_set_bytes": max(r["peak_working_set"] for r in samples),
            "synthetic_snapshot_disk_bytes": checkpoint.stat().st_size if "checkpoint" in locals() and checkpoint.exists() else None,
            "online_replay_uncompressed_array_bytes": bytes_online,
            "disk_free_bytes_after": shutil.disk_usage(root).free,
            "completed": completed,
        })


if __name__ == "__main__":
    main()
