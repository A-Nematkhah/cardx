"""Strict H4 modular schema / registry tests (offline)."""
from __future__ import annotations

import json

import pytest

from cardx.h4.contracts import ModularSpecError, parse_modular_spec


def _ok_progress():
    return {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": 2.0}
        ],
    }


def test_accepts_valid_spec():
    spec = parse_modular_spec(_ok_progress())
    assert spec.content_digest() == parse_modular_spec(spec.canonical_bytes()).content_digest()


def test_rejects_unknown_field():
    bad = {**_ok_progress(), "extra": 1}
    with pytest.raises(ModularSpecError):
        parse_modular_spec(bad)


def test_rejects_unknown_component():
    bad = {
        "schema_version": "h4_modular_v1",
        "components": [{"component": "nope@1", "params": {}, "weight": 1.0}],
    }
    with pytest.raises(ModularSpecError):
        parse_modular_spec(bad)


def test_rejects_boolean_weight():
    bad = {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": True}
        ],
    }
    with pytest.raises(ModularSpecError):
        parse_modular_spec(bad)


def test_rejects_zero_and_negative_weight():
    for w in (0.0, -1.0):
        bad = {
            "schema_version": "h4_modular_v1",
            "components": [
                {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": w}
            ],
        }
        with pytest.raises(ModularSpecError):
            parse_modular_spec(bad)


def test_rejects_archive_only_in_proposals():
    bad = {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "legacy_absolute_alignment@1", "params": {}, "weight": 0.1}
        ],
    }
    with pytest.raises(ModularSpecError):
        parse_modular_spec(bad, allow_archive_only=False)
    ok = parse_modular_spec(bad, allow_archive_only=True)
    assert ok.components[0].component == "legacy_absolute_alignment@1"


def test_rejects_duplicate_json_keys():
    text = (
        '{"schema_version":"h4_modular_v1","schema_version":"h4_modular_v1",'
        '"components":[{"component":"progress_clip@1","params":{"clip_m":0.25},"weight":2}]}'
    )
    with pytest.raises(ModularSpecError):
        parse_modular_spec(text)


def test_rejects_duplicate_component_instance():
    bad = {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": 2.0},
            {"component": "progress_clip@1", "params": {"clip_m": 0.5}, "weight": 1.0},
        ],
    }
    with pytest.raises(ModularSpecError):
        parse_modular_spec(bad)


def test_order_affects_digest():
    a = {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": 2.0},
            {"component": "stall@1", "params": {"speed_m_s": 0.05, "goal_distance_m": 1.0}, "weight": 0.05},
        ],
    }
    b = {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "stall@1", "params": {"speed_m_s": 0.05, "goal_distance_m": 1.0}, "weight": 0.05},
            {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": 2.0},
        ],
    }
    assert parse_modular_spec(a).content_digest() != parse_modular_spec(b).content_digest()


def test_parent_metadata_excluded_from_digest():
    base = _ok_progress()
    with_meta = {**base, "parent_metadata": {"note": "x"}}
    d0 = parse_modular_spec(base).content_digest()
    d1 = parse_modular_spec(with_meta).content_digest()
    assert d0 == d1
