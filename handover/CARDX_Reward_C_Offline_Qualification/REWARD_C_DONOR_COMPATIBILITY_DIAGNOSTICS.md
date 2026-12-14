# Reward C Donor Compatibility Diagnostics

**Diagnostic only.** No claim of downstream policy quality or transfer success.

## Setup

- Donor archive: `runs/rq2/scout/attempt-fresh-postfrq/transitions`
- Expected content digest: `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f`
- Sample: **10000** rows, `ingestion_policy=stride`
- Relabel via stored `event_aware_v1` archive facts

## Findings

| Quantity | Value |
| --- | ---: |
| Quadratic activation fraction | 0.0119 (119 / 10000) |
| Stall activation fraction | 0.0008 (8 / 10000) |
| Near-human clearance in [0, 0.3) | 0.0120 |
| Near-goal distance < 1 m | 0.0609 |
| Fraction C labels equal A | 0.9873 |
| Fraction C labels equal B | 0.9873 |
| Sign changes vs A / B | 8 / 13 |
| Mean C−A | −0.000217 |
| Mean C−B | +0.000610 |
| Mean total reward A / B / C | ≈0.0292 / 0.0284 / 0.0290 |

Total-reward distributions are nearly identical on this sample (dominated by rare terminals and shared progress). C-specific terms activate sparsely and with small magnitude.

## Compatibility reading

1. **Schema:** donor facts are sufficient for C relabel.
2. **Support:** near-human and stall-active rows are rare → limited natural coverage for C-specific shaping; transfer must rely heavily on progress-compatible structure.
3. **Sign structure:** very few sign flips vs A/B — C is not a wholesale re-signing of the bank.
4. **Mismatch risk remains:** rarity of C-active states can still yield off-support Q issues under 0.5 mixing even when average labels look similar.

Do not treat these offline statistics as evidence that shared replay will help, hurt, or break even.
