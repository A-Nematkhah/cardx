# Reward Qualification Experiment Proposal

Generated: 2026-12-09T00:07:49.317147+03:30
**Not authorized until explicit user approval.**

## Do not

- Auto-repeat Phase 3C.1 identical block.
- Spend Shared Experience budget on degenerate single-axis controls as primary H1 evidence.

## Candidate set (semantics + diversity; not cherry-picked from 3C.1 luck)

| ID | Class | Rationale |
| --- | --- | --- |
| A. ctrl_* trio | degenerate controls | Retain as negative references only (already evidenced) |
| B. hist_llm_r94a8d024 / r60369b51 | existing composites | Progress + clearance + terminal-like terms already in Phase 2B catalog |
| C. fixed_task + progress | new reference | Isolates PBRS-like progress under immutable task terms |
| D. fixed_task + progress + clearance | new reference | Adds soft safety shaping without claiming safety guarantee |

Proposed small qualification panel for standalone SAC (no sharing first): **C, D, and one catalog composite (B)**, with A used only as frozen negative baselines if budget allows.

## Minimal exploratory standalone SAC qualification

- Algorithm: SB3 SAC same explicit profile; CPU.
- Horizon checkpoints: **25k / 50k / 100k** (informative; each boundary separately budgeted).
- Seeds: ≥1 exploratory seed first; replication later.
- Eval: development panel 20 episodes / boundary (not held-out).
- Metrics:
  - **success_rate**
  - **clean_success_rate** = success AND not unsafe_event (do not equate low collision alone with success)
  - unsafe_event_rate, timeout_rate, mean progress, clearance
- Stop criteria: engineering failure vs uninformative near-zero success at 100k vs promising clean-success trend.

## Exact budget proposal (request only)

| Bucket | Amount |
| --- | ---: |
| train_probe | 300000 (3 rewards × 100k) |
| development interactions | 36000 (3 × 3 boundaries × 20 eps × 200 max) |
| reconstruction | 2000 |
| wall minutes | 360 |
| device | cpu |
| RSS hard | 8 GiB |
| LLM / money / held-out | 0 / 0 / prohibited |

Optional cheaper scout: 1 reward × 50k first (train 50000; dev 8000; wall 90) before full panel.

## Shared Experience later (after reward GO)

- Prefer **end-to-end discovery**: when a candidate is trained in qualification/discovery, freeze its transition archive as the donor bank for other rewards — **do not** pay a separate donor train if an already-collected compatible archive exists.
- Always charge donor collection/training once in cold-start accounting; amortize explicitly by K reuse.
- Require shared sidecar publication in scientific runners before claiming exact continuation.
