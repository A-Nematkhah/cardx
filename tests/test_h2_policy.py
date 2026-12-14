"""Offline H2 policy tests — Astra fixtures + Shared PPT schedules."""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from cardx.h2.contracts import (
    H,
    ArmSpec,
    ReplayRegime,
    TaskMode,
    planned_shared_ppt_cost,
    priority_key,
)
from cardx.h2.engine import OfflineSearchEngine
from cardx.h2.registry import admit_search
from cardx.h2.replay import PrefixReplayer, load_a3
from cardx.h2.source import bind_existing_frozen_donor

ROOT = Path(__file__).resolve().parents[1]
A3 = ROOT / "handover/CARDX_H2_Deep_Research_and_Architecture_Design/A3_SYNTHETIC_INPUTS.csv"
A5 = ROOT / "handover/CARDX_H2_Deep_Research_and_Architecture_Design/A5_SYNTHETIC_RESULTS.csv"


def _arms4():
    return [
        ArmSpec(
            candidate_id=cid,
            reward_id=f"r_{cid}",
            reward_sha256=f"{cid}" * 8,
            lineage=f"L_{cid}",
            ordinal=i,
            network_seed=10 + i,
            learner_seed=20 + i,
            train_env_seed=30 + i,
        )
        for i, cid in enumerate(["a", "b", "c", "d"])
    ]


def _run(policy: str, case: str) -> dict:
    store = load_a3(A3)
    state = admit_search(
        search_id=f"t-{policy}-{case}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy=policy,
        arms=_arms4(),
        live_execution_enabled=False,
    )
    return OfflineSearchEngine(state, PrefixReplayer(store, case), case_name=case, max_intents=80).run()


def _a5_rows():
    with A5.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def test_priority_key_lexicographic():
    # safer with fewer unsafe beats higher clean outside tier? 
    # y=1,z=8 vs y=3,z=15: first is risk-eligible (0,...), second (1,...)
    assert priority_key(8, 1, 0) < priority_key(15, 3, 0)
    # within tier, more clean wins
    assert priority_key(12, 1, 1) < priority_key(11, 1, 0)


@pytest.mark.parametrize("case", ["fast", "slow", "late", "plateau"])
def test_astra_A_selected_and_cost(case):
    result = _run("A", case)
    expect = next(r for r in _a5_rows() if r["case"] == case and r["method"] == "A")
    assert result["selected"] == (expect["selected_screen"] or None) or (
        result["selected"] is None and expect["selected_screen"] == ""
    )
    if expect["selected_screen"]:
        assert result["selected"] == expect["selected_screen"]
    assert result["committed_train"] == int(float(expect["committed_train"]))


@pytest.mark.parametrize("case", ["fast", "slow"])
def test_astra_D_and_D_no_probe_costs(case):
    for method in ("D", "D_no_probe"):
        result = _run(method, case)
        expect = next(r for r in _a5_rows() if r["case"] == case and r["method"] == method)
        assert result["committed_train"] == int(float(expect["committed_train"]))
        if expect["selected_screen"]:
            assert result["selected"] == expect["selected_screen"]


def test_shared_ppt_planned_costs():
    with_probe = planned_shared_ppt_cost(n_promoted_to_second=3, n_finalists=2, probe=True)
    no_probe = planned_shared_ppt_cost(n_promoted_to_second=2, n_finalists=2, probe=False)
    assert with_probe["total_committed_train"] == 1_100_000
    assert no_probe["total_committed_train"] == 1_050_000
    assert abs(with_probe["nominal_reduction"] - (700_000 / 1_800_000)) < 1e-9
    assert abs(no_probe["nominal_reduction"] - (750_000 / 1_800_000)) < 1e-9


def test_shared_ppt_v1_offline_schedule():
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    # Build synthetic 6-arm curves: donor a + recipients b..f using extended store from fast a-d duplicated
    store = load_a3(A3)
    # Fabricate e,f by copying d/c trajectories for engineering schedule test only
    base = store.data["fast"]
    for src, dst in (("d", "e"), ("c", "f")):
        base[dst] = {t: type(obs)(candidate_id=dst, t=obs.t, clean=obs.clean, unsafe=obs.unsafe, seconds_train=obs.seconds_train, event=obs.event) for t, obs in base[src].items()}
    arms = []
    ids = ["a", "b", "c", "d", "e", "f"]
    for i, cid in enumerate(ids):
        is_donor = cid == "a"
        arms.append(
            ArmSpec(
                candidate_id=cid,
                reward_id=f"r_{cid}",
                reward_sha256=f"{cid}" * 8,
                lineage=f"L_{cid}",
                ordinal=i,
                network_seed=10 + i,
                learner_seed=20 + i,
                train_env_seed=30 + i,
                regime=ReplayRegime.ISOLATED_REPLAY if is_donor else ReplayRegime.FROZEN_SHARED_REPLAY,
                shared_ratio=0.0 if is_donor else 0.5,
                donor_digest=None if is_donor else donor.donor_digest,
                is_donor=is_donor,
            )
        )
    state = admit_search(
        search_id="shared-ppt",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_PPT_V1",
        arms=arms,
        donor=donor,
    )
    # Existing frozen donor: mark donor age already at H without charging acquisition in this mode
    state.arms["a"].age = H
    # Provide donor H look for final selection eligibility
    from cardx.h2.contracts import Observation

    state.arms["a"].looks[H] = Observation("a", H, 12, 1)
    result = OfflineSearchEngine(state, PrefixReplayer(store, "fast"), max_intents=80).run()
    assert result["committed_train"] == 800_000  # 5*50k + 3*50k + 2*200k = 250+150+400
    assert result["donor_train"] == 0
    assert result["selected"] in ids


def test_shared_ppt_no_probe_cost():
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    store = load_a3(A3)
    base = store.data["fast"]
    for src, dst in (("d", "e"), ("c", "f")):
        base[dst] = {t: type(obs)(candidate_id=dst, t=obs.t, clean=obs.clean, unsafe=obs.unsafe, seconds_train=obs.seconds_train, event=obs.event) for t, obs in base[src].items()}
    from cardx.h2.contracts import Observation

    arms = []
    for i, cid in enumerate(["a", "b", "c", "d", "e", "f"]):
        is_donor = cid == "a"
        arms.append(
            ArmSpec(
                candidate_id=cid,
                reward_id=f"r_{cid}",
                reward_sha256=f"{cid}" * 8,
                lineage=f"L_{cid}",
                ordinal=i,
                network_seed=10 + i,
                learner_seed=20 + i,
                train_env_seed=30 + i,
                regime=ReplayRegime.ISOLATED_REPLAY if is_donor else ReplayRegime.FROZEN_SHARED_REPLAY,
                shared_ratio=0.0 if is_donor else 0.5,
                donor_digest=None if is_donor else donor.donor_digest,
                is_donor=is_donor,
            )
        )
    state = admit_search(
        search_id="shared-ppt-np",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy="SHARED_PPT_NO_PROBE_V1",
        arms=arms,
        donor=donor,
    )
    state.arms["a"].age = H
    state.arms["a"].looks[H] = Observation("a", H, 12, 1)
    result = OfflineSearchEngine(state, PrefixReplayer(store, "fast"), max_intents=80).run()
    assert result["committed_train"] == 750_000  # 250 + 100 + 400
