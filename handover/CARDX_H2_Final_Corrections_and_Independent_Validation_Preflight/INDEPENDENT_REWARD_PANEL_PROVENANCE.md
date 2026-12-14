# Independent Reward Panel Provenance

## Outcome-blind selection procedure (precommitted)

1. Do not reuse A/B/C/E as the complete validation panel.
2. Use only archived `handover/phase_02b/REWARD_CATALOG.csv` entries (no new LLM).
3. Require `COMPILE_OK_NUMERIC_AST`.
4. Select at most one reward per distinct `reward_family`.
5. Prefer shaping-mechanism diversity (progress / goal / safety / historical composite) over coefficient variants.
6. Prefer `hist_llm_r94a8d024` over `hist_llm_r60369b51` because r60369b51 already seeded Reward C.
7. No selection using calibration training outcomes or desired ranks.
8. Document deterministic event_aware adaptations before any live execution (not performed in this task).

## Proposed panel (catalog identities)

| Slot | Catalog ID | Family |
|---|---|---|
| IV_A | ctrl_dense_progress | dense_progress_control |
| IV_B | ctrl_goal_oriented | goal_oriented_control |
| IV_C | ctrl_safety_oriented | safety_oriented_control |
| IV_D | hist_llm_r94a8d024 | historical_llm_generated |

## Blocker

Current H2 live path (`cardx.h2.live_train.reward_spec_for`) only admits the event_aware A/B/C/E identities. Catalog numeric rewards are structurally diverse but lack sealed event_aware_v1 adapters with common fixed-task safety/success semantics. Declaring this catalog quartet scientifically independent for Shared PPT validation without those adapters would be false readiness.

INDEPENDENT_REWARD_PANEL_READINESS = BLOCKED_EVENT_AWARE_ADAPTER_REQUIRED

Donor-inclusive label diagnostics on the frozen Reward-A bank are deferred until adapters exist; no new simulator spend in this task.
