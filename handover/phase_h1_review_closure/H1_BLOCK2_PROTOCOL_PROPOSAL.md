# H1 Block 2 — Protocol proposal (UNEXECUTED)

Status: **PROPOSAL ONLY** — requires explicit user authorization before any admission or training.

Stop boundary after this closure package: `WAIT_AT_H1_BLOCK2_EXECUTION_AUTHORIZATION`.

## Scientific intent

Second matched outer block testing **robustness across recipient training seeds** conditional on the **same** frozen Reward A donor bank.  
Does **not** claim donor-level generalization.

## Frozen from Block 1

- Reward B recipient identity (composer SHA bound at admission).
- Complete Reward A donor bank digest `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f`.
- Shared ratio **0.5** (Treatment only).
- Legacy SAC hyperparameters / profile.
- Quality target: ≥9/20 clean, ≤3/20 unsafe.
- Scientific eval boundaries: 50k, 100k, 150k, 200k, 250k, 300k.
- Recovery cadence: 10k.
- Development panel: `rq2-fresh-dev` (same frozen 20-scenario panel).
- Horizon: 300k committed scientific train interactions per arm.
- No Actor/Critic transfer; no adaptive share ratio; no Reward C; no new donor training.

## Fresh matched identities (proposed)

| Field | Value |
| --- | --- |
| `experimental_block_id` | `h1-matched-block-v2` |
| `experiment_id` | `matched-v2` |
| Train member | `h1-matched-outer-v2` |
| Network seed | `72001` |
| Learner seed | `72002` |
| Train env seed | `4100000` |
| Development panel | `rq2-fresh-dev` |

Train seed `4100000` sits above Block 1 v1 (ends 3702000) and the frozen `rq2-fresh-dev` panel (4000000..4000019).

Within the block, Control and Treatment share the same network/learner/env reservation and matched initialization fingerprint check.

## Execution order (frozen before execution)

**Reverse relative to Block 1:** Treatment → Control.

Rationale: reduce systematic order effects (machine heat, cache, donor page cache, operator interruption patterns) tied to always running Control first.

## Resource ceilings (proposed; not consumed)

Per arm (same as Block 1 authorized ceilings):

- Train 300,000; reconstruction 2,000; development 24,000 / 120 episodes; wall 240 minutes.
- Combined: 600k / 4k / 48k / 240 episodes / 480 minutes.
- Same RAM/disk/CPU/publication guards; **do not weaken** `min_available_ram_bytes`.
- No paid API / local LLM / financial expenditure.
- One attempt identity per arm unless an explicitly authorized resume of the same sealed attempt.

### Optional bounded recovery allowance (proposed, not created)

If scientifically necessary to absorb verified post-checkpoint physical waste without erasing it from the journal:

- Propose a separate bucket `recovery_waste_allowance` of **2,000** train_probe interactions **in addition to** the 300k logical horizon.
- Must be explicitly authorized before use.
- Must never be created or consumed automatically.
- Discarded transitions and gradient updates remain charged; never reconcile physical attempted downward to committed progress.

## Accounting integrity requirements (mandatory for Block 2)

1. Physical attempted interactions are monotonic non-decreasing.
2. Committed scientific progress and physical expenditure remain separate fields.
3. Discarded transitions / gradient updates remain charged.
4. Persist cumulative cost measurements at every scientific checkpoint (wall, CPU, train attempted, train committed, development, reconstruction, donor prep counters).
5. Never reconcile physical attempted consumption downward to committed progress.
6. Prefer graceful pause that settles the open segment over hard process kill.
7. Preserve durable accounting across interruptions; resume only from verified compatible checkpoints under the sealed authorization.
8. Stop if remaining authorized physical resources cannot support further progress.
9. Do not treat shared_ratio 0.5 as a 0.5 compute saving.

## Non-goals

- Do not start Block 2 in this session.
- Do not introduce Reward C, transfer, or Phase 4.
- Do not repeat standalone/Shared runtime qualification unless a critical change invalidates prior evidence.
