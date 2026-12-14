# Next experiment proposal

Status: UNAPPROVED — requires new explicit user authorization.

## Recommended remediation for a new H1 authorization

1. Launch each arm with a fully detached process (`CREATE_NEW_PROCESS_GROUP` / `DETACHED_PROCESS` / external `pythonw` or `Start-Process -WindowStyle Hidden`) so Cursor/parent shell exit cannot kill the learner.
2. Keep the supervisor in a separate durable process with the same detachment rule.
3. Do not reuse the spent Control authorization seal (`h1/matched/attempt-control`).
4. Preserve this incomplete evidence tree as historical.
5. Keep quality freeze 9/20 clean and 3/20 unsafe unless the user re-freezes otherwise.
6. Do not start Reward C, Actor/Critic transfer, or Phase 4 from this file.
