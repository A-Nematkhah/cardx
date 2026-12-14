"""Protected-probe blocks must charge protected_probe_train exactly once (50k)."""
from __future__ import annotations

from cardx.h2.contracts import ArmSpec, Observation, ReplayRegime, TaskMode, H
from cardx.h2.engine import OfflineSearchEngine
from cardx.h2.registry import admit_search
from cardx.h2.replay import CurveStore, PrefixReplayer
from cardx.h2.source import bind_existing_frozen_donor


def _store():
    mets = {
        50_000: {"R_A": (19, 1), "R_B": (16, 2), "R_C": (16, 1), "R_E": (16, 2)},
        100_000: {"R_A": (18, 2), "R_B": (17, 2), "R_C": (17, 3), "R_E": (16, 3)},
        150_000: {"R_A": (16, 4), "R_B": (16, 3), "R_C": (20, 0), "R_E": (17, 3)},
        200_000: {"R_A": (17, 3), "R_B": (17, 3), "R_C": (18, 2), "R_E": (18, 1)},
        250_000: {"R_A": (17, 3), "R_B": (17, 3), "R_C": (19, 1), "R_E": (17, 3)},
        300_000: {"R_A": (19, 1), "R_B": (20, 0), "R_C": (19, 1), "R_E": (19, 1)},
    }
    data = {"cal": {}}
    for cid in ("R_A", "R_B", "R_C", "R_E"):
        data["cal"][cid] = {
            t: Observation(cid, t, *mets[t][cid], seconds_train=1.0, event="ok") for t in mets
        }
    return CurveStore(data)


def _arms(donor):
    return [
        ArmSpec(
            cid,
            f"r_{cid}",
            "a" * 64,
            f"L_{cid}",
            i,
            1,
            2,
            3,
            regime=ReplayRegime.FROZEN_SHARED_REPLAY,
            shared_ratio=0.5,
            donor_digest=donor.donor_digest,
        )
        for i, cid in enumerate(("R_A", "R_B", "R_C", "R_E"))
    ]


def _run(policy: str):
    donor = bind_existing_frozen_donor(verify_filesystem=False)
    state = admit_search(
        search_id=f"probe-acct-{policy}",
        task=TaskMode.A_BEST_FEASIBLE_AT_H,
        policy=policy,
        arms=_arms(donor),
        donor=donor,
        live_execution_enabled=False,
    )
    return OfflineSearchEngine(state, PrefixReplayer(_store(), "cal"), case_name="cal", max_intents=100).run()


def test_shared_ppt_probe_accounting_50k_and_total_750k():
    result = _run("SHARED_PPT_V1")
    assert result["committed_train"] == 750_000
    assert result["protected_probe_train"] == 50_000
    assert result["recipient_train"] == 700_000
    assert result["selected"] == "R_B"


def test_shared_ppt_no_probe_accounting_700k_zero_probe():
    result = _run("SHARED_PPT_NO_PROBE_V1")
    assert result["committed_train"] == 700_000
    assert result["protected_probe_train"] == 0
    assert result["selected"] == "R_A"
