from cardx.integrated.architecture_a import PREFIX, admission, grant, require_headroom

GIB = 1 << 30

ROW_BYTES = 1931  # 116-wide paired RAW layout, measured in A8.

DISK_FLOOR = 50 * GIB

START_DISK_FLOOR = 70 * GIB

RAM_FLOOR = 4 * GIB

RSS_LIMIT = 8 * GIB

DISK_LIMIT = 20 * GIB


def plan(cfg, triplet):
    """Validate a planning envelope independently of execution authorization."""
    budget = grant(cfg)
    if cfg["schedule"] == "pilot":
        # The matched pair has a distinct protocol, independent of search limits.
        maximum = budget["maximum"]
        if (maximum["own"], maximum["updates"], maximum["evaluation"], maximum["reconstruction"]) != (
            300000,
            900000,
            24000,
            600,
        ):
            raise ValueError("Unexpected paired arm budget")
        budget = dict(profile=cfg, maximum=maximum, protocol="paired")
    else:
        require_headroom(budget)
    cfg = budget["profile"]
    checks = admission(cfg, triplet)
    if not checks["accepted"]:
        raise ValueError(checks["reason"])
    # Avoid eviction through the longest admitted frontier. Isolated rings share a size.
    occupied, previous = PREFIX, 0
    payloads = []
    private = cfg["method"].startswith("I")
    capacity = PREFIX + (cfg["stages"][-1][0] if private else budget["maximum"]["own"])
    for age, members in cfg["stages"]:
        occupied += (age - previous) * members
        payloads.append((occupied + (2 * PREFIX if private else 0)) * ROW_BYTES)
        previous = age
    return dict(
        version="A7_STAGE_PLAN_V1",
        budget=budget,
        triplet=triplet,
        ages=[age for age, _ in cfg["stages"]],
        warmup=PREFIX,
        capacity=capacity,
        replay_allocation=capacity * (3 if private else 1) * ROW_BYTES,
        payloads=payloads,
    )
