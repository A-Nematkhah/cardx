"""H2 admission and live-denial tests."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.h2.contracts import ArmSpec, TaskMode
from cardx.h2.registry import AdmissionError, admit_search


def test_unknown_policy_rejected():
    with pytest.raises(AdmissionError):
        admit_search(
            search_id="x",
            task=TaskMode.A_BEST_FEASIBLE_AT_H,
            policy="NOT_A_POLICY",
            arms=[ArmSpec("a", "r", "a" * 8, "L", 0, 1, 2, 3)],
        )


def test_launcher_denies_live(tmp_path):
    import subprocess
    import sys

    cfg = Path(__file__).resolve().parents[1] / "configs/h2_astra_reference_v1.json"
    proc = subprocess.run(
        [sys.executable, "-B", str(Path(__file__).resolve().parents[1] / "scripts/run_h2_search.py"),
         "--config", str(cfg), "--mode", "live"],
        cwd=str(Path(__file__).resolve().parents[1]),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert "LIVE_EXECUTION_DENIED" in proc.stdout


def test_shared_config_nonexecutable():
    cfg = json.loads((Path(__file__).resolve().parents[1] / "configs/h2_shared_ppt_v1.json").read_text(encoding="utf-8"))
    assert cfg["live_execution_enabled"] is False
    assert cfg["executable"] is False
    assert cfg["differential_allocation_evidence_status"] == "INSUFFICIENT"
