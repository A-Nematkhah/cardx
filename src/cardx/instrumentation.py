"""Computational resource instrumentation for RQ-1+ (non-overlapping counters)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any

from cardx.resources import memory_bytes

UNAVAILABLE = "UNAVAILABLE"


def process_tree_rss_bytes() -> int | None:
    """Best-effort process-tree working-set sum on Windows; None if unavailable."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        psapi = ctypes.windll.psapi
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        TH32CS_SNAPPROCESS = 0x00000002

        class PROCESSENTRY32(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_char * 260),
            ]

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
                    "PagefileUsage", "PeakPagefileUsage",
                )
            ]

        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap == ctypes.c_void_p(-1).value:
            return None
        try:
            entry = PROCESSENTRY32()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
            parent = {}
            if not kernel32.Process32First(ctypes.c_void_p(snap), ctypes.byref(entry)):
                return None
            while True:
                parent[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
                if not kernel32.Process32Next(ctypes.c_void_p(snap), ctypes.byref(entry)):
                    break
            root = int(kernel32.GetCurrentProcessId())
            members = {root}
            changed = True
            while changed:
                changed = False
                for pid, ppid in parent.items():
                    if ppid in members and pid not in members:
                        members.add(pid)
                        changed = True
            total = 0
            measured = 0
            PROCESS_QUERY_INFORMATION = 0x0400
            PROCESS_VM_READ = 0x0010
            # Skip PIDs we cannot open (race with exit); do not fail the whole tree sum.
            for pid in members:
                handle = kernel32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
                if not handle:
                    continue
                try:
                    counters = PROCESS_MEMORY_COUNTERS()
                    counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
                    if psapi.GetProcessMemoryInfo(ctypes.c_void_p(handle), ctypes.byref(counters), counters.cb):
                        total += int(counters.WorkingSetSize)
                        measured += 1
                finally:
                    kernel32.CloseHandle(handle)
            return total if measured else None
        finally:
            kernel32.CloseHandle(snap)
    except Exception:
        return None


@dataclass
class ResourceProfile:
    """Non-overlapping timing/memory counters. Missing → UNAVAILABLE, never silent 0."""

    bank_construction_s: float | None = None
    relabel_s: float | None = None
    cache_hits: int | None = None
    cache_misses: int | None = None
    sampler_overhead_s: float | None = None
    gradient_updates: int | None = None
    env_interaction_s: float | None = None
    checkpoint_publish_s: float | None = None
    reconstruction_interactions: int | None = None
    failed_attempts: int = 0
    peak_rss_bytes: int | None = None
    peak_tree_rss_bytes: int | None = None
    active_wall_s: float | None = None
    calibration_overhead_s: float | None = None
    notes: dict[str, Any] = field(default_factory=dict)

    def sample_memory(self) -> None:
        _, working, peak = memory_bytes()
        if peak is not None:
            self.peak_rss_bytes = max(self.peak_rss_bytes or 0, int(peak))
        if working is not None:
            self.peak_rss_bytes = max(self.peak_rss_bytes or 0, int(working))
        tree = process_tree_rss_bytes()
        if tree is not None:
            self.peak_tree_rss_bytes = max(self.peak_tree_rss_bytes or 0, int(tree))

    def timed(self, field_name: str):
        profile = self

        class _Timer:
            def __enter__(self_inner):
                self_inner.t0 = perf_counter()
                return self_inner

            def __exit__(self_inner, *exc):
                elapsed = perf_counter() - self_inner.t0
                current = getattr(profile, field_name)
                setattr(profile, field_name, (0.0 if current is None else float(current)) + elapsed)
                profile.sample_memory()

        return _Timer()

    def to_row(self) -> dict[str, Any]:
        def fmt(value):
            return UNAVAILABLE if value is None else value

        return {
            "bank_construction_s": fmt(self.bank_construction_s),
            "relabel_s": fmt(self.relabel_s),
            "cache_hits": fmt(self.cache_hits),
            "cache_misses": fmt(self.cache_misses),
            "sampler_overhead_s": fmt(self.sampler_overhead_s),
            "gradient_updates": fmt(self.gradient_updates),
            "env_interaction_s": fmt(self.env_interaction_s),
            "checkpoint_publish_s": fmt(self.checkpoint_publish_s),
            "reconstruction_interactions": fmt(self.reconstruction_interactions),
            "failed_attempts": self.failed_attempts,
            "peak_rss_bytes": fmt(self.peak_rss_bytes),
            "peak_tree_rss_bytes": fmt(self.peak_tree_rss_bytes),
            "active_wall_s": fmt(self.active_wall_s),
            "calibration_overhead_s": fmt(self.calibration_overhead_s),
            **self.notes,
        }
