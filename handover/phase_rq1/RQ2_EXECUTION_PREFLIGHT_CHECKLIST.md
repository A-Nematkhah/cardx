# RQ-2 execution preflight checklist (DRAFT / not executed)

**Status: checklist prepared — scientific training NOT AUTHORIZED.**  
Run only after Work Package A PASS + separate RQ-2 authorization.

## Before scientific training

- [ ] Freeze exact reward identity: `event_aware_v1` / `fixed_task_v0__progress_clip025_v0`
- [ ] Freeze fresh unused training seed
- [ ] Freeze existing SAC hyperparameters (no change)
- [ ] Freeze environment + scenario reservations
- [ ] Verify development-panel isolation
- [ ] Verify actual maximum episode length
- [ ] Verify exact checkpoint continuation (standalone; from Work Package A)
- [ ] Verify runtime dependencies
- [ ] Verify resource guards **during** execution (RSS warn 6 GiB, hard 8 GiB, ≥2 GiB available RAM) — not only post-hoc
- [ ] Verify scientific accounting
- [ ] Inspect **actual** checkpoint storage sizes (not only linear extrapolation from engineering runs)
- [ ] Free disk at launch ≥ **24 GiB** (or more if verified storage requires)
- [ ] Maintain disk reserve throughout publication

## Evaluation mechanism note

`validate(root)` evaluates the canonical latest checkpoint only. RQ-2 needs checkpoint-specific policy-only evaluation at 50k–300k without mutating historical checkpoint links or the live learner RNG/scientific state. Smallest checkpoint-specific eval path must be implemented/verified in preflight if not already present.

## Proposed ceilings (NOT AUTHORIZED)

train/probe 300000 · development episodes 120 / interactions 24000 · reconstruction 2000 · wall 240 min · CPU · LLM 0 · held-out/calibration prohibited.
