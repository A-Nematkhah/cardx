# Matched-budget experiment audit

Central H5 falsifier (master plan): selective refinement must beat always-refine and never-refine under **equal total compute**.

## Positive paper evidence

**Diagnostic-Driven Refinement §9.5 (PAPER_ONLY):**

- Iterative MiniGrid budget ≈ 3×500 probe + 3000 full = **4500** episodes.
- Extended no-shaping / one-shot trained to same total.
- DoorKey-8×8 / KeyCorridor: iterative still dominates extended training.
- **Hopper:** matched-budget no-shaping (**882**) beats iterative success-diagnostic protocol — bottleneck was training duration, not reward design.

This is the strongest published support for CARDX’s continue-vs-refine question — and a warning that diagnostics can misfire when the failure mode is undertraining.

## Codebases audited

| Method | Equal-budget continue-same-reward arm? |
|---|---|
| Eureka | No |
| CARD | No |
| SD-KRE | No |
| URDP | No (adds nested BO cost) |
| RF-Agent | No |
| LaRes | No (population search) |
| Text2Reward | No |
| PEBBLE | Different problem |
| ORSO | Shared budget across **different** reward arms (selection), not edit-vs-continue same reward |
| MLREF / R* / RDA framework | Paper/partial; no verified continue arm |
| BIRD matched protocol | Matches methods to common IRD training counts; does **not** implement CARDX H5 continuation comparator |

## CARDX implication

H5 must **implement** the continuation arm; it cannot be borrowed from Eureka-like loops. Use CARDX fidelity units (env steps / authorized interactions), include probe/diagnostic cost in the total, and pre-register the equal-budget comparison before seeing results.
