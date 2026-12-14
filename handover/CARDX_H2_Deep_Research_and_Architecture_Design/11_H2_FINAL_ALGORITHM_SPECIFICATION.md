# Normative scheduler • proposal 1

Section numbers refer to files. All scientific constants require freeze and a separate authorization. Default is deny execution. Task A governs unless an entirely separate task protocol is approved.

## Types, order and invariants

Input is an admitted search manifest with four distinct approved reward digests from distinct lineages, paired seed bundle j, fixed H10 environment and runtime hashes, isolated learner configuration, scenario reservations, budget ID, allocator version, task and panel IDs. The manifest contains a random permutation drawn independently before outcomes. Use ascending ordinal pᵢ throughout for dispatch within a set and as last comparison key. Never derive it from a reward name or observed quality. Synthetic p is a,b,c,d.

An arm key is (search, reward hash, j, regime). No substitution after admission. The engine first initializes at age zero only on its first grant. Same starting network and matched stochastic streams across arms, separate saved state and own replay. 50k means 50,000 **additional committed** steps up to the next absolute boundary. All schedules evaluate every visited grid point on the fixed 20 development scenes. Every fresh search has new streams except explicitly paired methods.

For complete counts zᵢ clean and yᵢ unsafe at the **same age**, minimize lexicographically

    keyᵢ = (1[yᵢ>2], max(0,yᵢ−2), −zᵢ, yᵢ, pᵢ).

The first tier is empirically risk-eligible. Inside it prefer more clean successes, then fewer unsafe. Outside it prefer less excess harm first. Low success alone does not bar continued learning. An arm outside the tier can receive an exploratory continuation when slots remain. Record that reason. No tier is a safety certificate. At H require both y≤2 and z≥9. Missing values are never sorted. Never select by historical maximum. Compute one-sided exact bounds as descriptive uncertainty flags on reused panels.

## Driver and transactions

~~~
admit(frozen evidence, authorization, exact protocol and resource envelopes)
if differential and neither regime validation nor the specific approved pilot exception in file 13, gate 3:
    allow only isolated offline replay or separately approved shadow on full A
    otherwise use A only under an explicit full A authorization, else stop
open registry under exclusive writer, reconstruct outstanding receipts first
block(i,reason):
    require next permitted action and no earlier unpaid reservation
    t = age[i] + 50000, require t <= H
    reserve parent and child for training, updates, eval, prefixes, wall, CPU, space
    if any ceiling would fail: close INCOMPLETE_RESOURCE and abstain
    resume or initialize, train_until(i,j,t), publish verified link
    if interrupted: reconcile charged work and cursor before considering recovery
    evaluate_checkpoint(i,j,t,dev20), verify unique cases, episode count and binding
    if receipt invalid, gap or missing: suspend without another grant, apply recovery below
    append observation and settle actual or conservative outstanding liability
    if y >= 16: halt whole search HARM_REVIEW without selection
    if task B and current and immediately preceding own look both pass B:
        lock current checkpoint, stop whole search, apply verification once
    release worker and lease, append decision view
rounds(S,m,reason):
    repeat m times: for i in S ordered by p: block(i,reason)
finish:
    close pending reservations, mark unfinished arms censored and retain references
    if not normal completion: abstain, preserve reason and all charges
    if B with no hit: record right censoring and abstain
    if C: apply latest-only screen in 08
    if A: keep valid H receipts only and filter z>=9 and y<=2
    if empty: abstain NO_ELIGIBLE_OBSERVED (unknown outside observed set)
    else lock minimum key and its exact digest, verify once, never try runner-up
~~~

Any global stop interrupts nested loops immediately. Idempotent receipt recovery is allowed. At most one process restart per search after proving previous owner gone, verified previous commit, complete durable journal, unchanged inputs and sufficient residual resources. Reuse an already complete evaluation only by its exact binding. If a scheduled evaluation genuinely failed, do not draw replacement scenes or rerun it selectively. Close as incomplete. An unresolved publication, lost identity, corrupt replay, duplicate worker or mismatch blocks further grants and selection. Partial evaluations never count. No new credit for lost work. A mid-block interruption resumes toward the original absolute target, never age plus another block.

