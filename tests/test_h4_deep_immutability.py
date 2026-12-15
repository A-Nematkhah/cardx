"""Regression: admitted modular specs must be deeply immutable."""
from __future__ import annotations

import pytest

from cardx.h4.contracts import ModularRewardSpec, ModularSpecError, TermSpec, parse_modular_spec


def _valid_payload():
    return {
        "schema_version": "h4_modular_v1",
        "components": [
            {"component": "progress_clip@1", "params": {"clip_m": 0.25}, "weight": 2.0}
        ],
    }


def test_params_mutation_rejected_and_digest_stable():
    """Original defect: mutating nested params succeeded despite frozen dataclass."""
    spec = parse_modular_spec(_valid_payload())
    before = spec.content_digest()
    with pytest.raises((TypeError, AttributeError)):
        spec.components[0].params["clip_m"] = 999
    assert spec.content_digest() == before
    assert float(spec.components[0].params["clip_m"]) == 0.25


def test_direct_invalid_termspec_rejected():
    with pytest.raises(ModularSpecError):
        TermSpec("progress_clip@1", {"clip_m": 999.0}, 2.0)
    with pytest.raises(ModularSpecError):
        TermSpec("progress_clip@1", {"clip_m": 0.25}, -1.0)
    with pytest.raises(ModularSpecError):
        TermSpec("invented@1", {}, 1.0)


def test_direct_invalid_modular_spec_rejected():
    good = TermSpec("progress_clip@1", {"clip_m": 0.25}, 2.0)
    with pytest.raises(ModularSpecError):
        ModularRewardSpec(schema_version="wrong", components=(good,))
    archive = TermSpec("legacy_absolute_alignment@1", {}, 0.1)
    with pytest.raises(ModularSpecError):
        ModularRewardSpec(
            schema_version="h4_modular_v1",
            components=(archive,),
            allow_archive_only=False,
        )
