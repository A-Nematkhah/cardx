"""No physical launches, grants or held-out access."""
from io import BytesIO
from types import SimpleNamespace

import pytest

from cardx import g2_grant as g
from cardx.g2_live import live_environment, wait_ready
from cardx.g2_memory import HostWindow, remaining_bytes
from cardx.resources import BudgetExceeded


def test_host_window():
    values = iter([120, 93, 110, 123])
    w = HostWindow(lambda: [next(values)])
    for _ in range(4):
        w.sample()
    assert w.report()["peak_increment"] == 27
    assert w.report()["resident_increment"] == 0
    with pytest.raises(BudgetExceeded):
        HostWindow(lambda: [None]).sample()


def test_pending():
    assert remaining_bytes(100, 80) == 20
    assert remaining_bytes(100, 101) == 0
    with pytest.raises(BudgetExceeded):
        remaining_bytes(100, -1)


def test_capacity(monkeypatch):
    monkeypatch.setattr(g, "process_tree_rss_bytes", lambda: 1234567)
    monkeypatch.setattr(g.shutil, "disk_usage", lambda _: SimpleNamespace(free=200 << 30))
    baseline = 9 << 30
    available = baseline
    monkeypatch.setattr(g, "memory_bytes", lambda: [available])
    probe = dict(archived_max_tree_rss=3 << 30, memory={"MemAvailable": 8 << 30})
    pre = g.capacity(probe, setup={"peak_increment": 2 << 30})
    assert pre["pending_simulator_bytes"] == 3 << 30
    available -= 2 << 30
    window = dict(last=available, minimum=available, baseline=baseline)
    post = g.capacity(probe, live=window)
    assert post["pending_simulator_bytes"] == 1 << 30
    assert pre["margins"] == post["margins"]
    assert post["ram_floor_bytes"] == 4 << 30
    smaller = g.capacity(probe, ram_floor=3 << 30)
    assert smaller["ram_floor_bytes"] == 3 << 30
    assert smaller["pending_simulator_bytes"] == 3 << 30
    available -= 1 << 29
    later = g.capacity(probe, live=window, ram_floor=3 << 30)
    assert later["pending_simulator_bytes"] == 1 << 30
    assert later["margins"]["available_ram"] == post["margins"]["available_ram"] + (1 << 29)
    with pytest.raises(BudgetExceeded):
        g.capacity(probe, live=dict(window, minimum=g.RAM_FLOOR-1))


def test_no_unreserved_launch():
    with pytest.raises(PermissionError):
        with live_environment(None, None, "development", 42):
            pytest.fail("Offline launch")


def test_bad_ready():
    session = SimpleNamespace(check=lambda: None, minimum_ram=1)
    process = SimpleNamespace(stdout=BytesIO(b"OLD_SESSION\n"))
    window = SimpleNamespace(report=lambda: {"minimum": 100})
    with pytest.raises(ConnectionError):
        wait_ready(process, session, {}, window)


def test_transient_floor():
    session = SimpleNamespace(check=lambda: None, minimum_ram=101)
    process = SimpleNamespace(stdout=BytesIO(b"G2_READY\n"))
    window = SimpleNamespace(report=lambda: {"minimum": 100})
    with pytest.raises(BudgetExceeded):
        wait_ready(process, session, {}, window)


def test_settled_capacity_uses_low_water_mark(monkeypatch):
    from contextlib import nullcontext
    monkeypatch.setattr(g.subprocess, "Popen", lambda *a, **kw: nullcontext(SimpleNamespace(poll=lambda: None)))
    values = iter([950, 700, 930])
    monkeypatch.setattr(g, "HostWindow", lambda: HostWindow(lambda: [next(values)]))
    monkeypatch.setattr(g, "sleep", lambda _: None)
    monkeypatch.setattr(g, "capacity", lambda *a, **k: dict(
        host_available=930, host_required_bytes=800, margins={}))
    result = g.settled_capacity({})
    assert result["host_available"] == 700
    assert result["margins"]["available_ram"] == -100
