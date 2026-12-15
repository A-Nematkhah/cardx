"""Sealed modular artifact integrity (offline)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cardx.h4.composer import archived_modular_specs, modular_reward_identity
from cardx.h4.contracts import ModularSpecError
from cardx.h4.integration import (
    load_modular_reward_spec_from_artifact,
    seal_modular_artifact,
    verify_sealed_modular_artifact,
)


def test_seal_verify_roundtrip(tmp_path: Path):
    maps = archived_modular_specs()
    art = tmp_path / "mod_c.json"
    identity = seal_modular_artifact(maps["C"], art, reward_id="h4_mod_c")
    mspec, meta = verify_sealed_modular_artifact(art, expected_identity=identity)
    assert mspec.content_digest() == maps["C"].content_digest()
    assert meta["identity"]["composer_sha256"] == identity["composer_sha256"]
    rs = load_modular_reward_spec_from_artifact(art, expected_identity=identity)
    assert rs.modular_spec_sha256 == maps["C"].content_digest()


def test_mutated_json_rejected(tmp_path: Path):
    maps = archived_modular_specs()
    art = tmp_path / "mod_a.json"
    identity = seal_modular_artifact(maps["A"], art)
    # Mutate artifact bytes after seal
    payload = json.loads(art.read_text(encoding="utf-8"))
    payload["components"][0]["weight"] = 1.5
    art.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ModularSpecError):
        verify_sealed_modular_artifact(art, expected_identity=identity)


def test_missing_completeness_rejected(tmp_path: Path):
    maps = archived_modular_specs()
    art = tmp_path / "mod_b.json"
    seal_modular_artifact(maps["B"], art)
    Path(str(art) + ".complete").unlink()
    with pytest.raises(ModularSpecError, match="incomplete"):
        verify_sealed_modular_artifact(art)


def test_overwrite_forbidden(tmp_path: Path):
    maps = archived_modular_specs()
    art = tmp_path / "mod.json"
    seal_modular_artifact(maps["A"], art)
    with pytest.raises(ModularSpecError, match="overwrite"):
        seal_modular_artifact(maps["B"], art)


def test_unauthorized_live_still_rejected():
    from cardx.h4.integration import h2_reward_spec_for_live

    with pytest.raises(ModularSpecError, match="H4_LIVE_LAUNCH_FORBIDDEN"):
        h2_reward_spec_for_live("h4_modular_v1__abc", modular_artifact="x.json")
