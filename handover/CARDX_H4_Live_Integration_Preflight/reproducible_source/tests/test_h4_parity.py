"""Legacy A/B/C/E + IV_A–D vs H4 modular composer parity (offline fixtures)."""
from __future__ import annotations

import numpy as np
import pytest

from cardx.event_reward import (
    CANDIDATE_B_REWARD_ID,
    CANDIDATE_C_REWARD_ID,
    CANDIDATE_E_REWARD_ID,
    REFERENCE_REWARD_ID,
    compose_event_aware_reward,
    events_from_archive_row,
)
from cardx.h4.composer import archived_modular_specs, compose_modular_reward
from cardx.independent_panel_rewards import (
    IV_A_REWARD_ID,
    IV_B_REWARD_ID,
    IV_C_REWARD_ID,
    IV_D_REWARD_ID,
)
from cardx.reward import _scalar_reward

SLOT_IDS = {
    "A": REFERENCE_REWARD_ID,
    "B": CANDIDATE_B_REWARD_ID,
    "C": CANDIDATE_C_REWARD_ID,
    "E": CANDIDATE_E_REWARD_ID,
    "IV_A": IV_A_REWARD_ID,
    "IV_B": IV_B_REWARD_ID,
    "IV_C": IV_C_REWARD_ID,
    "IV_D": IV_D_REWARD_ID,
}


def _obs(pos=(0.0, 0.0), vel=(0.1, 0.0), goal=(1.0, 0.0), radius=0.3, clear=0.5):
    return np.asarray([*pos, *vel, *goal, radius, clear], dtype=np.float64)


def _events(**kwargs):
    defaults = dict(
        success=False,
        native_collision=False,
        geometric_overlap=False,
        timeout=False,
        terminated=False,
        truncated=False,
        minimum_clearance=0.5,
    )
    defaults.update(kwargs)
    return events_from_archive_row(**defaults)


FIXTURES = [
    ("ordinary", _obs(pos=(0.0, 0.0), goal=(2.0, 0.0)), _obs(pos=(0.2, 0.0), goal=(2.0, 0.0), vel=(0.2, 0.0)), _events(minimum_clearance=0.4)),
    ("near_clear", _obs(), _obs(clear=0.1), _events(minimum_clearance=0.1)),
    ("stall", _obs(vel=(0.0, 0.0), goal=(3.0, 0.0)), _obs(vel=(0.01, 0.0), goal=(3.0, 0.0)), _events(minimum_clearance=0.5)),
    ("success", _obs(), _obs(), _events(success=True, terminated=True, minimum_clearance=0.5)),
    ("collision", _obs(), _obs(), _events(native_collision=True, terminated=True, minimum_clearance=-0.05)),
    ("overlap", _obs(), _obs(), _events(geometric_overlap=True, terminated=True, minimum_clearance=-0.1)),
    ("success_unsafe", _obs(), _obs(), _events(success=True, native_collision=True, terminated=True, minimum_clearance=-0.05)),
    ("timeout", _obs(), _obs(), _events(timeout=True, truncated=True, minimum_clearance=0.5)),
    ("quad_zone", _obs(), _obs(), _events(minimum_clearance=0.15)),
    ("clear_zero", _obs(), _obs(), _events(minimum_clearance=0.0)),
]


@pytest.mark.parametrize("slot", list(SLOT_IDS))
@pytest.mark.parametrize("name,pre,nxt,ev", FIXTURES)
def test_float32_bit_parity(slot, name, pre, nxt, ev):
    specs = archived_modular_specs()
    action = np.zeros(2, dtype=np.float64)
    legacy_total, _ = compose_event_aware_reward(
        pre, action, nxt, ev, reward_id=SLOT_IDS[slot]
    )
    mod_total, _ = compose_modular_reward(pre, action, nxt, ev, spec=specs[slot])
    leg32 = np.float32(_scalar_reward(legacy_total))
    mod32 = np.float32(_scalar_reward(mod_total))
    assert leg32.tobytes() == mod32.tobytes(), (
        f"{slot}/{name}: legacy={leg32!r} modular={mod32!r} "
        f"f64=({legacy_total}, {mod_total})"
    )


def test_protected_unsafe_overrides_success():
    specs = archived_modular_specs()
    pre, nxt = _obs(), _obs()
    action = np.zeros(2)
    ev = _events(success=True, native_collision=True, terminated=True, minimum_clearance=-0.05)
    total, comps = compose_modular_reward(pre, action, nxt, ev, spec=specs["A"])
    assert total == -20.0
    assert comps["tag_unsafe"] == 1.0
    assert comps["w::progress_clip@1"] == 0.0
