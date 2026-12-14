# Decision loss, information and computation

Let θ include true current and potential future policies, reward means and seed law. Given release i or ⊥, define the following distinct components. Set the conditional regret coordinate to missing outside its domain.

* Harm = 1[released and actual c>ε]. Also report excess max(0,c−ε). Keep a separate reward-level violation for C_i.
* Inadequacy = 1[released and actual s<s₀]. Report even if harm also occurs.
* Feasible simple regret = S*−S_i on i∈F. Report conditional distribution and unconditional near-best yield, so abstention cannot hide high risk.
* Late omission = indicator an excluded arm below the early screen would be in Fδ at H. Report at each cut using the same fixed-seed or population oracle as the estimand. Count administrative omissions separately.
* False abstention = 1[⊥ and F nonempty]. Report invalid operations separately.
* Resource vector = physical work and seconds from 16. Unnecessary cost can only be estimated relative to an equivalent outcome/target or a justified counterfactual, never by summing the prices of arms that lost.

Prefer hard vector budgets and simultaneous terminal bounds. Lexicographically rule out violations and invalid evidence, then optimize near-best yield at a common budget, then minimize seconds within noninferiority. A raw additive penalty λ per unsafe result would require a researcher-approved exchange between safety and seconds and a calibrated harm law. Do not infer this from replay. Marginal joint error control is not a bound on the conditional fraction of unsafe policies among releases.

## Optional research score

Restrict terminal decisions to valid actions satisfying the independent gate. A dimensionless binary decision error ℓ=1−1[correct Task A decision under 08] assigns one mistake per search, counting a false abstention or a miss equally. This is a declared preference. Keep harm hard and report the full vector. As sensitivity only, vary the false-abstention multiplier between .5,1,2. Never add correlated omission and regret again to this loss.

With a calibrated belief b(θ|D) and terminal rule class Γ, R(D)=min_d∈Γ E_b ℓ(d,θ). For a hypothetical forced decision among available policies, specify whether verification is included. Before H a mandatory-completion option is needed, otherwise all immediate decisions may be ⊥ and myopic value is zero. For budgets compare branches using the same fixed feasible rollout-to-termination policy ρ and remaining reservations. Let Rρ(D) be the risk of following ρ, and Rρ(D,a,X) that of taking a then ρ after observed X. A local score is

    g(a) = [Rρ(D) − Σ_x P(x|D,a) Rρ(D,a,x)] / predicted incremental active seconds.

Use joint outcomes for paired batches. With categorical counts k, prior α, a=k+α and b future scenes, P(x)=b! B(a+x)/(B(a)∏ x_l!), Σx=b. Enumerate 231 triples at b=20. The model assumes exchangeable observations conditional on that exact π. TRAIN needs the joint transition of new policy quality, risk, learning failures and cost, followed by new observations. ADD_SEED needs a hierarchical between-learner distribution and a complete funded path. PAUSE/RESUME are overhead in those branches. Irreversible state changes mean negative improvement is possible. Price mandatory downstream obligations explicitly and compare total path seconds separately. A multi-step payoff can be missed by this ratio.

Estimate scores over a prespecified model set (priors .5 and 1 per category, grouped residual and cost alternatives). Require positive lower improvement and stable ordering, validated on independent panels. Otherwise remain with D. Unknown is not zero. Mixed evidence currently prevents estimation of all competing action values.

## Worked synthetic calculations

1. Abstract two feasible hypotheses A better with probability .6 and B better .4, identical qualification. Immediate error .4. A one-bit diagnostic is correct with probability .8 under either hypothesis. The two signal masses are .56 and .44. Posterior error contributions are min(.48,.08) and min(.12,.32), giving expected error .20 and gain .20. At five seconds this is .040 expected errors avoided/s. If reliability is .55 both signals still favor A and gain is zero. This demonstrates decision relevance rather than interval shrinkage.
2. Suppose a fully priced continuation plus evaluation costs 1,050 s and the stipulated branch risks are .05 with probability .6, .30 otherwise. From .4 the score is (.40−.15)/1050=.0002381/s. A new complete paired replication at 12,500 s reducing risk to .10 gives .000024/s. These are assumed risks. In the first diagnostic's low-reliability world TRAIN wins, in the high-reliability world EVALUATE wins. If continuation payoffs have no credible distribution neither ordering is identified.
3. For an eligible hypothetical recommendation with error .30 versus false-abstention probability .70, the binary weighting above favors release at λ=1 and abstention at λ=.4, with indifference at 3/7. This arithmetic applies only after the hard gate. A gate failure is terminal regardless of λ.
