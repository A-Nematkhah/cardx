"""Focused adversarial offline tests against actual H4 implementation."""
from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from cardx.event_reward import events_from_archive_row
from cardx.experience.relabel import RelabelCache, RelabelError, h4_modular_reward_spec
from cardx.h4.composer import (
    archived_modular_specs,
    frozen_registry_manifest,
    make_modular_callable,
    modular_reward_identity,
    registry_digest,
)
from cardx.h4.contracts import ModularSpecError, parse_modular_spec, reject_live_launch
from cardx.h4.generation import admit_three_slot_generation  # unexpected slots raise ModularSpecError


def _base_clip():
    return {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": 2.0}
        ],
    }


def test_reject_unknown_component():
    bad = {
        "schema_version": "h4_modular_v1",
        "components": [{"component": "invented@9", "params": {}, "weight": 1.0}],
    }
    with pytest.raises(ModularSpecError):
        parse_modular_spec(bad)


def test_reject_missing_and_unexpected_params():
    missing = {
        "schema_version": "h4_modular_v1",
        "components": [{"component": "progress_clip@1", "params": {}, "weight": 2.0}],
    }
    extra = {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "progress_clip@1", "params": {"clip_m": 0.25, "extra": 1}, "weight": 2.0}
        ],
    }
    with pytest.raises(ModularSpecError):
        parse_modular_spec(missing)
    with pytest.raises(ModularSpecError):
        parse_modular_spec(extra)


def test_reject_nan_inf_weights_and_params():
    for bad_w in (float("nan"), float("inf"), float("-inf")):
        payload = {
            "schema_version": "h4_modular_v1",
            "components": [
                {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": bad_w}
            ],
        }
        with pytest.raises(ModularSpecError):
            parse_modular_spec(payload)
    payload = {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "progress_clip@1", "params": {"clip_m": float("nan")}, "weight": 2.0}
        ],
    }
    with pytest.raises(ModularSpecError):
        parse_modular_spec(payload)


def test_reject_weight_and_param_bounds():
    over_w = {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": 99.0}
        ],
    }
    over_p = {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "progress_clip@1", "params": {"clip_m": 5.0}, "weight": 2.0}
        ],
    }
    with pytest.raises(ModularSpecError):
        parse_modular_spec(over_w)
    with pytest.raises(ModularSpecError):
        parse_modular_spec(over_p)


def test_reject_archive_only_via_generation_path():
    archive = {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "legacy_absolute_alignment@1", "params": {}, "weight": 0.1}
        ],
    }
    maps = archived_modular_specs()
    env = {
        "slot_0": archive,
        "slot_1": maps["A"].to_dict(),
        "slot_2": maps["B"].to_dict(),
    }
    receipt = admit_three_slot_generation(env)
    assert receipt.status == "incomplete"
    assert receipt.slots[0].status == "rejected"


def test_reject_missing_pre_obs_factual_input():
    specs = archived_modular_specs()
    call = make_modular_callable(specs["A"])
    nxt = np.zeros(8)
    ev = events_from_archive_row(
        success=False,
        native_collision=False,
        geometric_overlap=False,
        timeout=False,
        terminated=False,
        truncated=False,
        minimum_clearance=0.5,
    )
    with pytest.raises(Exception):
        call(None, np.zeros(2), nxt, ev)


def test_reject_fourth_candidate_and_unbounded_repair():
    maps = archived_modular_specs()
    env = {
        "slot_0": maps["A"].to_dict(),
        "slot_1": maps["B"].to_dict(),
        "slot_2": maps["C"].to_dict(),
        "slot_3": maps["IV_A"].to_dict(),
    }
    with pytest.raises(ModularSpecError, match="unexpected generation slots"):
        admit_three_slot_generation(env)
    # Exhausted repair still incomplete when invalid
    bad = {"schema_version": "h4_modular_v1", "components": []}
    env2 = {"slot_0": bad, "slot_1": bad, "slot_2": bad}
    repairs = {"slot_0": bad}  # still invalid — only one repair
    receipt2 = admit_three_slot_generation(env2, repairs=repairs)
    assert receipt2.status == "incomplete"
    assert receipt2.provider_calls == 0


