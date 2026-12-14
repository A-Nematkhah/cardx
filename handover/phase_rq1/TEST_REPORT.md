# RQ-1 Test Report

Generated: 2026-12-09T10:10:30.373317+03:30

## Offline pytest

- Module: `tests/test_rq1_event_reward.py`
- Result: **PASS** (1 reported in capture)
- Shared regression: `tests/test_shared_experience.py` also green in preflight (31 combined earlier)

## Budgeted production acceptance (`scripts/run_rq1_acceptance.py`)

| Component | GO |
| --- | --- |
| Offline event tests | True |
| Native/legacy regression | True |
| Online/offline float32 parity (n=256) | True |
| SAC target geo-only unsafe timeout | True |
| Shared replay + gradient shared samples | True |
| Checkpoint transaction | True |
| Cross-process continuation 128→160 | True |
| Resource instrumentation | True |

## Budget

- Used train/probe: 480 / 1024
- Used reconstruction: 0 / 640
- Development: 0 / 0
- Wall: 32.9s / 3300s
