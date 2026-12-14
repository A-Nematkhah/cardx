# H1–H2 Integration Contract

Generated: 2026-12-13T10:11:58.544280+03:30

## Reuse
- Existing SharedReplayBuffer / ExperienceBank / event-aware relabel ABI
- LearnerSession.train_until via `absolute_train_until` helper (no semantic change to H1)
- Checkpoint advance/restore contracts remain authoritative for live work (pending smoke)

## 2×2 scientific matrix (not executed)
| | Uniform full | Progressive |
|---|---|---|
| Isolated | Vanilla / H2-I control | H2-I |
| Frozen shared | H1 / SHARED_UNIFORM_FULL | H1+H2 / SHARED_PPT |

## Non-equivalence
Faster early success ≠ better ranking reliability ≠ best-at-H selection ≠ lower complete search cost.
