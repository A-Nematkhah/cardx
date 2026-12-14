# Reanalysis and bounded stress study

## Reproduce

From this package in the original workspace use Python 3.10 with the standard library, Git on PATH, assertions enabled. Use a copy for regeneration so the issued manifest remains a snapshot.

~~~powershell
python -B audit.py
python -B archive.py
python -B fixtures.py
python -B checks.py
~~~

audit.py regenerates 02 and A1 against the local repositories. archive.py reads only completed development records, verifies hashes from D, checks episode predicates, policy binding, identical scene IDs and agreement with 24 raw receipts and recomputed counts. It writes A2–A5. fixtures.py creates hypothetical probability tables and fixed schedule contrasts A6–A8. checks.py verifies numerical gates, packaged invariants and historical H1 receipts. No project imports, environment, training, extra seeds, or production controller. A1 contains source fingerprints, not copies of external repositories. Rerunning against changed source files can produce a different inventory.

## Real development evidence only

One calibration seed tuple (7,200,001 network, 7,200,002 learner, 7,200,003 train), common validation seed 7,200,100, same 20 scene identities across 24 looks. Thus 480 episode records, 20 matched scenes and four structurally related trajectories. All conditional on the frozen Mode A bank. Historical physical authorization NONCOMPLIANT. No causal savings or independent seed inference.

|k steps|A clean/unsafe|B|C|E|Operational order|Tie-aware Spearman vs H|
|---:|---|---|---|---|---|---:|
|50|19/1|16/2|16/1|16/2|ACBE|−.544|
|100|18/2|17/2|17/3|16/3|ABCE|.258|
|150|16/4|16/3|20/0|17/3|CEBA|−.258|
|200|17/3|17/3|18/2|18/1|ECAB|−.544|
|250|17/3|17/3|19/1|17/3|CABE|−.333|
|300|19/1|20/0|19/1|19/1|BACE|1|

Counts from D/RECOMPUTED_LEARNING_CURVES.csv. Correlations use D/OPERATIONAL_AND_TIE_AWARE_RANK_ANALYSIS.csv with matched average ranks, excluding ordinal from scientific comparisons. At H, B differs from each other arm by one favorable scene. No superiority or population safety finding.

From F/CORRECTED_SCHEDULER_RESULTS.csv and D/PROTECTED_PROBE_VALUE_ANALYSIS.md, uniform full 1.2M recipient steps retains 4/4 feasible arms. Shared PPT 750k keeps A and B via third-place B at 50k, no-probe 700k keeps A and C, 100k Top-2 800k keeps A and B. Each reduced schedule has 2/4 feasible recall. These nominal replay costs exclude faults, verification and investment. 100k retention of B in two slots does not imply B wins a single slot.

**New diagnostics.** A3 enumerates all C(20,10)=184,756 common ten-scene subsets without replacement per age using proportional H2 risk priority and original ordinal. Count appearances of full-panel H winner B in the first two positions. At 50k 78,243 (42.35%), 100k 115,973 (62.77%), 150k 56,056 (30.34%), 200k and 250k 68,068 (36.84%), H 184,756. At H B ranks first on only half the subsets under ordinal ties. This is sensitivity to the observed cases, not independent samples or a forecast of additional scenes. A3 terminal-minus-current residuals at 150k range −1 to +4 clean and −3 to +1 unsafe episodes. A 150k recheck can hurt.

A4 enumerates ABC, ABE, ACE and BCE, preserving the original ordinal. After a 50k Top-2 or all-three continuation, promote only one empirically eligible 100k leader to H. Both 450k and 500k variants pick A,A,A,B, matching 2/4 subset-specific empirical winners. ABC and ABE miss B by one clean episode, ACE is tied at H. These subsets overlap. The third protected block is a testable expense, not a demonstrated advantage.

H1 compatibility register separately records two actual B treatment trajectories (71001/71002 and 72001/72002 network/learner) at H with 18/2 and 20/0 on a reused panel, plus C at 20/0 on another panel. Keep them separate from H2. Different run histories, panels, related rewards and one donor do not furnish independent samples of new reward families. Missing future seeds, extra fresh rows and verification are unavailable from this archive.

## Synthetic stress results

A6 gives all profiles at 50,100,150,300k. A7 uses 400 reproducible permutations/replicates per case with common random numbers across contrasts, independent streams per arm except the correlated fixture, exclusive three-category outcomes, and a fresh synthetic 100 gate. Profiles were chosen to include both gains and harms. The seed_effect row overrides each curve with a single persistent high/low draw per learner. verification_shift forces 78/15 on verification. missing forces an incomplete cut charged through the scheduled prefix. No scenario represents a pending H2 result.

