# Retrospective scheduler comparison notes

Generated: 2026-12-13T09:09:52.859253+03:30

## Panel used for diagnostic ranking replay
Isolated-only distinct reward lineages: `['donor_A_rq2_fresh', 'reward_B_block2_control_O', 'reward_C_control_O']`.

Feasible-by-confirmation (exploratory H1 screen on each curve): {"donor_A_rq2_fresh": true, "reward_B_block2_control_O": true, "reward_C_control_O": true}
Best-feasible proxy (max final clean among confirmed): `donor_A_rq2_fresh`

## Ranking evidence verdict
**H2_RETROSPECTIVE_RANKING_EVIDENCE = INSUFFICIENT**

Reasons:
1. Only three related-family rewards with **non-matched** seeds, panels, and accounting vintages.
2. No independent held-out reward lineages for scheduler validation.
3. Control/Treatment pairs cannot expand the candidate count.
4. Native/phase_03c1 curves are contract-incompatible and excluded from the ranking panel.
5. Offline independent-trajectory replay cannot estimate schedulers that change shared-replay exposure.

Simulations A–E are therefore **diagnostic**, not confirmatory.

## Objective separation (required)
1. Best reward at common H → A/B/C/D style.
2. First confirming policy → E (different task).
3. Satisfactory reward within total search budget B → not separately powered here (n too small).

## Shared-regime confirm timings (non-ranking)
[
  {
    "curve_id": "reward_B_block2_treatment_F",
    "confirmed_at": 100000,
    "note": "Same-reward shared arm; not a ranking competitor against its control."
  },
  {
    "curve_id": "reward_C_treatment_F",
    "confirmed_at": 100000,
    "note": "Same-reward shared arm; not a ranking competitor against its control."
  },
  {
    "curve_id": "reward_B_block1_treatment_F",
    "confirmed_at": 100000,
    "note": "Same-reward shared arm; not a ranking competitor against its control."
  }
]

## Leakage controls applied
- Checkpoint values revealed only at reached budgets.
- No fitting of elimination thresholds on held-out finals beyond the predeclared exploratory score heuristic for SH.
- Seed/family grouping kept explicit in the compatibility register.
