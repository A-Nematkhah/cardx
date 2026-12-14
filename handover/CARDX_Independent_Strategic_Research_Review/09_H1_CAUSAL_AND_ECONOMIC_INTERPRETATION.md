# Shared replay · effect, mechanism and price

## Reconstruction from pre-C development records · X5–X9

I read the six evaluation JSON files for each of six runs. For every episode I checked unsafe against collision OR positive geometric_overlap_steps and clean against success AND no unsafe. All 720 agreed, with only 20 distinct pairs of initial state and observation digests across the entire set. In these records unsafe counts equal native collision counts. They are not independent diagnostics of continuous safety. Entries below are clean / unsafe counts out of 20. Columns are thousands of committed recipient interactions. A and unpaired B are scouts.

|Run|50|100|150|200|250|300|First / confirmed k|
|---|---|---|---|---|---|---|---|
|A|1/7|4/8|7/5|11/3|13/3|13/3|200 / 250|
|B|1/8|4/7|6/5|7/5|5/5|9/3|300 / censored|
|1 independent|5/9|8/6|6/5|12/4|11/5|14/3|300 / censored|
|1 shared|11/2|16/1|19/1|18/2|18/1|18/2|50 / 100|
|2 independent|1/5|7/3|10/4|9/3|11/2|11/3|200 / 250|
|2 shared|17/2|19/0|19/0|19/1|20/0|20/0|50 / 100|

Historical rule ≥9 clean and ≤3 unsafe twice consecutively. Final clean differences +20 and +45 percentage points. At 100k differences +40 and +60 points. Matching parameters start 45d68e32… for seeds 71001/71002 and 8614f167… for 72001/72002. Orders independent-first then shared-first. Same 300,000-row bank 9415567a… and recipient 24658172…. These are two paired recurrences conditional on training design, bank and evaluation panel. Even two wins in two independent symmetric sign trials would yield one-sided .25. The scouting, repeated panel and shared bank obstruct a population interpretation.

**Threshold sensitivity, descriptive only.** At ≤2 unsafe with the same clean floor both shared arms still pass twice by 100k. Neither control confirms by 300k. One cannot carry the 60% comparison over to the stricter screen. At zero unsafe in 20, a one-sided 95% independent Bernoulli upper bound is 13.91%. Repeating the panel does not turn it into 40 trials of a fixed policy.

## Why the percentage can reverse

|Block 2 boundary|Independent|Shared|
|---|---:|---:|
|Committed training to confirmation|250,000|100,000|
|Recorded development through that point|13,421|3,530|
|SAC updates|249,900|99,900|
|Profile active seconds|5,120.202|2,283.208|
|Profile CPU seconds|5,111.506|2,267.281|
|Complete 300k profile active seconds|6,126.403|7,192.144|
|Full development|15,892|8,829|

Warm differences 60% fewer committed steps and 55.41% lower active time to screen. Full-horizon shared is 17.40% slower. The time-to-screen comparison reads prefixes retrospectively. Both arms actually ran to 300k. Whole segment settlements 6,128.996 and 7,194.515 seconds include different closing overhead. Block 1 closure estimates 2,520.32 s at ≥100,617 physical shared steps. Its comparator time to confirmation is right-censored. A reconstructed time based partly on file dates is weaker evidence than a profiler.

For a **dedicated** donor charge the fresh scout's 300k train, 299,900 updates, 15,883 development and 5,775.746 s once. One Block-2-like recipient then requires 400k versus 250k train and 8,058.95 versus 5,120.20 s, about **57.4% more** active time. With m identical always-needed recipients, savings fraction = 1 − (5775.746 + 2283.208m)/(5120.202m). At m=2 it is −0.99%, m=3 +17.8%, m=4 +27.2%. Strict break-even m>2.036, and ≥20% requires four. Train steps alone tie at two. At full H the warm cost is already higher, so no finite m saves wall time for that fixed-H policy. Do not equate a better policy for greater cost with savings.

If a fresh donor attempt fails like the old 30k scout, include its 566.49 seconds and work in the appropriate campaign. If A is a legitimate candidate in both methods, both pay it and both can stop on it. If A suffices, replay may have no marginal value. A reached the exploratory screen itself. Never assume a fixed number of consumers while claiming first-feasible stopping. Include the option of keeping A. The historical two seed blocks are not four paying customers.