Compare fixed choices thin20 (50k Top-2), all20 (all at 100k), all40 (extra batch for all at 100k), strict40 (simultaneous early support) and later_pair (100k top two measured at 150k). All use one 20-case H screen and a single verification. Simulated costs count standard blocks and batches at fixed prices, including intermediate base batches priced without observations. There are no simulated learner internals, recovery costs, intermediate harm stops or adaptive D policy. These are isolated contrasts, not validation of controller performance. The changed_arms diagnostic counts sensitive arms in the common 100k table. It is not fed into a scheduler.

|Synthetic profile|thin20|all20|all40|strict40|later pair|
|---|---:|---:|---:|---:|---:|
|Near-best feasible release, saturation|.580|.5675|.580|0|.5925|
|Ranking reversal|.0225|.035|.0075|0|.2425|
|Safety reversal|.0025|.005|.0025|0|.0375|
|Correlated common scenes|.3425|.3425|.380|0|.3625|
|Hidden late winner|0|0|0|0|0|
|No feasible policy|0|0|0|0|0|

Near means within .05 of best true feasible H probability for the synthetic realized paths, including verification failure as no release. MC standard error of one proportion ≤.025 for 400 independent replicates. The two late worlds agree through 150k. Extra evaluation hurts on some reversals. In the boundary fixture all20 has .0125 unsafe release vs .0075 for all40. Strict40 never releases since even zero unsafe cannot meet its multiplicity gate. Missing and forced-failure cases never release. Seed-effect variance .065025 persists as within-policy noise drops from .00820 at 20 to .000410 at 400.

For the boundary case mean synthetic seconds all20/all40/later pair are 10,172/10,155/10,983 at (1040,5), 20,475/20,427/22,111 at (2100,5), and 13,910/14,747/14,869 at (1040,300). Under cost miss (predicted 1040,5 vs realized 1500,45) they become 15,150/15,235/16,339. Prices revalue fixed branches without altering their choices. Lower time can reflect more refusals. Engineering safeguards for mispricing, empty reserves, censored suffixes and forecast overconfidence are specified in 25. No optimization or tuning on these fixtures.

## Does pivotality actually localize useful information?

A8 stratifies the same fixed branches by whether any arm can change the provisional choice under a single categorical reassignment at 100k. In correlated scenes 215 of 400 snapshots are sensitive. Uniform extra measurement changes near-best releases from 72 to 86 there and from 65 to 66 on the remaining 185. In ranking reversal, among 156 sensitive snapshots, the same extra measurement changes 11 to 2, whereas moving the pair later yields 48. In 244 insensitive snapshots that later pair still yields 49 versus 3. Thus pivotality is neither evidence of a favorable effect nor a detector of future reversals. These are exploratory strata from the same simulated worlds. Uniform remeasurement is not the selective D rule. Do not select or tune a world based on this table. A future paired ablation must test whether the selective spending adds anything over F0, fixed all40 and fixed later_pair.

## Direct check of previous training replicates

checks.py also verifies the SHA-256 and episode counts of 36 completed H1 development receipts (720 episodes) indexed in handover/CARDX_H2_Deep_Research_and_Architecture_Design/A2_ARCHIVE_CHECKS.csv. A10 preserves the counts, prices in steps and receipt hashes. A9 stores numerical checks. Ages below advance by 50k.

|Block|Shared clean/unsafe|Isolated clean/unsafe|
|---|---|---|
|B1|11/2, 16/1, 19/1, 18/2, 18/1, 18/2|5/9, 8/6, 6/5, 12/4, 11/5, 14/3|
|B2|17/2, 19/0, 19/0, 19/1, 20/0, 20/0|1/5, 7/3, 10/4, 9/3, 11/2, 11/3|
|C|16/1, 16/0, 17/2, 17/2, 16/2, 20/0|1/7, 5/3, 2/6, 4/2, 9/2, 12/3|

B1 and B2 differ by six clean episodes at 50k under sharing but only two at H. At the final age the isolated B2 and C counts meet the historical 9/20, ≤3/20 threshold and fail the stricter ≤2/20 screen. Do not relabel historical confirmations retroactively. This is actual between-trajectory evidence, insufficient for a reliable variance distribution. The H1 table is never pooled into the 24 H2 looks.
