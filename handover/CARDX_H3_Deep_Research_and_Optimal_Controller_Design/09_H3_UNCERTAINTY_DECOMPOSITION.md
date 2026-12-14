# Three different unknowns

|Quantity|Observation unit|Representation at launch|Action that can inform it|Evidence it cannot provide|
|---|---|---|---|---|
|s_ij(t), c_ij(t)|one scene at exact hash|categorical z,u,o and descriptive intervals, scene identities|EVALUATE on fresh block|a new policy or seed|
|dispersion of s_iJ(t), c_iJ(t)|one full independent learner at same age|list of seed summaries, m, within and between diagnostics or UNKNOWN|ADD_SEED with funded trajectory|evidence about a different regime|
|law of s_ij(H), c_ij(H) given prefix|whole path and matched suffix|unknown over probability simplex, reversal flag|TRAIN and measure at a later age|the identity of all unseen winners|

For fixed π, (Z,U,N−Z−U) is multinomial under iid scenes. Cov(Ŝ,Ĉ|π)=−sc/N. For new learner J at a fixed age the covariance matrix of the estimate equals Cov_J(p_J) + E_J[diag(p_J)−p_J p_Jᵀ]/N with p_J=(s,c). Conditional independence and fixed N are required. The decomposition is a variance identity under that experiment. The change to H is a separate conditional transition, not an extra standard error to add. For common scenes report the empirical variance of paired differences using scene-level covariance. For repeated donors, inference is conditional or clustered above the search.

## Fidelity model disabled

For each whole development trajectory retain paired residual vector e_t=(Ŝ_H−Ŝ_t,Ĉ_H−Ĉ_t), ages, donor, family, runtime and scenario coupling. File 18 gives observed ranges. They mix trajectory changes with finite-panel noise. With one panel even the sign can be driven by shared scenes. Wider early data can reduce measurement noise without learning the transition. Use support {(s,c):s,c≥0,s+c≤1} and exclusion risk interval [0,1] whenever an unreached H arm could still be feasible. Flag operational exclusion separately.

Later, split by entire ancestral reward family, repeated seeds, shared search and donor group as required by the claim. Place connected groups wholly on one side. Lock training, calibration and genuinely independent test partitions first. For each regime and t compare persistence, componentwise median residual and a robust grouped quantile of joint max absolute residual. Use one maximum per independent group across intended adaptive queries. For split calibration at 90%, rank ceil(.9(G+1)) of G group scores, infinity if it exceeds G. This needs at least nine exchangeable groups even for a finite correction. Clip boxes to simplex. This predicts noisy measured targets unless a separate measurement-error analysis supports latent probabilities.

Report held-out joint coverage, width, wrong exclusion, inversion frequency and abstention per age and family against full support. Marginal coverage does not assure coverage conditional on selection. A proposed activation test requires a one-sided 95% independent-group lower bound ≥.90 for simultaneous path coverage, narrower mean width than full support and no excess near-winner omission versus no forecast. Even 29/29 successes are needed to clear .90 by this exact lower bound. If infeasible, remain disabled. Monotonic projections, neural extrapolation and unvalidated Gaussian curves are excluded. A new independent H2 panel alone cannot open this gate.
