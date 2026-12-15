"""Reproduce and lock coherent H2 adapter ↔ H4 modular authorization scopes."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.auth_seal import seal_authorization
from cardx.event_reward import CANDIDATE_C_REWARD_ID
from cardx.h2.adapter import LiveAdapterConfig, LiveExecutionAdapter
from cardx.h2.contracts import ArmSpec, ReplayRegime, TaskMode
from cardx.h2.engine import LiveExecutionDenied
from cardx.h2.registry import admit_search
from cardx.h2.source import bind_existing_frozen_donor
from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h4.contracts import ModularSpecError
from cardx.h4.integration import admit_authorized_modular_live, seal_modular_artifact


def _state(tmp_path: Path, reward_id: str):
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    arms = [
        ArmSpec(
            "arm_B",
            reward_id,
            "a" * 64,
            "L_B",
            0,
            1,
            2,
            3,
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=0.5,
            donor_digest=donor.donor_digest,
        )
    ]
    return admit_search(
        search_id="h4-auth-scope",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_UNIFORM_FULL",
        arms=arms,
        donor=donor,
        live_execution_enabled=False,
    )


def test_reproduce_scope_mismatch_h4_only_rejected_by_adapter(tmp_path: Path):
    """H4-only scope fails the actual H2 LiveExecutionAdapter owner."""
    auth = seal_authorization(
        {
            "authorized": True,
            "scope": "H4_LIVE_ENGINEERING_QUALIFICATION",
            "live_execution_enabled": True,
            "require_immutable_digest": True,
            "authorization_id": "mismatch-h4-only",
            "execution_mode": "LIVE_SMOKE",
            "interaction_limits": {"train_probe": 100, "development": 0, "reconstruction": 10},
            "modular_live_enabled": True,
        }
    )
    path = tmp_path / "auth_h4_only.json"
    path.write_text(json.dumps(auth), encoding="utf-8")
    state = _state(tmp_path, CANDIDATE_C_REWARD_ID)
    adapter = LiveExecutionAdapter(
        state, tmp_path / "run", LiveAdapterConfig(authorization_path=path, require_live_flag=True)
    )
    adapter.state.live_execution_enabled = True
    with pytest.raises(LiveExecutionDenied, match="authorization scope invalid"):
        adapter._require_authorization()


def test_reproduce_scope_mismatch_h2_only_rejected_by_h4_admit(tmp_path: Path):
    """Plain H2_LIVE_OR_SMOKE without H4 qualification fails modular admission."""
    maps = archived_modular_specs()
    art = tmp_path / "mod_c.json"
    identity = seal_modular_artifact(maps["C"], art, reward_id="h4_mod_c")
    auth = {
        "authorized": True,
        "scope": "H2_LIVE_OR_SMOKE",
        "live_execution_enabled": True,
        "modular_live_enabled": True,
        "modular_reward_identity": identity,
        "modular_spec_sha256": maps["C"].content_digest(),
    }
    with pytest.raises(ModularSpecError, match="H4_LIVE_LAUNCH_FORBIDDEN|H4 qualification"):
        admit_authorized_modular_live(authorization=auth, modular_artifact=art)


def test_coherent_authorization_accepted_by_adapter_and_h4(tmp_path: Path):
    maps = archived_modular_specs()
    art = tmp_path / "mod_c.json"
    identity = seal_modular_artifact(maps["C"], art, reward_id="h4_mod_c")
    auth = seal_authorization(
        {
            "authorized": True,
            "scope": "H2_LIVE_OR_SMOKE",
            "h4_qualification": "H4_LIVE_ENGINEERING_QUALIFICATION",
            "execution_mode": "LIVE_SMOKE",
            "live_execution_enabled": True,
            "require_immutable_digest": True,
            "authorization_id": "coherent-h4",
            "modular_live_enabled": True,
            "modular_candidate_ids": ["arm_B", "arm_C"],
            "modular_artifact": str(art),
            "modular_reward_identity": identity,
            "modular_spec_sha256": maps["C"].content_digest(),
            "donor": {
                "expected_digest": "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f",
            },
            "interaction_limits": {"train_probe": 12000, "development": 0, "reconstruction": 1200},
        }
    )
    path = tmp_path / "auth_coherent.json"
    path.write_text(json.dumps(auth), encoding="utf-8")
    state = _state(tmp_path, identity["reward_id"])
    adapter = LiveExecutionAdapter(
        state, tmp_path / "run", LiveAdapterConfig(authorization_path=path, require_live_flag=True)
    )
    adapter.state.live_execution_enabled = True
    loaded = adapter._require_authorization()
    assert loaded["h4_qualification"] == "H4_LIVE_ENGINEERING_QUALIFICATION"
    admitted = admit_authorized_modular_live(authorization=loaded, modular_artifact=art)
    assert admitted.modular_spec_sha256 == maps["C"].content_digest()
