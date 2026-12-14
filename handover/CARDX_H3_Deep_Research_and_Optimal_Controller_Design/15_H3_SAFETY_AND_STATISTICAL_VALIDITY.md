# Statistical validity contract

## Outcome, support and sampling

Use episode OR of native collision or measured overlap as unsafe, even on a native goal, then clean = goal AND no unsafe. Remaining outcomes are other. Keep timeouts, truncated episodes, discomfort, minimum clearance and path efficiency as secondary diagnostics. Reject event loss, a duplicate scene at a checkpoint, missing identity or impossible counts. Condition on exact immutable policy, task and distribution. Changing checkpoint, seed, replay or environment starts a new stream. Never count twenty common scenes repeated six times as 120 iid observations about a fixed policy.

Assume iid draws from a prespecified scenario law independent of the selected policy conditional on the design. Sequential simulator case labels alone do not prove this. Freeze the randomization mechanism, effective-seed separation, scenario law and exchangeability argument. For a finite fixed panel without random sampling report finite-panel outcomes only. For random draws without replacement from a finite frame invert the appropriate hypergeometric tails. Correlated clusters require independent cluster units or separate design-based inference. If assumptions are unresolved, no population safety claim or statistically verified release.

## Screening protocol

At most three arms × six ages × two cumulative looks (20,40). Preassign fresh blocks by arm, age and increment. Reserve disjoint verification before allocation. Screening uses the raw empirical thresholds only. Report Wilson diagnostics labeled descriptive and optionally simultaneous one-sided Clopper–Pearson (CP) bounds. For two-sided intervals on two coordinates allocate αD=.05 over 3×6×2×2×2=144 tails, giving .05/144 each. With slots prespecified and each stream generated independently of the checkpoint from fresh scenarios, the union bound covers the event of any erroneous displayed limit at either possible look. This remains true when the decision to buy the second look depends on the first, by defining both potential batches up front. It requires valid marginal draws at every potential slot. With added seeds or more searches expand the family first. No cherry-picked pairwise p-values.

Prefer unpaired fresh screening batches in the adaptive pilot. For designed paired comparisons enroll both policies before seeing either batch. Store the pair key and the 3×3 joint table. For each binary endpoint use the two discordant counts and exact binomial symmetry test conditional on their sum for a fixed-look equality null. For an effect estimate use mean scene differences with paired intervals appropriate to the design. Adjust a frozen family of pairwise tests by Holm or avoid inferential comparisons in screening. Do not adaptively select the second member after reading the first on the same scenes. Ranking a selected maximum remains optimistic even with paired data. The confidence sequence in 05 is an alternative if many looks become necessary.

## One-shot verification

Freeze one policy hash, age, seed and verification block before examining its results. For 100 independent previously inaccessible scenarios, let Qβ denote beta quantiles. With αV=.05 use

    Ls = Qβ(.025, z, 101−z) if z>0 else 0
    Uc = Qβ(.975, u+1, 100−u) if u<100 else 1
    accept iff Ls≥.45 and Uc≤.10

Equivalently require P_{.45}(Z≥z)≤.025 and P_{.10}(U≤u)≤.025. Here z≥56 and u≤4, matching H2 constants. Ls(55)=.44728, Ls(56)=.45719. Uc(4)=.09926, Uc(5)=.11283. Bonferroni does not assume the endpoints independent. Conditional on the entire selection history and fresh iid verification, simultaneous coverage is at least .95 for that policy. Integration over histories bounds the probability of falsely certifying either constraint in a single search by .05. It does not imply near-optimality, guarantee a safe trajectory, measure reward seed stability or control the false discovery proportion. For multiple intended release opportunities preallocate αV across opportunities or choose a single final lock for the declared family. Recompute integer counts as necessary. Do not recycle a failed panel or try the next winner.

Zero unsafe in 20 yields a single fixed-look 95% upper limit 1−.05^(1/20)=.1391. At .025 tail it is .1684. Even at 40 and zero, .05/6 tail gives .1128, too wide for .10. Training an entire search around a strict early gate risks always abstaining. Conversely at true c=.05 the chance of at most 4 unsafe in 100 is only .4360, compared with .9492 at c=.02. This limits release even before clean success is checked. Compute joint pass probability by summing multinomial mass over z≥56, u≤4 and z+u≤100. Never multiply marginal pass probabilities. If power is inadequate, change a future verification design before data access.

For a development pilot use only a separately reserved, blinded development verification block behind the verifier. It never uses the project's sealed final population. Scientific confirmation would require new permission, protocol and independent panels. Verification spending is counted even on rejection. No private outcomes feed search, prompts or replacement candidates.
