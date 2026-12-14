# Live Execution Adapter Report

Module: `src/cardx/h2/adapter.py`

Connects scheduler/registry state to:
- `LearnerSession` / `absolute_train_until`
- Shared binding identity persistence (`h2_binding.json`)
- Restore validation against donor/reward/regime/authorization

Live calls require a separate authorization file with `scope=H2_LIVE_OR_SMOKE` and `live_execution_enabled=true`.
Without it, `LiveExecutionDenied` is raised. No second SAC/replay/checkpoint stack was introduced.