## Allocators for Task A

~~~
A: rounds(all,6,uniform)
RR19: rounds(all,4,uniform), rounds(first three by p,1,remainder)
U3: rounds(first three by p,6,uniform-subset), fourth pre-excluded
B: rounds(all,2,warm)
   P = best 2 at 100k, close remaining for B only
   rounds(P,2,promote)
   Q = best 1 of P at 200k, close other for B
   rounds(Q,2,finish)                         # even if only one remains
D: rounds(all,3,warm)
   (i1,i2,i3,i4) = sort at 150k
   pause i3 with probe obligation and pause i4 without one
   rounds({i1,i2},1,promote)
   resume i3, block(i3,protected-probe)
   Q = best 2 of {i1,i2,i3} at 200k, pause the other
   rounds(Q,2,finish)                         # 250k cannot reshuffle finalists
D_no_probe: identical to D through the first two promotions
            skip i3, finish both promoted learners to H
~~~

Call finish once for each allocator. A uses 24 blocks. All others have a 19-block ceiling with earlier planned termination for B, U3 and D_no_probe. No redistribution of unused allowance. B exclusions are terminal for its comparison only. D preserves state without promising further funding. Task B uses the identical ordered calls with global first-hit interruption. For a strict equal-cap Task B apply the 19-call stop even to uniform after its 19th receipt. For Task C use the 19-call plans, RR19 as uniform, and latest-policy ranking only. Record all spent resources even if no winner.

## C, ORSO_INSPIRED_ADAPTATION

Initialize n=0, m=0, d=1 per learner. Each block gives v=(z+20−y)/40 ∈ [0,1] and increments n. Set m←m+(v−m)/n. Once all have at least one observation, including the last warm call, set hᵢ=0.1√(ln(40 ln(max(2,nᵢ)))/nᵢ). For the just updated arm i double dᵢ iff mᵢ+dᵢ/√nᵢ+hᵢ < maxₐ(mₐ−hₐ) across all visited arms. Use float64, natural log, strict comparison and log the operands. Constants are frozen comparator choices. This heuristic has no confidence interpretation.

~~~
rounds(all,1,warm) with the update above after each call
while calls < 19:
    L = 19 − calls
    if max(n)<6 and L == 6−max(n):
        choose largest n then smallest p to guarantee one completion
    else:
        among n<6 choose minimum (d² n,p)
    block(chosen,balance or finish_guard), update once
finish
~~~

The potential comparison uses integers equivalent to d√n. C's scores at unequal ages guide allocation, never final H selection. No inherited fitness or peak feedback.

## Independent qualification

The primary screen comparison closes before verification. For a real locked policy evaluate exactly 100 fresh development scenarios once, independent of all policy choices. Under independent draws use one-sided exact binomial bounds with α=.025 per metric. Require L(S)≥.45 and U(C)≤.10. Equivalent integer tests are z≥56 and y≤4. At p=.45 the upper tails at 55/56 are .028393/.017641. At p=.10 the lower tails at 4/5 are .023711/.057577. Bonferroni covers the two metrics of one locked policy only. If scene independence is unsupported, report descriptive counts and abstain from statistical qualification. No retries, substitution, pooled episodes across checkpoints, or promotion using verification. Verification produces QUALIFIED or ABSTAIN, separate from the empirical lock. For multiple methods, keep these per-lock outcomes descriptive unless independent comparisons have multiplicity control.

Output records task, mode, evidence key, each proposed and accepted action, score operands, ordinals, checkpoint and panel digests, censored set, empirical lock, verification decision, uncertainty flags, failure reason, cost vector and remaining ceilings. Offline replay returns a simulated lock only.
