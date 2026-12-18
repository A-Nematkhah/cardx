# Manual ChatGPT prompt · two H5 v0.2 parent proposals

Propose exactly two distinct, scientifically plausible CrowdNav H10 parent RewardSpecs. They will be used with the same existing fixed task reward and protected event and terminal semantics. Design each for a clear navigation motivation such as safe clearance or mitigation of persistent stalls. Avoid intentional failure construction, outcome prediction and H5 trigger optimization. The third parent is already the archived linear-clearance specification with margin 0.25 m, floor 0 and weight 2.5. The previous pilot's normalized-clearance-plus-stall configuration is reserved as historical evidence. Propose neither of those exact specifications.

Reply with JSON only, an object containing a parents array of exactly two objects. Each parent object must contain rationale, a short rationale string, and reward_spec, an object with exactly schema_version set to "h4_modular_v1" and components, an array of 1–5 unique term objects. Every term has exactly component, params and a finite positive weight. Leave capacity for one subsequent H5 addition.

| Allowed term | Required parameters and ranges | Maximum weight |
|---|---|---:|
| clearance_linear@1 | margin_m in [0.05, 1.0], floor_m in [-1.0, 0.0] | 5.0 |
| clearance_normalized@1 | margin_m in [0.05, 1.0] | 2.0 |
| clearance_quadratic@1 | margin_m in [0.05, 1.0] | 5.0 |
| stall@1 | speed_m_s in [0.01, 0.3], goal_distance_m in [0.1, 3.0] | 1.0 |

Omit progress_delta@1, progress_clip@1, goal_distance_penalty@1 and archive-only components. H4 supplies the fixed task reward and its protected events. Do not write replacements or new kernels. The two candidates should represent interpretable designs with realistic scales and distinct shaping rationales.

Retain the original response and model/date attestation for local H4 validation before the freeze.
