"""Deterministic paired blocks. One disjoint ten-million-seed band per block."""

from cardx.environment_profile import H10, H15
from cardx.integrated.contracts import H5Error
from cardx.scenarios import CASE_SIZES, Reservation, check_isolation

MAX_BLOCKS = 100
# Each consecutive triple covers all three positions. Six blocks cover all permutations.
ORDERS = ((0, 1, 2), (1, 2, 0), (2, 0, 1), (0, 2, 1), (2, 1, 0), (1, 0, 2))


def allocation(profile, block_id):
    if profile not in (H10, H15) or type(block_id) is not int or not 1 <= block_id <= MAX_BLOCKS:
        raise H5Error("Invalid Architecture A seed block")
    # H10 [1.5B, 2.5B), H15 [2.5B, 3.5B). Effective train offset is +2000.
    base = (1_500_000_000 if profile == H10 else 2_500_000_000) + (block_id - 1) * 10_000_000
    warmup = base + 1
    roles = {
        "train": [Reservation("train", warmup, 0, 10001, CASE_SIZES["train"])],
        "development": [],
        "validation": [],
    }
    registry = {}
    for g in range(1, 4):
        start = base + (g - 1) * 3_000_000 + 100_000
        row = dict(
            network_seed=start + 1,
            learner_seed=start + 2,
            train_env_seed=start + 3,
            validation_seed=start + 1_000_000,
            verification_seed=start + 2_000_000,
        )
        registry[str(g)] = row
        roles["train"].append(Reservation("train", row["train_env_seed"], 0, 300001, CASE_SIZES["train"]))
        for role, key, size in (
            ("development", "validation_seed", 20),
            ("validation", "verification_seed", 100),
        ):
            roles[role].append(Reservation("val", row[key], 0, size, CASE_SIZES["val"]))
    intervals = check_isolation(roles)
    for spans in intervals.values():
        if any(a[1] >= b[0] for a, b in zip(spans, spans[1:])):
            raise H5Error("Overlapping effective seed ranges")
    # Each slot occurs first twice per complete cycle. Preserve slot identities.
    order = ORDERS[(block_id - 1) % len(ORDERS)]
    return dict(
        block_id=block_id, registry=registry, warmup_seed=warmup, slot_order=[f"slot_{i}" for i in order]
    )
