"""Offline H1/H2 integration path checks (no simulator / no live train)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from cardx.event_reward import events_from_archive_row
from cardx.experience.relabel import RelabelCache
from cardx.h4.composer import archived_modular_specs
from cardx.h4.contracts import ModularSpecError
from cardx.h4.integration import (
    ModularEventAwareReward,
    assert_reward_digest_unchanged,
    h2_reward_spec_for_live,
    integration_contract_receipt,
    load_modular_reward_spec_from_artifact,
    seal_modular_artifact,
)


def test_seal_and_fresh_load_roundtrip(tmp_path: Path):
    maps = archived_modular_specs()
    art = tmp_path / "reward_c_modular.json"
    seal_modular_artifact(maps["C"], art, allow_archive_only=False)
    rs = load_modular_reward_spec_from_artifact(art)
    cache = RelabelCache(rs)
    reward = ModularEventAwareReward(maps["C"])
    assert reward.abi == "event_aware_v1"
    pre = np.asarray([0, 0, 0.1, 0, 2, 0, 0.3, 0.5], dtype=np.float64)
    nxt = np.asarray([0.2, 0, 0.2, 0, 2, 0, 0.3, 0.15], dtype=np.float64)
    ev = events_from_archive_row(
        success=False,
        native_collision=False,
        geometric_overlap=False,
        timeout=False,
        terminated=False,
        truncated=False,
        minimum_clearance=0.15,
    )
    total, comps = reward(pre, np.zeros(2), nxt, ev)
    assert "fixed_task" in comps
    labeled = cache.label(
        transition_id="t1",
        pre_obs=pre,
        action=np.zeros(2),
        next_obs=nxt,
        events={
            "success": False,
            "native_collision": False,
            "geometric_overlap": False,
            "timeout": False,
            "terminated": False,
            "truncated": False,
            "minimum_clearance": 0.15,
        },
    )
    assert np.float32(total) == labeled


def test_live_h2_path_fail_closed_for_modular():
    with pytest.raises(ModularSpecError, match="H4_LIVE_LAUNCH_FORBIDDEN"):
        h2_reward_spec_for_live("h4_modular_v1__deadbeef", modular_artifact="x.json")
    with pytest.raises(ModularSpecError, match="H4_LIVE_LAUNCH_FORBIDDEN"):
        h2_reward_spec_for_live("fixed_task_v0__progress_clip025_quadclear03_stall005_v0", modular_artifact="x.json")


def test_changed_reward_digest_gate():
    maps = archived_modular_specs()
    from cardx.experience.relabel import h4_modular_reward_spec

    a = h4_modular_reward_spec(maps["A"].canonical_bytes().decode(), reward_id="a")
    b = h4_modular_reward_spec(maps["B"].canonical_bytes().decode(), reward_id="b")
    assert_reward_digest_unchanged(a.source_sha256, a)
    with pytest.raises(ModularSpecError, match="changed-reward"):
        assert_reward_digest_unchanged(a.source_sha256, b)


def test_integration_contract_lists_existing_paths():
    receipt = integration_contract_receipt()
    assert receipt["no_second_engine"] is True
    assert receipt["live_launch"] == "forbidden_until_authorization"
    assert "RelabelCache" in receipt["paths"]["RelabelCache"]
