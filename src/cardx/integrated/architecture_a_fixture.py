import numpy as np

from cardx.integrated.architecture_a import SLOTS


def _fact(i, seed):
    obs = np.zeros(116)
    obs[4], obs[6], obs[7] = 2.0, 0.3, 0.1
    nxt = obs.copy()
    # Preserve block differences even though the block stride is divisible by 20.
    nxt[0] = np.random.RandomState(seed + i).uniform(0.01, 0.20)
    nxt[2] = 4 * nxt[0]
    action = np.array([nxt[2], 0.0])
    return (
        obs,
        action,
        action.copy(),
        nxt,
        dict(
            success=False,
            native_collision=False,
            geometric_overlap=False,
            timeout=False,
            terminated=False,
            truncated=False,
            minimum_clearance=0.1,
        ),
    )


def synthetic_panel(age, active):
    return {cid: dict(age=age, clean=12 + SLOTS.index(cid), unsafe=1, episodes=20) for cid in active}