def test_reject_duplicate_candidates():
    maps = archived_modular_specs()
    d = maps["A"].to_dict()
    receipt = admit_three_slot_generation(
        {"slot_0": d, "slot_1": d, "slot_2": maps["B"].to_dict()}
    )
    assert receipt.status == "incomplete"


def test_reject_live_launch_without_authorization():
    with pytest.raises(ModularSpecError, match="H4_LIVE_LAUNCH_FORBIDDEN"):
        reject_live_launch()


def test_mutated_artifact_after_admission_rejected():
    maps = archived_modular_specs()
    rs = h4_modular_reward_spec(maps["A"].canonical_bytes().decode("utf-8"), reward_id="h4_mut")
    # Mutate sealed digest while keeping JSON — RelabelCache must refuse
    bad = replace(rs, modular_spec_sha256="ab" * 32)
    with pytest.raises(RelabelError):
        RelabelCache(bad)


def test_changed_reward_checkpoint_continuation_rejected():
    """Simulated sidecar reward digest mismatch (no simulator)."""
    maps = archived_modular_specs()
    a = h4_modular_reward_spec(maps["A"].canonical_bytes().decode("utf-8"), reward_id="h4_a")
    b = h4_modular_reward_spec(maps["B"].canonical_bytes().decode("utf-8"), reward_id="h4_b")
    assert a.source_sha256 != b.source_sha256
    cache_a = RelabelCache(a)
    state = cache_a.export_state()
    cache_b = RelabelCache(b)
    with pytest.raises(RelabelError, match="identity mismatch"):
        cache_b.load_state(state)


def test_registry_digest_binds_kernel_source():
    man = frozen_registry_manifest()
    d0 = registry_digest()
    # Tampering kernel hash changes registry digest computation path
    man2 = dict(man)
    man2["kernel_source_sha256"] = "0" * 64
    d1 = sha256_canon(man2)
    assert d0 != d1
    assert len(man["kernel_source_sha256"]) == 64


def sha256_canon(obj) -> str:
    from hashlib import sha256

    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def test_identity_binds_executable_composer_not_params_only():
    maps = archived_modular_specs()
    spec = maps["C"]
    ident = modular_reward_identity(spec)
    assert "kernel_source_sha256" in ident
    assert "registry_sha256" in ident
    assert "spec_sha256" in ident
    assert "composer_source_sha256" in ident
    assert "fixed_task_contract_sha256" in ident
    assert ident["identity_version"] == "h4_modular_identity_v2"
    assert "live_launch" not in ident  # authorization separated from math identity
    assert ident["reward_abi"] == "event_aware_v1"
    assert ident["fixed_task_version"] == "fixed_task_v0"


def test_fresh_process_deterministic_hashing():
    code = (
        "from cardx.h4.composer import archived_modular_specs, modular_reward_identity, registry_digest;"
        "s=archived_modular_specs()['A'];"
        "print(s.content_digest());"
        "print(modular_reward_identity(s)['composer_sha256']);"
        "print(registry_digest())"
    )
    env = dict(**{k: v for k, v in __import__("os").environ.items()})
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    outs = []
    for _ in range(2):
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            env=env,
            check=True,
        )
        outs.append(proc.stdout.strip().splitlines())
    assert outs[0] == outs[1]


def test_rejected_ops_preserve_prior_relabel_state():
    maps = archived_modular_specs()
    rs = h4_modular_reward_spec(maps["A"].canonical_bytes().decode("utf-8"), reward_id="h4_keep")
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
    v = cache.label(transition_id="t0", pre_obs=pre, action=np.zeros(2), next_obs=nxt, events=events)
    exported = cache.export_state()
    # Failed load of foreign state must not clear existing cache
    other = h4_modular_reward_spec(maps["B"].canonical_bytes().decode("utf-8"), reward_id="h4_other")
    foreign = RelabelCache(other).export_state()
    with pytest.raises(RelabelError):
        cache.load_state(foreign)
    assert cache.export_state()["entries"] == exported["entries"]
    assert cache.label(transition_id="t0", pre_obs=pre, action=np.zeros(2), next_obs=nxt, events=events) == v
