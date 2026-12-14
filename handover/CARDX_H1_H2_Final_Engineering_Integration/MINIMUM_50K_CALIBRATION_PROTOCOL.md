# Minimum 50k Calibration Protocol (NOT AUTHORIZED / NOT EXECUTED)

## Question
Does Shared Replay at 50k provide ranking information about reference-horizon reward quality comparable to isolated 100k/150k?

## Design (smallest informative)
1. Reuse existing complete shared/isolated curves (B1/B2/C + donor A) for diagnostics only — insufficient for ranking claims alone.
2. If new data required: fixed existing donor + ≥4 **diverse** immutable reward lineages (not A/B/C near-duplicates), one matched seed, shared ratio 0.5, full curves 50k…300k, common 20-ep development panel.
3. Optional paired isolated controls on the same identities/seeds if budget allows; otherwise stage isolated later.
4. Endpoints: Spearman/Kendall of 50k vs H ranks, feasible-set recall, winner retention, false elimination, saturation (near-tie early successes), donor-inclusive cost.

Do not tune promotion rules on the evaluation panel. Do not run multi-million-step campaigns unless this minimum panel remains inconclusive on the decision.
