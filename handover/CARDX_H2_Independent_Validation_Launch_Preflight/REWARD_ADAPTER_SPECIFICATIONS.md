# Reward Adapter Specifications

## Panel composition

Three archived human controls + one historical LLM-generated catalog reward.
**Not** four independent LLM-generated families.

| Slot | Catalog ID | Adapted ID |
|---|---|---|
| IV_A | ctrl_dense_progress | `event_aware_v1__iv_a_ctrl_dense_progress_v0` |
| IV_B | ctrl_goal_oriented | `event_aware_v1__iv_b_ctrl_goal_oriented_v0` |
| IV_C | ctrl_safety_oriented | `event_aware_v1__iv_c_ctrl_safety_oriented_v0` |
| IV_D | hist_llm_r94a8d024 | `event_aware_v1__iv_d_hist_llm_r94a8d024_v0` |

## Common contract

- ABI: `event_aware_v1` / `fixed_task_v0`
- Unsafe precedence over success (`fixed_task_reward`)
- Dense shaping zeroed on unsafe/success to prevent double terminal counting
- New immutable `composer_sha256` identities (not exact archived equivalence)

## Per-adapter dense terms

- **IV_A:** unclipped progress `d_pre - d_next` (coeff 1.0); reject missing `pre_obs`
- **IV_B:** `-0.1 * ||pos-goal||`; geometric +10 removed
- **IV_C:** discomfort `(c-0.25)*2.5` for `0 <= c < 0.25` via `events.minimum_clearance`; archived clear<0/−20 removed
- **IV_D:** `1.5*progress` + clearance hinge `-4*(0.25-max(c,-0.1))` + stall `-0.05`; archived collision −15 / success +25 removed

Implementation: `src/cardx/independent_panel_rewards.py`
