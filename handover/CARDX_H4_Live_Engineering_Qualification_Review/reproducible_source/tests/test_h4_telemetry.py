"""H4 component telemetry export (offline)."""
from __future__ import annotations

import numpy as np

from cardx.event_reward import events_from_archive_row
from cardx.h4.composer import archived_modular_specs
from cardx.h4.telemetry import TelemetryAccumulator


def test_telemetry_export_fields():
    specs = archived_modular_specs()
    acc = TelemetryAccumulator(specs["B"], population="fixture")
    pre = np.asarray([0, 0, 0.1, 0, 2, 0, 0.3, 0.5], dtype=np.float64)
    nxt = np.asarray([0.2, 0, 0.2, 0, 2, 0, 0.3, 0.1], dtype=np.float64)
    action = np.zeros(2)
    ordinary = events_from_archive_row(
        success=False,
        native_collision=False,
        geometric_overlap=False,
        timeout=False,
        terminated=False,
        truncated=False,
        minimum_clearance=0.1,
    )
    unsafe = events_from_archive_row(
        success=False,
        native_collision=True,
        geometric_overlap=False,
        timeout=False,
        terminated=True,
        truncated=False,
        minimum_clearance=-0.05,
    )
    acc.update(pre, action, nxt, ordinary)
    acc.update(pre, action, nxt, unsafe)
    out = acc.export()
    assert out["schema"] == "h4_component_telemetry_v0"
    assert out["n_steps"] == 2
    assert out["n_unsafe"] == 1
    assert out["n_protected"] == 1
    assert "progress_clip@1" in out["terms"]
    assert "clearance_normalized@1" in out["terms"]
    assert out["canonical_fields"]["unsafe_episode"]
    assert "identity" in out