**Uncertainty stress.** Suppose a bad transfer consumes 7,192 s before requiring a new full independent attempt, versus a 2,837 s saving when useful. Even before donor amortization, positive mean savings need a useful fraction above 7,192/(7,192+2,837) ≈71.7% in that stylized model. At four uses add 1,444 s per attempt, raising the threshold to about 86.1%. This is sensitivity arithmetic, not an estimated probability. Different fallback costs move both thresholds.

## What randomization would identify

Assignment to a bank changes minibatches, target estimates, actions and later self-collected data. The paired total effect includes those downstream changes. Conditioning on achieved coverage would block a mediator. Separately test these explanations.

|Explanation|Discriminating contrast holding learner and batch fixed|Residual limitation|
|---|---|---|
|Good demonstrations or late curriculum|First 100k vs last 100k of same donor, equal draws, plus full bank|Time also changes state support. Last slice still costs 300k.|
|Volume or diversity|Uniform 100k subset of full archive vs all 300k|Full acquisition cost for both. Repeat subset seeds if influential.|
|Ordinary prior replay|Uniform pooled buffer with realized donor fraction logged vs fixed symmetric mixing|Early mixture changes strongly. No unique replay claim if tied.|
|Training intensity|Own-only with matched updates, then own-only at matched wall budget|Update-to-data changes optimization. Show both axes.|
|Initialization|Actor-only warm start with fresh critics, no shared rows, charge same donor|Tests simple transfer without claiming exact ROSKA.|
|Reward compatibility|Different prospective lineages × fresh donor draws|Do not infer from coefficient variants.|
|Correlated donor luck|Independent donor seeds as outer blocks|One new donor cannot estimate donor variance reliably.|

Preserve the original excess ≥617, missing physical tails for paused RQ3 and Block 2 control, and failed initial 14,200 recorded control steps. The final reconciliation gives conditional upper bounds 560,617 for Block 1 treatment, 362,000 for Block 2 control and 450,000 for RQ3. They are reservation envelopes, not measured consumption. Estimates above use recorded prefixes. No historical compliance or total savings certification.

## Update · Reward C confirmed on disk, 13 December · X13–X15

Reaggregated both arms' 12 raw checkpoint JSONs (240 more episode records). All endpoint and clean identities agree. The new panel has 20 distinct starting state/observation pairs, none matching the B panel. Thus 960 checked episode records across the eight runs, 40 distinct starting pairs altogether. Both C arms report initialization 7cbb2f03… (73001/73002), order O then F. Same A digest and actual shared ratio .5 in the treatment receipt. No prefix arm.

|C arm|50|100|150|200|250|300|First / confirmed k|
|---|---|---|---|---|---|---|---|
|O|1/7|5/3|2/6|4/2|9/2|12/3|250 / 300|
|F|16/1|16/0|17/2|17/2|16/2|20/0|50 / 100|

18,126 vs 10,663 evaluation steps and 300k training each, recorded reconstruction and uncommitted upper zero. Observed confirmation profiles 5,573.526 vs 1,852.656 s (66.76% warm reduction) but full F 5,801.893 s is 4.10% slower. At the pointwise 10% screen O would not confirm. Charging the old source as an illustration gives 7,628.40 s for one F, about 36.9% above O. Break-even exceeds 1.55 identical consumers, and 20% saving needs at least three. Neither the old donor timing nor the use count is guaranteed on a new runtime.

The archived offline stride sample reports 9,873/10,000 identical C labels against each of A and B, 119 quadratic activations and eight stall activations. I verified the diagnostic report, not a new relabel. This is donor-specific. Rare rewards can have high leverage through terminal bootstrapping or altered policies. Equality percentages cannot establish behavioral equivalence. There is now evidence against a pure original-panel artifact but little separation of rewards on the prior data. A strong challenge must create materially different labels on supported actions and separately check whether useful transfer survives. No credible claim of zero negative transfer across lineages.

### A paired check and a decision boundary

On C at 100k, matching by initial state gave 12 shared-only clean successes, one independent-only success, four both and three neither. At 300k the counts were 8, 0, 12 and 0. Pairing is useful, but a test using only these discordances would condition on one learned pair.

At a one-recipient target saving of 20%, the largest affordable source cost at the observed recipient timings is .8 × 5120.202 − 2283.208 = 1812.95 s for Block 2, and .8 × 5573.526 − 1852.656 = 2606.16 s for C, before any additional calibration. This is a more useful price target than claiming that any 100k prefix must work. The P learner could be slower, fail or require extra evaluation. Measure its own time and recompute the boundary. The original source alone cost 5775.75 s. A full-source, single-consumer 20% saving was impossible at these reference prices even with free recipient training.
