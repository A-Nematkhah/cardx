"""Illustrative integrated pipeline cases A–I (not execution qualification)."""
from __future__ import annotations

from cardx.integrated.pipeline import IntegratedOfflinePipeline, ThinScheduleNote


def test_thin_schedule_now_in_h2_engine():
    note = ThinScheduleNote()
    assert note.exists_in_h2_engine is True
    assert note.policy_id == "SHARED_THIN_3_V1"
    assert note.scientific_qualification == "NOT_CLAIMED"
    assert note.illustrative_only is True


def test_pipeline_cases_a_through_i_illustrative_only():
    pipe = IntegratedOfflinePipeline()
    out = pipe.run_all()
    assert out["qualification_label"] == "ILLUSTRATIVE_CONTRACT_ONLY"
    assert out["simulator_interactions"] == 0
    assert out["h3_enabled"] is False
    assert out["component_cache"] == "OFF"
    assert out["cases"]["A"]["generation_complete"] is True
    assert out["cases"]["B"]["h5_authorizes_training"] is False
    assert out["cases"]["C"]["no_h5_edit"] is True
    assert out["cases"]["D"]["duplicate_rejected"] is True
    assert out["cases"]["E"]["action"] == "ABSTAIN"
    assert out["cases"]["F"]["runner_up_release"] is False
    assert out["cases"]["G"]["double_charge"] is False
    assert out["cases"]["H"]["budget_exhaustion_caught"] is True
    assert out["cases"]["I"]["stale_or_changed_reward_rejected"] is True
