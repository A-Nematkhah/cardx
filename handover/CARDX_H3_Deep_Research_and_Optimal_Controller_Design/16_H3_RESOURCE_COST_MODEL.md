# Resource model and authority

## Measured historical anchors

Sources D/CORRECTED_RESOURCE_RECONCILIATION.json, D/AUTHORIZATION_COMPLIANCE_REVIEW.md, D/INTERRUPTED_RUN_PROVENANCE.md, F/GRADIENT_UPDATE_RECONCILIATION.json, L/RESOURCE_OVERHEAD_CORRECTIONS.md (01) and recomputation A2/A5. All are conditional on this Windows host and prior code.

|Quantity|Observed or reconciled value|How to use it|
|---|---|---|
|Training|1,200,000 committed, 1,228,196 physical, difference 28,196|Attempted against original 1,208,000 exceeds by 20,196. Extension to 1,250,000 and rewriting 58 historical reservations were unauthorized. NONCOMPLIANT remains.|
|Failures|60 settlements, 48 complete, 3 identity, 2 reconstruction, 6 RAM, 1 interrupted|78,196 failed-subset train already included. Do not add waste twice.|
|Updates|4×299,900=1,199,600 committed, settlement counters 1,208,372, conservative attempted upper 1,227,796|1,149,600 complete settlements omit retained work. Interrupted 19,424 upper overlaps unknown.|
|Development|480 episodes, 34,093 steps|24 policy-only receipts. 984–2,047 steps per 20.|
|Reconstruction|1,281 attempted, 1,267 committed|Charge restored prefixes separately from fresh training.|
|Wall and CPU|25,722.17 s settlement wall sum, 23,497.64 s complete-settlement CPU|No authoritative total elapsed across processes. Last segment 1,050.12 s is not total time.|
|Memory|peak 6,425,628,672 bytes|Historical RAM failures still matter. Single bank cache per process needs remeasurement.|
|Disk, scheduler, full restore, relabel and switch|authoritative component totals unavailable|Zero placeholders and single persisted operation counters are not evidence of zero cost.|

A5 uses only complete settlements with exactly 50,000 train steps (21 rows). Median T=1,039.57 s, range 931.14–1,298.13. Evaluation median e=5.128 s per 20, range 3.70–7.49. Policy-only restore median .0513 s is a component of e, not a full SAC restoration. Rollout time total 124.49 s, evaluation receipt wall 126.79 s. These can be nested in settlement wall. Never add nested clocks. The ratio e/T≈.00493 motivates a capped test of more evaluation. A naive high path forecast 11T+15e+5e≈11,538 s (3.20 h), excluding additional startup, switch, closeout and failure effects. Five batches price a 100-case verification only approximately. These are predictions, not admission maxima or prospective savings.

## Accounting and prediction

Ledger vector per attempt includes physical train, committed training, attempted and committed gradient updates, development and verifier episodes/steps, reconstruction, failures as tagged subsets, replay samples/relabels, checkpoint operations and bytes, switches, restore, CPU, monotonic active wall, elapsed wall, peak tree RAM, peak storage, LLM requests and monetary charges. Record row counts, relabel cache hits/misses and donor load time. Sum non-overlapping work and CPU over process tree. Active wall is union of running intervals including orchestration and retries. Elapsed includes downtime from authorization-defined start to terminal receipt. RAM/disk are time maxima and free-space floors, not sums of peaks. Track pauses and new seeds as tagged activities. No conversion between resource ceilings.

Train predictors use comparable settled blocks by regime, cold/warm status and hardware, median of complete records fixed before a search. Add only incremental switch overhead not already timed. For missing component calibrations use the bundled observed price and report missing components. Evaluate by batch size and policy-only loading, then update only between approved studies. Estimate failure overhead separately by reporting no-fault and observed-waste scenarios, including 28,196/1.2M≈2.35% extra physical training historically. Compare predicted/actual, median absolute percentage error, upper-tail underprediction and budget refusals. Use fixed branch maxima for admission even when medians are cheap. If signatures change and no comparable quote exists, use F0 at design freeze or remain offline.

For resource component k report total ownership

    C_k(M) = C_setup,k + C_calibration,k + C_donor,k + Σ_{g=1}^M C_search,g,k

for additive components, with shared costs charged once on the correct scope. Include all candidate generation, screening, rejected and failed attempts, verification, persistence, reconstruction and scheduler work. Separate common reference-only research purchases from deployable search, but report both totals. Historical donor acquisition in h2/source.py and master ledger is 300k train, 15,883 development, about 5,775.746 s for the successful attempt. A prior 30k RQ-2 interruption belongs in full provenance economics if part of building that bank. Missing donor costs stay unknown. Report marginal, standalone and reused scenarios M=1,3,10 with no claim of actual amortization. If identical donor already fixed it cancels in a marginal training-vs-evaluation choice. A standalone comparison with isolated training must include it. If Δ>0 seconds saved per eligible search, strict break-even requires M>(extra setup+donor+calibration)/Δ, including incremental failed work. Δ≤0 has no finite break-even.

## Immutable admission

Researcher owns approval and pins its digest out of band. Supervisor verifies that approved identity, protocol, version and unused experiment. A self-computed digest alone is not a signature. H3 receives opaque quotes. Resource manager checks ceiling, remaining physical liabilities and disjoint verification subledger, CPU, disk, wall, steps, update limits and one-worker lease before each grant, then validates again under the single writer before calling BudgetJournal.reserve. Avoid nested reservations. Existing journal buckets are train_probe, development and reconstruction. Reserve V as a protected subset of development for a pilot and track verifier and screen separately. No final held-out alias. Hard guards stop prospective spending before the next unit. If monitoring cannot enforce a bound, deny admission.

Journal settlements and conservative outstanding amounts dominate scheduler summaries. A child receipt releases only proven unused liability. Never modify earlier reservation rows, regenerate the seal in the policy, count spare eval as train, or extend an active run. A new approved experiment gets a new identity and ledger. On exhausted resources terminate and report all costs. The numbers in 22 are proposals with no invented signature.
