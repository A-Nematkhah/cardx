# Factual Feature Compatibility

## H10 observation indices (verified via `crowdnav.extract_feedback_state_from_obs`)

| Field | Source |
|---|---|
| Robot position | `obs[0:2]` |
| Robot velocity / speed | `obs[2:4]` |
| Goal position | `obs[4:6]` |
| Goal / robot radius | `obs[6]` |
| Clearance / min separation | `obs[7]` **and** `events.minimum_clearance` |
| Pre-transition observation | archive / online `pre_obs` |
| Native success / collision / timeout / terminated / truncated | archive event columns / `CanonicalEvents` |
| Geometric overlap | `events.geometric_overlap` (clearance < 0) |

## Adapter requirements

| Adapter | Required | Rejects |
|---|---|---|
| IV_A | pre_obs, next_obs positions | missing/non-finite/undersized pre_obs |
| IV_B | next_obs positions | undersized/non-finite next_obs |
| IV_C | `events.minimum_clearance` | non-finite clearance; clearance<0 without unsafe |
| IV_D | pre_obs, next_obs, clearance, velocity | missing pre_obs; non-finite fields |

No fabricated substitutes. No privileged future simulator state beyond factual events.
`obs[6]` radius is **not** used by adapted IV_B/IV_D (archived geometric success removed).
