# H2 mathematical contract

Let R={r₁,…,r_K} be a frozen pool with immutable training rewards and lineage graph. A replicate g binds R, an independently drawn seed bundle j, paired training stream, development scenes, code and regime. For each (i,j), πᵢⱼ(t) is the same learner after t committed training interactions, t∈{0,50k,…,H}, H=300k. Eᵢⱼ(t) counts paid evaluation steps, Gᵢⱼ(t) counts updates and Wᵢⱼ(t) is cumulative active time. Keep both attempted and committed counters. Allocation aᵢᵦ∈{0,1} activates one learner in decision b, Σᵢaᵢᵦ≤1. Age increases only on commit. Reusing an observation never advances age.

For episode e, Uₑ=1 if any recorded native collision or positive geometric overlap count occurs during the episode. Yₑ=1 if the native goal succeeds and Uₑ=0. Sᵢⱼ(t)=E[Y|πᵢⱼ(t)] and Cᵢⱼ(t)=E[U|πᵢⱼ(t)] over the prescribed scenario distribution. Use hats for sample means z/n and y/n respectively. No reward-return proxy. These events cannot co-occur. Maintain timeout, raw native success, collision, overlap and path metrics separately.

## Estimands

1. **A, primary.** At a common H define Fⱼ={i:Cᵢⱼ(H)≤ε and Sᵢⱼ(H)≥Smin}. Target i* maximizes S in F, then minimizes C. Terminal data must come from π(H). Under a vector ceiling B seek lower paired physical computation and active time subject to preservation of feasible selection. The pilot estimates agreement with the exhaustive **empirical** oracle on the same panel and separately verifies locked policy performance. The population reward target replaces S and C by expectations over j before applying constraints. One j cannot identify that target. The optimum among the realized trajectories and the reward maximizing expected performance need not coincide.
2. **B, separate.** First actual checkpoint satisfying the predeclared two-hit screen on its own history. Stop each allocator at the first qualifying receipt, including uniform and SH, even mid-round. Charge all prior jobs and both looks. Use the same independent verification process. If it fails, stop unqualified. Report attainment probability and resources through the fixed cap, censor failures including missing second hits. Do not compare the 100k hitting time of one method against compulsory 300k completion of another.
3. **C, separate.** Best currently trained, sufficiently qualified policy under B. For each learner keep only its latest completed evaluation. If all planned work ended normally at cap, compare current empirical feasible policies by clean count then lower unsafe then frozen order. Verify one lock. Ages may differ and are part of the output. Missing evidence, integrity failures or no eligible entrant imply abstention. No inference about H quality.

Design defaults for A and C are ε=.10 and Smin=.45. These are proposed screening/verification targets. B deliberately retains the historical 9/20 and ≤3/20 screen to distinguish a historical crossing from a stricter risk check. Report both thresholds by name. No observed safety classification is a physical guarantee.

|Set|Meaning|
|---|---|
|F̂(t)|Empirical z≥9 and y≤2 on 20 scenes at that age.|
|F̂(H)|Same definition using only complete terminal receipts. Missing members are unknown.|
|Fstat|Lower bound for S≥.45 and upper bound for C≤.10 on independent, single-look verification under the sampling assumptions of 11.|
|Fforecast|Would predict terminal performance from past observations. Disabled. No calibrated forecast exists.|

## Outcomes and denominators

Let T be the set actually reaching H with valid scores. On a complete external replay define F=F̂_full(H), i* by the terminal tie order, Pk the first min(k,|F|) eligible members. Winner retention is 1[i*∈T]. Exact identification is 1[locked=i*]. Also report tie-equivalent optimal clean counts, deterministic tie resolution and the number of tied items. Feasible-set recall is |F∩T|/|F|. Safe-top-k recall is |Pk∩T|/|Pk|. For screening at an earlier rung replace T by those advanced including probes. Report the two stages separately. D reaches at most two of four, so recall of all feasible arms cannot exceed 1/2 if all four qualify. This metric cannot replace top-one recall.

Constrained simple regret Δ=Sᵢ*(H)−S_locked(H) is defined only for a feasible selection and an observed feasible oracle. Report in percentage points with denominator. Undefined for abstention, unknown oracle, infeasible output or F empty. Record infeasible selections, failed verification, unjustified abstentions and correct no-feasible abstentions separately. A stopped search cannot infer F empty from a subset. False exclusion counts any eventual feasible arm denied H, including silent budget censoring. False early acceptance counts empirically eligible arms that later fail H on full traces. Administrative failure is a separate cause. No fabricated zero regret.

## Costs

For each method retain vector (physical training, evaluation, reconstruction, attempted updates, active wall, CPU, peak tree bytes, peak and retained disk bytes). For each category partition useful and wasted work. Physical interactions = attempted train + evaluation + reconstruction + any explicitly metered other simulator steps. Failed and duplicated steps are already inside those totals. Keep conservative journal liability alongside measured work and enforce both. Sum nonoverlapping active wall intervals across worker, evaluator and scheduler, recording serialization, hashing, loading, replay, switches, recovery and scheduling subspans. Sum CPU across processes without double counting parent aggregates. Log elapsed idle, analysis and commissioning separately. Use the maximum of concurrent memory and disk usage, not the sum of peak snapshots.

Compare total program cost Ccal + Cengineering + Σ Csearch + Cdonor where actually incurred. Marginal comparisons may cancel identical fixed work if reported alongside fully loaded totals. Allocate a reused donor once per declared portfolio and disclose recipient count. For cost dimension q, positive savings require (Aq−Dq)>0 and N(Aq−Dq)>Cextra,q to repay calibration. No arbitrary scalar converts RAM into steps. A resource-cheap candidate may be time-expensive. Under a hard wall constraint refuse the next unaffordable action, never switch silently to a cheaper policy.
