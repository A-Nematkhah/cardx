# Laptop resource model

## Measured inputs and exclusions

X5–X11. Single-thread CPU. Fresh A 5,775.75 s / 300k, B 6,126.34 s. Block 2 after-evaluation profiles 6,126.40 and 7,192.14 s (49.0 and 41.7 training steps per active second including evaluation), CPU 6,109.60 and 7,136.55 s. Per 20-start look roughly 4–11 s. Profiled treatment checkpoints cost about 156 s total in its settlement. Donor load receipt 4.12 s for 300k, 0.022 s for 500 spot relabels. The latter is not total relabel cost. One completed treatment process peak 2,434,531,328 bytes, previous small paired audit around 4.15 GB. Summed current logical file sizes per H1 directory about .389 GiB control and 1.464 GiB treatment. Retained bytes understate temporary writes.

The later C profiles give 5,573.53 / 5,801.89 s at 300k. These faster single-block observations do not guarantee prospective throughput. The engineering package reports an earlier low-memory warning and a later 37.87 GiB free disk snapshot. It does not certify capacity today. Active serial CPU only on the stated i7 laptop. No assumption of usable 4 GB GPU acceleration. VRAM workload planned zero, historical GPU peak unmeasured. Use 6 GiB RSS warning, 8 hard, ≥2 available and 10 GiB untouched disk reserve. No deletion of evidence to fit a study.

## Projections, not entitlements

Planning model 1.7–2.0 h per 300k plus guard, extra assessments and 15–30% margin for hardening, slower I/O or recovery. CPU hours nearly active wall under one thread, excluding external waits. 4–6 ms per additional evaluation step as conservative planning, even though several logs are faster. Use total profiled rates for standard looks, then add only extra assessments. Record all rework even if hard limits prohibit completion. Ranges are not confidence intervals. Disk below includes planning headroom for artifacts, add the free reserve. Recheck before each block. K=thousand. Development maxima use 200 steps/episode.

|Study|Fresh train / committed SAC updates|Eval episodes / max steps|Donor and calibration inside train|CPU h / active wall h|RSS GiB / disk GiB|
|---|---|---|---|---|---|
|L0–1|0 / 0|0 / 0|Audit only|≤1 / ≤1|<2 / <1|
|L2|900k / 899,700|540 / 108k|0 new, historical A reused|5.6–7.5 / 5.8–7.5|2.5–6 / 6|
|L3|6M / 5,998,000|4,200 / 840k|600k, two sources. Treat whole study as calibration if used to choose d.|38–52 / 39–53|2.5–6 / 28–36|
|Equal-size and transfer controls|2.4M / 2,399,200|1,760 / 352k|Reuse matched L3 banks|15–21 / 16–22|2.5–6 / 14–18|
|L4 upper training plan|10.2M / 10,196,400|6,720 / 1.344M|1.2M for three short and three full sources, 900k Native included|64–89 / 66–92|2.5–6 / 42–60|
|L5 one locked pair|0 / 0|400 / 80k|0|.08–.25 / .1–.3|2–5 / 1|
|D2 complete curves|2.4M / 2,399,200|1,760 / 352k|All calibration, no donor|14–18 / 15–20|2–5 / 6–10|
|D7 conditional pilot|1.5M / 1,499,500 at UTD 1|1,500 / 300k|No separate donor|10–18 / 11–20|3–7 / 8–12|

L4 counts three batches, each with nine recipient runs (three methods × three), two sources (100k and 300k) and one Native job. D1 recipients may stop sooner. 120 standard episodes budgeted per job even for short sources, plus 200 for each of four outputs/batch. D7 uses 600 standard episodes plus 3 weights × 3 methods × 100. If extra gradients are necessary, reprice before approval. Default planning add up to 2k physical rework and 2k reconstruction per training job, plus attempted-update cap 302k per full job or 102k per short one. No budget rollover. Additional tuning, eligibility fixtures or failed generations beyond stated margins need explicit ceilings before launch. Measured host cost cannot be extrapolated to a GPU cluster or vice versa.

## Stop-gated portfolios

1. **Minimal conditional thesis path.** L2 then one new source with two new recipients, O/P/F in one seed block each (2.1M, 2,099,300 updates, ≤288k eval steps including source). Combined 3M, 2,999,000 updates, ≤396k eval steps, approximately 19–26 CPU and 20–27 active hours, 16–20 GiB plus reserve. Narrow paired case study with a reused historical source and one new source. No controller, population or automated search victory. A failed L2 may end this path after 900k.
2. **Balanced thesis and journal investigation.** L2 + L3 + mechanism controls + L4 + one L5 pair only if earned. 19.5M train, 19,493,300 updates, ≤2.724M evaluation, 1.8M fresh source train included. About 123–170 CPU and 127–175 serial hours, ~91–121 GiB planned plus reserve. This is a staged upper study, not a launch recommendation. L2 + L3 alone is 6.9M and roughly 45–61 h. Pause there if effects disappear. External storage or verified archival capacity is a real dependency. Three search replicates do not power a general journal claim.
3. **Expanded only with evidence and resources.** Add six fresh L4-style batches (20.4M) for nine search blocks and three separate 900k-equivalent serial population comparisons (2.7M, at most nine full learner equivalents). Total 42.6M train, approximately 42.59M updates under UTD 1, ≤5.748M evaluation allowing 120 standard episodes per extra full learner and 200 per extra population output. Allow about 275–380 CPU and 280–390 active hours, 200–280 GiB plus reserve. Price multiple population updates separately and reduce their interactions to fit the same time. Nine pairs address one optimistic cost-power example only. Prioritize a reactive or density stress condition over additional same-panel repeats if the claim is navigation transfer.

No new LLM requests are required for L2. For L4 propose at most three initial batch requests plus one replacement per batch, 6 requests total if batches are cached across alternatives, ≤8k input and ≤4k output tokens each. Thus ≤48k input and ≤24k output, no assumed provider, price or permission. Charge stand-alone counterfactual costs per method and separately report actual shared invoices. Fail closed without a provider, explicit price limit and authorization. A mock panel can support a transfer study only. Expanded six batches add up to 12 requests under the same plan. Energy is unmeasured. Include paid latency and human pauses in elapsed-time logs.
