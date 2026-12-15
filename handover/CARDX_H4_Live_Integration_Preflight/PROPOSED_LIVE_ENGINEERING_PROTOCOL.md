# Proposed bounded live engineering experiment (NOT AUTHORIZED)

## Arms (matched)
| Arm | Reward | Schedule |
|---|---|---|
| A | Legacy Reward C (`fixed_task_v0__progress_clip025_quadclear03_stall005_v0`) | continuous 0→4000 |
| B | Modular Reward C (sealed `h4_modular_v1` mapping of C) | continuous 0→4000 |
| C | Modular Reward C | interrupt @2000; fresh-process restore →4000 |

Nominal committed interactions: **12,000** (3×4000). No scientific performance comparison.

## Matched frozen contracts
- Donor: Mode A `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f`
- Identical replay ratio, network init, learner seeds, scenario IDs, sampling contracts
- Same `event_aware_v1` / `fixed_task_v0` protected-event semantics

## Exact equivalence checks (smoke)
Online reward float32; offline relabel float32; sampled transition IDs; actor/critic/target nets; optimizer + entropy; replay contents; RNG + env continuation; checkpoint + shared sidecar.

Report **first divergence** if exact equivalence fails.

## Proposed authorization ceilings (do not self-authorize)
| Resource | Ceiling |
|---|---|
| Physical simulator interactions | 12,000 training + ≤1,200 reconstruction contingency |
| Gradient updates | bounded by SB3 schedule for 12k steps only |
| Evaluation rollouts | 0 (engineering smoke) |
| LLM / paid | 0 |
| Wall-clock active | ≤ 90 minutes |
| Process RSS hard | ≤ 8 GiB |
| Additional disk | ≤ 2 GiB artifacts |
| Free disk at launch | ≥ 50 GiB (existing H2 floor unless revised) |

## Fail-closed
Modular live path remains rejected until explicit sealed authorization referencing this protocol and Mode A donor digest.
