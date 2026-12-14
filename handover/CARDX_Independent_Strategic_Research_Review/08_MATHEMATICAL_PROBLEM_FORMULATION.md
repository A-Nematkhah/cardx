# A finite-budget decision with a priced source of experience

## Specify the output before counting savings

Let x be a navigation task and fixed distribution of starts. A generation seed and prompt produce a batch R of executable programs rᵢ with ancestry ℓ(i). A learner A with training randomness z, source archive D(d,u) produced by seed u after d physical training steps, and reuse rule g yields πᵢ(z,h,g,D) at committed fidelity h. Training histories include interruptions and optimizer state. A separate scene w gives binary clean Y and unsafe V with YV=0. Track timeout separately. For a fixed policy write s(π)=E_w Y and c(π)=E_w V.

There are three estimands.

1. **Reward learnability.** Sᵢ(H)=E_z s(πᵢ(z,H,own,∅)), Cᵢ(H) analogous. A reference feasible set requires S≥s₀, C≤ε. A near-best reward has feasible simple regret max_F S−Sᵢ≤δ. If F is empty the correct response is abstention. Average risk can hide bad seeds. Also report the probability a new seed violates ε.
2. **Transfer.** Compare g and own on the same reward, integrating over new donors only when they were actually sampled. Report fixed-bank and random-bank results separately. An unconditional training benefit cannot be inferred by averaging over scenes.
3. **Primary pipeline outcome.** A procedure P sees only past development observations, incurs a cost vector and returns a locked (reward, policy, training recipe) or ⊥. Estimate the probability of returning an independently confirmed feasible policy by deadline B, and cost including failed searches. A cheap successful policy is a legitimate output. Calling its reward superior for fresh training requires estimand 1.

Use 3 as the end goal and 2 as the mechanism experiment. For a predefined policy quality target define a restricted loss L_B=T if independent verification succeeds by B, otherwise B, with T including verification. Also report actual spend, abstentions, unsafe returns and success probability. This penalty prevents immediate abstention from winning on cost. Use the same deadline for all methods in a comparison. Report both E[L_B] and E[actual cost]. Conditional mean cost among successes alone is biased. If a method returns a policy, bound unsafe risk before crediting success. No averaging of safety into speed.

Provisional gates, subject to approval before observing new outcomes, are ε=.10 absolute, s₀=.45, at most .05 absolute loss in clean success relative to the reference and at least .20 reduction in primary restricted wall loss. The historical .45 floor is a feasibility floor, too low for a deployment claim. Specify an application floor with the researcher before confirmation. Account separately for the probability of producing a qualified policy (proposed noninferiority margin .05). Do not code ⊥ as safe success.

## Minimal decision model

Treat acquisition as a finite menu d∈{0,100k,300k} and per-recipient training cap h∈{100k,300k}. No claim that intermediate values are suboptimal. Use d=0 with independent training. A common protected reward and fixed generator provide a finite panel. Reuse fractions are frozen for each comparison. Estimate the response surface only at observed cells. One cannot price a prefix from a policy trained on the full bank. Acquire the chronological prefix and restrict the sampler to it.

For a **fixed** workload m and method j, write Dⱼ for one-off source, Kⱼ calibration and Rⱼₖ for realized incremental cost including failures. Against scratch baseline 0, net benefit is

    Gⱼ(m) = Σₖ₌₁ᵐ (R₀ₖ − Rⱼₖ) − (Dⱼ − D₀) − (Kⱼ − K₀).
    Break even if Gⱼ(m) > 0.
    To save fraction η require Cⱼ ≤ (1−η) C₀.

For equal expected increments b,r and a dedicated donor, m > (D+ΔK)/(b−r) requires b>r for positive extra fixed expense. For a first-feasible search replace each term by I{k reached under j}Rⱼₖ and evaluate the joint path. Counts and cost may be dependent. Post hoc division by a large hypothetical m is invalid. If only one of multiple challenges needs a solution, stop billing at the actual decision, charge all sunk acquisition, and allow all competitors to retain an eligible donor policy.

**Proposed decision rule.** Before a new batch, use independent calibration blocks to form paired differences in acquisition and per-recipient loss, clean rates and qualification yield. For each menu option calculate a simultaneous upper confidence bound for Cⱼ−.8C₀ at the declared m, with a matching lower bound for clean and yield differences. Select the least projected restricted cost among admissible options only if the upper bound is negative and quality gates hold. Otherwise use scratch or declare insufficient calibration. Separate fixed-look independent certification of the returned policy remains essential. For very few blocks use the menu as a prespecified experimental contrast only. Do not train a meta-model. A prospective test must count how often the rule resorts to scratch.

A simple distribution-free diagnostic for independent bounded block differences Z=(Lⱼ−.8L₀)/B in [−.8,1] is U=mean(Z)+1.8√(log(J/α)/(2n)), for J predeclared comparisons. This follows from the one-sided bounded-mean inequality and a union bound. At n=8, J=3, α=.05 the penalty is about .91. It is often useless here. Do not choose an optimistic prior to unlock a controller. Freeze a single contrast instead, estimate effects and show uncertainty. A break-even curve with wide bands is a possible result.

**Additional lower bound on identifiable savings.** If the baseline can stop after its first feasible policy and source cost alone exceeds .8 times that baseline cost, no nonnegative downstream cost meets a 20% saving on that path. This makes source truncation testable even if full replay is excellent. Two worlds can share all outcomes through h and swap the safe winner after h. Any deterministic elimination at h fails in one world. Without a drift assumption or prospective calibration, current confidence intervals offer no remedy.

## Measurement model

Keep (physical train/probe, development, independent verification, reconstruction, attempted/completed SAC updates, active wall, elapsed wall, process-tree CPU, peak RSS/VRAM, peak and retained disk, requests, input/output tokens, money). Sum additive quantities by disjoint stage over donor, calibration, validation, recipients, failures, retries, relabeling, training, checkpoints, restore, orchestration, evaluation and model calls. Peak memory is a time maximum. Do not add gradient or I/O time twice when measured inside a wall interval. Count failed external calls and queue latency. Unknown energy stays unknown unless metered. Report same-host end-to-end wall as primary under a fixed scheduling convention, active wall for diagnosis and physical interactions as a separate sample metric.

Constrained identification describes estimand 1. Multi-fidelity designs help only with bias control. Sequential design describes the optional train/evaluate/seed choice. Bayesian decision analysis could price information but needs a validated prior. A POMDP adds unidentifiable transition laws here. Reward-conditioned transfer changes the policy class. The small finite menu exposes each assumption without requiring a controller.
