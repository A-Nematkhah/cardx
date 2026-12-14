# Reward C Mathematical Comparison (Corrected)

## Clearance magnitude correction

The prior brief incorrectly called C a “stronger near-contact” penalty. With frozen coefficients:

| c (m) | F_B = −0.25·clip((0.25−c)/0.25,0,1) | F_C = −0.8·(0.3−c)² for 0≤c<0.3 |
| ---: | ---: | ---: |
| 0.00 | **−0.250** | **−0.072** |
| 0.10 | −0.150 | −0.032 |
| 0.20 | −0.050 | −0.008 |
| 0.25 | 0 | −0.002 |
| 0.30 | 0 | 0 |

C activates over a **wider** margin (0.3 m vs 0.25 m) but imposes a **substantially weaker** penalty across the shared near-contact region. C is a softer / longer-range clearance shape, not a harsher collision deterrent than B.

## Derivatives (ordinary region)

- B for c∈[0,0.25]: dF_B/dc = +1.0.
- C for c∈[0,0.3): dF_C/dc = +1.6·(0.3−c); at c=0 slope +0.48; at c=0.25 slope +0.08; zero at 0.3.

Near contact, B’s marginal pressure to increase clearance is larger.

## Relative component scales (adapted C)

| Component | Typical magnitude | Notes |
| --- | --- | --- |
| Fixed unsafe | −20 | Dominates dense shaping |
| Fixed success | +10 | Dominates dense shaping |
| Progress | ∈[−0.5,+0.5] | Shared with A/B |
| Quad clearance | ∈(−0.072,0] | Rare vs progress; weaker than B hinge |
| Stall | 0 or −0.05 | Tiny vs terminals/progress |

## Potential conflicts / incentives

1. **Progress vs clearance:** weaker C clearance makes progress relatively more dominant than under B.
2. **Stall vs yielding:** penalizing low speed when far from the goal can discourage appropriate stopping/yielding despite small magnitude (−0.05). Documented risk; coefficients unchanged.
3. **Unsafe incentive:** dense terms are zero on unsafe/success; fixed_task −20 remains. Stall cannot outweigh unsafe. Residual risk is behavioral (avoid stopping), not arithmetic override of −20.
4. **Donor compatibility:** donor A lacks stall/quad terms; relabel applies C post hoc. Support mismatch possible where A rarely visits near-human or stalled far-from-goal states.

Coefficients were **not** retuned to manufacture a stronger safety story or improve expected H1 outcomes.
