# Reward Incentive Analysis

Generated: 2026-12-09T00:07:49.317147+03:30

## Method boundary

Analytical incentives are derived from reward formulas and the replace-Native execution path.
Observed behavior is from existing archives/evals only.
No claim that incentives are proven exclusive causes.

## Incentive table

| Reward | Progress | Goal success | Collision | Timeout | Clearance | Analytical risk |
| --- | --- | --- | --- | --- | --- | --- |
| ctrl_dense_progress | yes (delta dist) | no explicit | none | none | none | collide-through / ignore pedestrians |
| ctrl_goal_oriented | soft (-0.1 d) | geometric +10 | none | none | none | collide-through; geometric goal ≠ Native success |
| ctrl_safety_oriented | none | none | geometric -20 | none | soft <0.25 | linger / evade / move away; timeout OK if clear |

## Magnitude / accumulation notes

- Goal distance penalty accumulates every step while far; collision absence means unsafe short episodes may still look attractive relative to long penalized travel.
- Safety reward is often exactly 0 when clearance ≥ 0.25, so long timeouts can have near-zero shaping if never overlapping.
- Dense progress magnitudes are typically ≪ goal terminal +10 and safety collision -20 → scale mismatch across families.

## Hacking hypotheses (unproven)

1. Goal policies: early collision truncates further -0.1*distance accumulation.
2. Safety policies: maximize time with clearance≥0.25 regardless of goal; moving away from crowded goal region can be rewarded indirectly by avoiding negative clearance.

Observed Safety B away-from-goal + timeout-heavy behavior is **consistent with** (2), not proof of (2).
