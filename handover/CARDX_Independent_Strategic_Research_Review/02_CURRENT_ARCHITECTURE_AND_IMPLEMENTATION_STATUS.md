# What the current runtime implements

## Identity and provenance · G1, X6–X11

Reviewed branch refactor/cardx-post-h1-engineering-hardening at 248154d3f0012b5a62a45b4388773f12a803a8af with 74 short-status entries before review. Live state still names feature/vanilla-reward-discovery and dab22545… (Phase 1). Those fields cannot identify the executed Block 2 tree. Both v2 run.json records give runtime 27d3fa6e… and config d3e0527a…, while the freeze binds configuration file digest 48d61e36… and runner 181766eb…. Do not equate file, canonical configuration and Git hashes. History 0b82f88 → 741c38d → 1681d91 → cfe9603 → 248154d covers report, snapshot and hardening. The later code was not replayed for historical timing.

The initial state and NEXT_ACTION agreed on WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY. The 13 December live state and NEXT_ACTION now agree on WAIT_AT_REWARD_C_SCIENTIFIC_REVIEW_BOUNDARY. The separate engineering report requests review at WAIT_AT_FINAL_ENGINEERING_QUALIFICATION_REVIEW. Both prohibit proceeding automatically. Older flags for RQ-2, H1 and remaining allowances are historical. The engineering freeze is not confirmatory. The master ledger ends with Block 1 reconciliation, so use arm receipts as well. The Block 2 ZIP summary differs from the disk summary, which points to H1_BLOCK2_SCIENTIFIC_REPORT_FA.md. I compared common files bytewise. Only H1_BLOCK2_REPORT_FA.md differed among same-name files checked. Raw evaluations take precedence.

## Two paths, one possible future join

    discovery.generate → validate → train_and_evaluate → feedback → selection
    approved scout/H1 → immutable A archive → B relabel → SAC → development rows

The Vanilla driver has a generation/feedback loop (I1). A provider interface or past JRAS request does not verify a paid CARD-X run. H1 uses fixed reference programs. It does not show that an LLM proposed a better reward, that feedback improved it or that a reward chosen with shared data trains well from scratch.

**I2–I4.** A generic circle-crossing default lists 20 humans. The adapter explicitly sets and checks 10. ORCA pedestrians, zero count range, robot invisible to them, 0.25 s integration, padded flat observation, two scaled and clipped holonomic command coordinates. This is a limited crowd interaction model. Outstanding risks include reactive pedestrians, sensing noise, clearance between sampled endpoints and density shift.

The vendor computes reward before robot motion with timeout ahead of collision ahead of goal. Native info is consequently priority-filtered. The wrapper also checks observed geometry after the step. Unsafe accumulates collision OR overlap over the episode. Clean requires native success and no such flag. A native timeout concurrent with unreported contact is not guaranteed observable. Pure time-limit truncation bootstraps. A reported collision or success combined with a timeout remains terminal. A geometric event can penalize without changing the environment's done flag. Never reconstruct native collision from endpoint overlap alone.

A and B use −20 on unsafe, +10 on protected success, otherwise twice clipped progress (±0.25 m before scaling). B also subtracts 0.25 × clip((0.25−clearance)/0.25,0,1) on unprotected steps. The shared backbone makes A→B a particularly local transfer. Fixed penalties are incentives, not a safety guarantee.

**I5–I6.** CPU SB3 2.9.0, single env/thread, MLP 256×256, lr .0003, γ .99, τ .005, entropy auto, one update per step after 100, replay capacity 1M, batch 256. At ratio .5 the intended normal split is 128+128 sampled with replacement. Donor count is not unique visits. At ratio zero the ordinary replay path is used. Relabeling requires recorded factual event fields, actions and observations. A reward requiring missing history, changing termination, data-dependent dynamics or a different observation contract is ineligible. A pure-truncation mask is removed from effective dones. Identical init hashes within pairs do not imply identical random draws downstream. The SB3 integration and bounded donor perturbation support that donor data can affect learning, not attribution to particular historical rows.

|Capability|Practical boundary|
|---|---|
|H1 bank, cache, checkpoints, receipts|Originally bound to A→B. The changed workspace also supports the observed A→C execution. New reward, bank slice or ratio needs independent binding and tests.|
|H2|Checkpoints and limited restart exist. No validated promotion or extrapolation rule.|
|H3|No verified joint controller trial. A fixed checkpoint loop cannot identify its effect.|
|H4|Protected components exist. No qualified LLM module library or optimizer.|
|H5|Vanilla feedback is available. No validated causal continue/refine decision.|

The initial post-H1 package reports 94 passes and 15 failures initially, then 119 passing tests, 60 removals, four final bundles, donor reconstruction and a gradient intervention. The subsequent decision records 127 passes, 5,616 maintenance steps inclusive and 2,042 SAC updates. I did not repeat either suite or rebuild checkpoints. Fresh-interpreter agreement was demonstrated on a 20-step, 12-update fixture with an eight-row synthetic donor. Hard stops incurred lost work, reboot remains unverified. Admission is conditional on attended serial use, adequate resources, fresh identities, accounted grants and manual inspection after restart. New journal overhead breaks historical timing comparability. No case for another unrestricted cleanup campaign.

## Live update · X13–X15

Same HEAD, additional uncommitted changes including event_reward.py, scout.py and H1 runner. The effective source is not fully represented by HEAD. The old research continuation and offline C status still say NOT_AUTHORIZED. The newer active_h1_execution block, per-arm receipts, raw evaluations and completed transfer report establish historical execution, not forward permission. The master ledger tail alone misses these records. C uses a quadratic clearance penalty and a far-from-goal low-speed term (event_reward.py:172–204,238–249). Approval of this two-arm path would not cover prefix P. The 127-test report predates these changes.
