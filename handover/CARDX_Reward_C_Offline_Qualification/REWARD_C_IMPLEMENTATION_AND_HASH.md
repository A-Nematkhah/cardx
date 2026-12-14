# Reward C Implementation and Hash

## Status

`OFFLINE_IMPLEMENTED` — executable under `event_aware_v1`. No scientific training executed.

## Identity

| Field | Value |
| --- | --- |
| reward_id | `fixed_task_v0__progress_clip025_quadclear03_stall005_v0` |
| ABI | `event_aware_v1` |
| fixed_task_version | `fixed_task_v0` |
| composer_sha256 | `1ec50b092e5a8067bf8fab1d9b44a26776bf32c4a95d02c2d8fe43b5b3e566d2` |
| Module | `src/cardx/event_reward.py` (`compose_candidate_c_reward`, `quadratic_clearance_shaping`, `stall_shaping`) |
| Relabel spec | `event_aware_candidate_c_spec()` in `src/cardx/experience/relabel.py` |

## Catalog provenance (unchanged original)

| Field | Value |
| --- | --- |
| Catalog ID | `hist_llm_r60369b51` |
| Catalog source hash | `c908514b6f34993ea299ae4c328f774096b3f2760438bb551892f869e065dcc3` |
| Original path | `D:/Thesis/Implementation/card-v1.0/research/gate1_v3/gate1_v4/reports/v4_2/products/audit_full/r_60369b51a5e1ba5d76daee78d86dd672.reward.py.txt` |

Original shaping coefficients retained: `w_clear=0.8`, `safe_dist=0.3`, `w_stall=0.05`, speed `<0.05`, goal `>1.0`. Original geometric terminal magnitudes (+15/−20) and unclipped `1.5*progress` were **not** copied into the executable CARD-X identity.

## Adaptation delta

1. Terminals only via protected `fixed_task_v0` (−20 unsafe / +10 safe success; unsafe precedes success).
2. Progress uses shared A/B form: `2 * clip(Δd, ±0.25)`, gated off on unsafe/success.
3. Quadratic clearance `−0.8*(0.3−c)^2` for `0 ≤ c < 0.3`; `0` for `c < 0`.
4. Stall `−0.05` under the same thresholds; gated off on unsafe/success.
5. Timeout / continuation-mask semantics of `event_aware_v1` preserved.
6. Reward A/B identities unchanged (`7544cdd4…`, `24658172…` verified).

## Mathematical specification (executable)

`R = R_fixed + F_progress + F_quad + F_stall` with the coefficients above.

## Serialization / binding

`EventAwareReward` binds `composer_sha256`. `RelabelCache` keys by this digest and rejects cross-identity restores.
