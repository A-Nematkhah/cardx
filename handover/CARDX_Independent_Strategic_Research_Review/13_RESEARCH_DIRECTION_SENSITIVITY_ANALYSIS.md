# How the recommendation changes with priorities

These are subjective decisions under uncertainty. No cell measures a scientific effect. A safety failure is an absolute veto regardless of score. Positive columns mean more of a desirable property. Simplicity reverses engineering complexity. API independence measures whether the mechanism can be studied without expensive generation.

**Anchors.** 0 unusable or absent, 1 severe obstacle or conjecture only, 2 weak or costly, 3 plausible conditional case, 4 strong fit with a defined validation path, 5 exceptional fit with little residual obstacle on that criterion. For evidence specifically 0 none, 1 adjacent theory only, 2 indirect empirical precedent, 3 local exploratory support for a component, 4 replicated direct evidence, 5 independently confirmed. For novelty 3 means a testable distinction under meaningful overlap, 4 a more distinct unverified hypothesis, 5 would require a convincing exclusion of near equivalents. Confidence low means several pivotal assumptions, medium-low means some transferable evidence, medium means a concrete artifact or analytic constraint supports feasibility. No rating implies a probability.

The balanced profile gives RL cost, safety, novelty and feasibility most weight. Evidence and thesis completion matter because the host is serial and the historical data are selective. Sum score × weight / 100. All rows sum to 100. Columns follow 12 in this order.

novelty · evidence · RL_savings · safety · rigor · falsifiability · feasibility · reproducibility · generalization · simplicity · API_independence · negative_result_value · journal · thesis

|Profile|Weights in column order|
|---|---|
|balanced|11 9 13 12 6 6 10 5 4 4 3 5 6 6|
|novelty|32 4 10 8 7 5 5 3 5 2 1 4 10 4|
|compute|6 5 40 9 4 4 6 3 4 3 2 4 5 5|
|feasibility|4 7 8 8 4 6 26 8 2 12 6 3 2 4|
|safety|5 6 8 36 9 6 7 5 4 2 2 3 3 4|

|Priority|Order with weighted means|
|---|---|
|balanced|D1 3.84 · D2 3.77 · D3 3.50 · D9 3.42 · D7 3.20 · D4 3.17 · D8 2.99 · D6 2.92 · D5 2.83 · D10 2.81|
|novelty|D2 3.69 · D7 3.65 · D1 3.64 · D3 3.44 · D8 3.21 · D10 2.95 · D4 2.84 · D6 2.75 · D9 2.73 · D5 2.71|
|compute|D1 3.90 · D2 3.88 · D7 3.79 · D8 3.63 · D5 3.23 · D3 3.09 · D6 2.99 · D4 2.81 · D9 2.69 · D10 2.58|
|feasibility|D9 4.16 · D1 4.03 · D2 3.68 · D4 3.57 · D3 3.46 · D6 3.10 · D5 2.71 · D7 2.70 · D8 2.62 · D10 2.60|
|safety|D9 4.09 · D3 4.06 · D2 3.96 · D4 3.88 · D1 3.66 · D6 3.02 · D10 2.95 · D7 2.89 · D8 2.82 · D5 2.66|

**Interpretation.** D1 and D2 are close. A one-point downgrade in D1 evidence costs .09 balanced and reverses the .07 lead. Its local evidence concerns full-bank B, not the untested short prefix. D2 stays top three throughout. Its penalty is the price of full curves needed to measure a miss. D9 wins ease and safety by changing evaluation only. Its low training leverage disqualifies it as the primary thesis. D3 is attractive for safety but cannot reduce many training jobs if scene evaluation remains cheap. D7 has the best speculative scale benefit alongside D8 but an untested many-weight requirement. D4 is defensible but relies on duplicate prevalence. D5 has direct LaRes overlap, D6 must outperform already compact features and D10 needs multiple genuine defects.

The choice of D1 rests on the cheapest experiment likely to change the decision and the observed source cost reversal. It is not robust dominance. If the new contrast shows weak transfer or source generation cannot be amortized, prefer D2 only when a complete prospective curve panel is affordable. If conservative safety evidence is the dominant requirement, use D9 as a measurement aid with D3 replication and abandon aggressive savings claims.
