DEV_EPISODES = 20

VERIFY_EPISODES = 100

TASK_A_MIN_CLEAN = 9

TASK_A_MAX_UNSAFE = 2

HARM_STOP_UNSAFE = 16


def priority_key(clean: int, unsafe: int, ordinal: int, max_unsafe=TASK_A_MAX_UNSAFE) -> tuple:
    """Astra lexicographic priority (minimize)."""
    return (
        1 if unsafe > max_unsafe else 0,
        max(0, unsafe - max_unsafe),
        -int(clean),
        int(unsafe),
        int(ordinal),
    )


def feasible_task_a(clean: int, unsafe: int) -> bool:
    return int(clean) >= TASK_A_MIN_CLEAN and int(unsafe) <= TASK_A_MAX_UNSAFE
