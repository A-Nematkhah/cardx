# Shared Candidate Switching Smoke Protocol (NOT EXECUTED)

## Donor
Existing frozen bank `runs/rq2/scout/attempt-fresh-postfrq/transitions` digest `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f`.

## Recipients
- A: Reward B identity
- B: Reward C identity
- Shared ratio 0.5; no actor/critic transfer

## Execution R (reference)
Train A: 0 → 4000 committed. Snapshot full state.

## Execution S (switching)
1. A: 0 → 2000; publish; release
2. B: 0 → 2000; publish; release
3. Restore A; continue 2000 → 4000

Compare final A(S) vs A(R) under exact continuation equality fields listed in the authorization JSON.

Total nominal committed training: **10000**.
