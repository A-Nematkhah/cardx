# H10 retrospective

The controller was defined before the threshold sensitivity replay. Input was the archived H10 development comparison CSV, with receipt references and digest in the accompanying metrics. The evaluation used no independent scores or held-out outcomes. H10 did not use H15 Evolution V2, so the replay projects the already admitted H10 arms and observed training ages.

| Generation | Development observation at 100k and 300k | Default |
| --- | --- | --- |
| 1 | Selected arm had 19 clean and 1 unsafe at each look | Continue |
| 2 | Selected arm had 20 clean and 0 unsafe at each look | Stop on development target |
| 3 | Observed historically, omitted under default stopping | One generation avoided |

With 450,000 charged and committed candidate interactions per historical generation, Gen2 stopping projects 900,000 versus 1,350,000, a 450,000 or 33.3% reduction. Including the same 300,000 donor acquisition analytically gives 1,200,000 versus 1,650,000, a 27.3% reduction. The original campaign reused the donor and did not incur those acquisition interactions again. One of three provider requests would be omitted. The third receipt accounted for 3,049 input tokens, 377 output tokens and USD 0.00461935, about 41.0% of the historical API cost. These are historical counterfactuals, before any V1.1 compilation, wall-time or independent evaluation effects.

The clean lower bound of 0.90 or the unsafe upper bound of 0.10 makes even 20 perfect episodes insufficient and continues through Gen3. Relaxing the clean floor to 0.70 retains the Gen2 stop in this trace. The sample can miss uncommon failures and later gains. Same-generation checkpoints share development scenarios. The independent panel and paired prospective campaign comparisons remain necessary.

[Reproducible metrics](H10_OFFLINE_METRICS.json)
