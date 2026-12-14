# Audited observations and synthetic decisions

## Archive reconstruction

Read-only numerical analysis used standard-library file parsing. No simulator, policy inference or learner was invoked. A1 contains 23 records including selected historical negatives, distinct seed runs and attempts without curves. A2 records source SHA-256, ordered initial state and observation pair digest, counters and counts. Each of 48 receipts had 20 episodes. Recomputed unsafe as collision OR geometric_overlap_steps>0 and clean as success AND no such event. All 960 flags of each type agreed. This checks stored observations, not the simulator's continuous geometry.

|Arm|50k|100k|150k|200k|250k|300k|First / confirmed k|
|---|---|---|---|---|---|---|---|
|A, RQ2|1/7|4/8|7/5|11/3|13/3|13/3|200 / 250|
|B0, unpaired RQ3|1/8|4/7|6/5|7/5|5/5|9/3|300 / censored|
|B1 O|5/9|8/6|6/5|12/4|11/5|14/3|300 / censored|
|B1 F|11/2|16/1|19/1|18/2|18/1|18/2|50 / 100|
|B2 O|1/5|7/3|10/4|9/3|11/2|11/3|200 / 250|
|B2 F|17/2|19/0|19/0|19/1|20/0|20/0|50 / 100|
|C O|1/7|5/3|2/6|4/2|9/2|12/3|250 / 300|
|C F|16/1|16/0|17/2|17/2|16/2|20/0|50 / 100|

Cells show clean/unsafe counts out of 20. First and confirmed use the historical ≥9 and ≤3 rule on consecutive grid looks. A1 corrects the older compatibility register on realized development overlap. The first six trajectories reuse exactly the same ordered pair digest, despite nominal panel names. C uses a different set with zero shared pairs. Each F shares its reward hash and matched initialization with its O partner, plus the same 300k A donor across F. A, B and C have distinct hashes. For a stride sample of donor labels the C equality fractions against both A and B were .9873 (handover/CARDX_Reward_C_Offline_Qualification/REWARD_C_DONOR_COMPATIBILITY_DIAGNOSTICS.md L20–21). Effective diversity is poor.

At the proposed stricter empirical threshold only B2 O and C O qualify at 250k among five isolated curves. Both lose that status at H through y=3. Thus 2/2 of these early accepts reverse, 2/5 isolated arms exhibit an adjacent eligible-risk to ineligible-risk transition and 0/3 shared do so. Under the historical threshold 3/5 isolated curves first cross **after** 200k versus 0/3 shared. These are counts of trajectories, not independent rates. The isolated strict terminal set is empty. Spearman, Kendall, top-k, false exclusion and population regret for a valid matched multi-family search are unavailable. A correlation computed across this mixture would combine interventions and seeds.

The Reward C review's REWARD_C_COST_TO_QUALITY.csv gives O 5,573.526 active seconds to 300k, F 1,852.656 to 100k and 5,801.893 to 300k. Incremental training reduction is 66.67%, time reduction 66.76%, full-horizon premium 4.10%. Counting observed dev steps yields 318,126 versus 104,271 at confirmation, excluding any separate donor. Adding A's 300,000 training and 15,883 evaluation steps gives 420,154 for a first recipient before other overhead. A single-recipient total saving does not follow. No negative transfer was flagged under the frozen Reward C review criteria. Block 1 treatment exceeded authorization by at least 617 interactions. Earlier interrupted work and the Block 2 control tail are incompletely settled. C profile snapshots and later settlement times differ by seconds. A2 first_pass_k and confirmed_k are cumulative as of each row. Blank means not yet observed. Do not splice generations of accounting.

Native 100k endpoints are .40/.20 and .30/.50 clean/unsafe. The independent audit reports 869 shared training starts. The 03C1 fixed numeric controls end at 25k under a different ABI. RQ2 seed 13 spent 30k without a scientific evaluation. An earlier interrupted H1 control has no usable look. The 128/256-step engineering runs provide no scientific curve. CARD++ gate1_v3/baseline_audit.md L23–46 records −.646 against legacy progress on one view. The nested gate1_v4/reports/v4_3/endpoint_evaluation/learning_curves.csv has three same-round IDs, two early seeds and only seed 22M beyond 10k. Its outcomes and selection process cannot fill H2 gaps. A1 records the six legacy ID/seed traces. No compatible partial trajectory is credited.

