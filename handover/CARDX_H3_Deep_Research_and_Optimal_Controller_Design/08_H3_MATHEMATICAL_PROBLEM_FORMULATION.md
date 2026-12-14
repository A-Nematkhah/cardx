# Constrained sequential decision problem

## Variables and population

Fix task, scenario law Q, donor d, replay regime r, code and ordered pool R of three distinct immutable rewards. A search g has a presampled permutation and seed bundle J covering network, learner, environment and replay randomness. Matched arms may share seed values while maintaining distinct state. Independent search replications draw fresh bundles. Let π_ij(t) be the potential policy after t committed training steps on arm i and seed j with a fixed continuation protocol. H=300,000 and Δ=50,000. The prefixes exist as potential outcomes even when unpurchased. Regime or recovery changes that break exact continuation break the replay argument.

For independently drawn scene X, U=1{any native collision or recorded overlap}, Y=1{native goal}(1−U), O=1−Y−U. Define s_ij(t), c_ij(t) as conditional means over X. Define S_i=E_J s_iJ(H), C_i=E_J c_iJ(H) conditional on the frozen pool and d. A donor-population claim requires a separate outer draw. Never plug a single fortunate policy into an expectation over J.

## Primary Task A · retain Master Plan §10

Let F={i:S_i≥s₀, C_i≤ε}, S*=max_F S_i and Fδ={i∈F:S_i≥S*−δ} if F is nonempty, else both sets empty with S* undefined. Proposed design values s₀=.45, ε=.10, δ=.05 absolute probability, subject to freeze. For policy P under vector B, write I for the reward attached to the released H checkpoint or ⊥. Define

    Aδ(P) = Pr(F≠∅, I∈Fδ) + Pr(F=∅, I=⊥)
    maximize Aδ(P) subject to Σ physical costs ≤ B pathwise,
      at most one (i,j) reaches H in each operational search,
      Pr(release of policy with s<s₀ or c>ε) ≤ αV,
      and one immutable verification attempt at most.
    Within prespecified noninferiority tolerances minimize expected complete active seconds.

The risk constraint concerns the actual released policy, conditional on the sampling assumptions of 15. It does not bound C_i for all seeds. Report correct abstention, erroneous abstention, invalid/incomplete operation, feasible release, regret and cost separately. Never let a high empty-pool frequency or infrastructure failure make abstention appear successful. Treat invalid searches as failures in Aδ even when F is empty. Estimate over matched independent searches with a prespecified pool distribution. If the pool is fixed, qualify the conclusion accordingly.

For one-seed reference studies define F_j and Fδ,j by replacing S_i,C_i with s_ij(H),c_ij(H). A finite exhaustive panel gives only a noisy empirical oracle, marked with hats. The one-finalist pilot can estimate verified release and price, not oracle success. Calibration may separately buy all prefixes for hidden scoring. Reward-level F requires independent replication and honest uncertainty even for the oracle.

## Why this constraint matters

Take two worlds with identical paid prefixes, identical reached H policy (.80,.05), and one excluded arm (.40,.20) or (.95,.01) at H. All observable data have the same distribution. If the latter arm was excluded, the decision is δ-correct in the first world and wrong in the second. More testing of any observed policy cannot distinguish the worlds. In symmetric indistinguishable prefixes with a uniformly random unique late winner, any one finalist hits with probability 1/3. No distribution-free exact BAI promise is defensible.

## Separate protocols

**B, cost to a satisfactory policy.** Freeze target and cap first. Use the same two successive own-age base looks (≥9 clean and ≤3 unsafe in 20 each, H2 historical crossing only) in every method. At the first such pair lock the latter and verify once under the same .45/.10 bound. It can be earlier than H. Optimize capped time to verified attainment with an attainment-rate constraint. A failure is not attainment. Protocol B disables optional extra looks that could alter this crossing. Never require baseline completion after a hit.

**C, supported policy under a budget.** At a normal planned stop compare only latest complete policies at their actual ages. Use the 13 empirical thresholds and priority, one frozen verification. Optimize verified feasible quality under B, report age and support. No opportunistic history maximum. Abnormal stop means no release. Use separate protocol IDs and budgets. Tasks B and C are alternatives to A and do not overwrite its results.

## Information and decision epochs

D_b contains only settled prefixes, visible episode receipts and exogenous protocol, resource and timing information. Policy decisions are measurable with respect to D_b. The hidden suffix, future seed outcomes, oracle and verification rows stay with the data owner. A transition returns either a priced receipt or a priced failure. A full dynamic program would require a kernel for the next checkpoint given the complete learner and data state. The summary D_b need not be Markov. The proposed controller is a bounded history rule, without a claim of Bayes or global optimality.
