"""H4 modular identity binding and RelabelCache admission (offline)."""
from __future__ import annotations

import json

import numpy as np
import pytest

from cardx.experience.relabel import RelabelCache, RelabelError, h4_modular_reward_spec
from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h4.contracts import ModularSpecError, reject_live_launch


def test_identity_changes_with_weight():
    specs = archived_modular_specs()
    a = specs["A"]
    payload = a.to_dict()
    payload["components"][0]["weight"] = 1.5
    from cardx.h4.contracts import parse_modular_spec

    b = parse_modular_spec(payload)
    assert modular_reward_identity(a)["composer_sha256"] != modular_reward_identity(b)["composer_sha256"]


def test_relabel_cache_modular_labels():
    specs = archived_modular_specs()
    rs = h4_modular_reward_spec(
        specs["A"].canonical_bytes().decode("utf-8"),
        reward_id="h4_test_A",
        allow_archive_only=False,
    )
    cache = RelabelCache(rs)
    events = {
        "success": False,
        "native_collision": False,
        "geometric_overlap": False,
        "timeout": False,
        "terminated": False,
        "truncated": False,
        "minimum_clearance": 0.5,
    }
    pre = np.asarray([0, 0, 0.1, 0, 1, 0, 0.3, 0.5], dtype=np.float64)
    nxt = np.asarray([0.2, 0, 0.2, 0, 1, 0, 0.3, 0.5], dtype=np.float64)
    action = np.zeros(2)
    v1 = cache.label(
        transition_id="t0",
        pre_obs=pre,
        action=action,
        next_obs=nxt,
        events=events,
    )
    v2 = cache.label(
        transition_id="t0",
        pre_obs=pre,
        action=action,
        next_obs=nxt,
        events=events,
    )
    assert v1 == v2
    assert cache.hits == 1
    assert cache.misses == 1


def test_digest_mismatch_rejected():
    specs = archived_modular_specs()
    rs = h4_modular_reward_spec(specs["A"].canonical_bytes().decode("utf-8"), reward_id="h4_x")
    # Corrupt digest
    from dataclasses import replace

    bad = replace(rs, modular_spec_sha256="0" * 64)
    with pytest.raises(RelabelError):
        RelabelCache(bad)


def test_live_launch_forbidden():
    with pytest.raises(ModularSpecError):
        reject_live_launch()


def test_legacy_identity_untouched():
    from cardx.event_reward import reference_reward_identity

    before = reference_reward_identity()["composer_sha256"]
    _ = archived_modular_specs()
    after = reference_reward_identity()["composer_sha256"]
    assert before == after