## Historical cost correction

A7 replays only the old diagnostic trio A, B2 O, C O. Inspect handover/phase_h1_closure_h2_feasibility/_build_package.py L615–670 and the earlier H2_RETROSPECTIVE_SCHEDULER_COMPARISON.csv. Its score is 1000 times the historical pass flag plus z−10y, then z, −y and reverse lexical identifier. At 50k A and C tie at 1/7. The name breaks the tie against A. At 100k B2 O beats C by 7/3 to 5/3. The loop breaks on one survivor. Its completion branch requires reaching the last rung so the actual selected arm is still at 100k and fails the old screen.

|Diagnostic trace|Train|Committed G|Looks|Dev steps|
|---|---:|---:|---:|---:|
|Previously stopped|250,000|249,700|5|14,883|
|Charge only additional H endpoint|450,000|449,700|6|17,354|
|Finish on every 50k boundary|450,000|449,700|9|24,929|
|All three to H|900,000|899,700|18|49,901|

Under the old H screen, B2 O at 11/20 loses 10 percentage points to A at 13/20 and retains one of three historical feasible entrants. Under the new risk screen all three fail and regret is undefined. This corrects the interpretation of a prior replay without modifying it. The unmatched trio cannot estimate the proposed allocator's benefit.

## Synthetic test executed

A3 contains 16 fixed stress cases × four synthetic IDs × six possible looks. A4 contains 2,355 trace events with only reached counts, reasons and cumulative time. A5 contains 112 case-method outcomes. All data in A3–A6 are artificial. One fixture is one synthetic search with a single paired seed. No random training. For each policy start empty, reveal only the next requested row, charge the declared cost, apply 11, log pauses and exclusions, close, then inspect terminal truth in a separate scoring pass. No future quality is used for scheduling. Costs are synthetic known prices. A missing row is never filled. A censored request has no observed block and no charge beyond the available prefix.

Base train time is 950 s per block. Each block attempts five writes at 4 s each, each evaluation uses 3,000 steps and 10 s, switches 4 s and returning dormant arms 40 reconstruction steps and 6 s. CPU is .98 times wall, peak 2 GiB and retained disk 30 MiB per attempted write. These are fixture prices. The failed final publication case assumes no newly durable steps in that block, retains attempted updates and skips evaluation. Missing evaluation charges a full attempt. Wall cap 30,000 s except 10,000 in exhaustion. No independent verification simulated. Terminal results are empirical locks only.

|Allocator|Winner misses / 11|Mean feasible recall|Training on normal completion|
|---|---:|---:|---:|
|A|0|1.000|1.20M|
|RR19|11|0|.95M|
|U3|7|.818|.90M|
|B|6|.242|.70M|
|C|7|.273|.95M|
|D|6|.515|.95M|
|D without probe|6|.515|.90M|

Denominator is complete, nonfault cases with a feasible H oracle. One no-feasible case leads to abstention. Missing, censored, checkpoint failure and exhaustion stop separately. In D they stop after 250k, 500k, 250k and 500k attempted training respectively. Only 200k are committed on the publication failure. A synthetic warm-up cost of 100 nonupdate steps per started learner is reflected in G. RR19 never reaches H. U3 and C are sensitive to fixed order because several adversarial changes occur on d. Frequencies are not expected rates.

D identifies the winner in fast, plateau, safe-reverses, permanently-infeasible-competitor and variable-price cases. It misses slow, late, unsafe-improves, nonmonotone, oscillating and near-tied winners. The late case costs 25 points of clean success. In the variable-price case D uses 22,932 versus A's 25,832 synthetic seconds, only 11.23% less despite 20.83% fewer training steps. B uses 17,622. Counters and seconds can favor different decisions.

No probe changed the D finalist set in these 16 cases. A6 therefore examines the mechanism directly, without changing those fixtures. Label 150k ranks 1–4, enumerate 24 possible 200k permutations and four possible unique H winners. Under the illustrative equal-weight Cartesian product, D and two direct promotions each retain 48/96. The probe rescues 16 and displaces 16. Rank four is never rescued. Its value requires real dependence between the 200k ordering and H. This is a falsifiable reason to charge for the ablation, not evidence of improvement.
