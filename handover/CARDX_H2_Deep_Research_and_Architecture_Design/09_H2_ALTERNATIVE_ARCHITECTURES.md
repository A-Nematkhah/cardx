# Four designs and the decision

All designs have the same K, reward hashes, fixed SAC horizon, measured simulator accounting, checkpoint grid, operational stop and independent endpoint. Details in 11. Values below are nominal successful calls before verification. An endpoint miss is not a cheap success.

|Design|Allocation and evidence|Training / dev episodes|Best argument against|
|---|---|---|---|
|A • uniform progressive|Six equal rounds of four. Inspect only at the end for A-task selection.|1.2M / 480|Exhaustive learning cost. At 950k strict round-robin has zero H completions.|
|B • serial SH|100k all, 200k top two, 300k top one. No re-entry.|700k / 280|Eliminates a late winner at an unvalidated 100k, no second terminal option if safety reverses.|
|C • ORSO-inspired|50k each, balance weighted pulls, force one completion if necessary, 19 total.|950k / 380|Small-n coefficients and correlated development panels can reduce it to round-robin with an arbitrary forced finalist.|
|D • protected progression|150k all, advance two plus one reserved third to 200k, finish best two at 300k.|950k / 380|The fourth can still win, probe can displace an eventual winner and only two get H.|
|Control U3|Three pre-randomized identities run fully at equal effort, fourth excluded independently of scores.|900k / 360|Strong cheap control under weak signal, can omit the best before seeing data.|

## Transparent design preference

Scores are judgments from 1 weak to 5 strong. Higher is better, including lower burden. They describe structural opportunity and risk, not estimates of accuracy. Read columns A/B/C/D. The decision has a hard evidence gate in addition to this illustrative trade-off.

|Criterion|A|B|C|D|Reason|
|---|---:|---:|---:|---:|---|
|Saving potential|1|5|4|4|Full ledger vs clipped halving vs two 19-block caps|
|Selection quality|5|2|2|4|Terminal alternatives and age at first cut|
|Avoid false removal|5|1|2|3|Completion coverage and re-entry|
|Safety preservation|5|2|2|4|Availability of terminal substitutes before lock|
|Mild assumptions|5|2|1|3|Rank stability vs cumulative concentration|
|Low calibration burden|5|2|1|2|All differential designs need new data|
|Simplicity|5|4|2|4|Number of data-dependent decisions|
|Memory|5|5|5|5|One disk-backed worker|
|Checkpoint cost|2|4|2|3|Writes and potential churn|
|H1 portability|5|3|2|4|Regime shift changes allocation evidence|
|H3 interface|4|4|5|5|Replaceable block allocator|
|Reproducibility|5|5|4|5|C includes floating decisions|
|Comparator value|5|5|4|4|Recognizable controls|
|Defensibility|5|3|2|4|Auditability and comparable ages|
|Laptop fit|3|5|3|4|Serial duration and switching|
|Equal weights|65|52|41|58|A wins on uncertainty|

With only savings weight changed from 1 to 3, totals are 67/62/49/66. At 5 they are 69/72/57/74 and at 8 they are 72/87/69/86. Thus D is a plausible research candidate in a middle range of emphasis on training reduction. Choosing a weight after seeing scores cannot validate it. A is the justified current allocator. B should win on simplicity if it matches D on safety and retention for lower total cost. C should win only by measured benefit.

## Why test D

A full schedule provides a reference and no adaptive saving. A 20% nominal saving requires ≤19 full 50k blocks out of 24. Protecting all through 150k consumes 12. Two terminal alternatives require six more. Precisely one block remains for a third candidate. The resulting integer allocation is maximal under those constraints. Four through 200k plus two completions needs 20 blocks and saves only 16.7%. A jump from 150 straight to two finalists costs 18. Without evidence that the extra block changes outcomes favorably, this simpler ablation is essential. The 20% target and two-finalist requirement are design choices, no global optimum is asserted.
