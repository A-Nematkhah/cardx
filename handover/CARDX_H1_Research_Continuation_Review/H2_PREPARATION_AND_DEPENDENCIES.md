# H2 Preparation and Dependencies

**Status:** preparation notes only. H2 implementation and execution are **not authorized**.  
Master Plan reference: `MASTER_IMPLEMENTATION_PLAN.md` §9 Phase 4 (Hypothesis H2). Treat v1.2 as **non-final** while the independent strategic review is open.

## H2 hypothesis (plan text)

Same-learner checkpoint scheduling reduces total cost versus full independent training while maintaining eligible-candidate recall and low constrained regret. Falsifier: frequent late-bloomer elimination or no net benefit including evaluation/restore costs. No cheap A2C proxy; `train_until` changes only the boundary on the same SAC instance.

## Reusable H1 learning curves

Already collected complete 50k–300k curves (clean / unsafe / related metrics) for:

| Lineage | Paths |
| --- | --- |
| Reward A scout | `handover/phase_rq2_300k_fresh/` |
| Reward B unpaired scout | `handover/phase_rq3_300k/` |
| H1 Block 1 control/treatment | `handover/phase_h1_execution_v1/` + closure corrections |
| H1 Block 2 control/treatment | `handover/phase_h1_execution_v2/H1_BLOCK2_LEARNING_CURVES.csv` |

**Reuse rules:**

- Offline schedule *simulation* on these fixed curves is only a replay test under fixed trajectories — **not** evidence for live shared-replay dynamics.
- Block 1 vs Block 2 timing qualities differ; prefer Block 2 measured profiler costs for calibration cost models.
- Shared-experience curves must **not** be mixed into a calibration set intended for independent-replay schedulers without a separate regime label.
- Panel reuse and single-donor structure limit out-of-family fidelity claims.

Minimum useful offline calibration panel from existing assets: A, B-unpaired, H1-B independent ×2 seeds, H1-B shared ×2 seeds — still **exploratory** and family-narrow.

## Requirements for progressive SAC training

1. Persistent candidate state: policy, optimizer, replay (or declared isolation), RNG, cursor step, cost ledger.
2. Exact pause/resume on the **post-hardening** continuation contract (exact from last durable state; accounted loss on hard kill).
3. Identical SAC hyperparameters across scheduler arms; only allocation differs.
4. First scheduler comparison on **isolated replay**; only later optionally repeat with a frozen qualified reuse policy.
5. Fair cost ledger: train, eval, restore/reconstruction, failed segments, scheduler overhead.
6. Fresh authorization binding (runtime hashes); no silent reuse of H1 receipts.

## Early-fidelity calibration requirements

From plan §9:

- Collect complete curves for a prespecified calibration subset to horizon H.
- Validate forecast coverage on held-out **entire lineages**, not randomly split curve points.
- If coverage is poor, prefer pause / protected probes over confident pruning.
- Candidate checkpoint grid must be justified by measured onset of learning (example 10k/25k/50k/100k only if informative under CrowdNav H10).

H1 evidence already shows large early gaps (shared often passes at 50–100k while independent may pass only at 200–300k). That is informative for calibration **and** a warning that early ranks can be regime-dependent under sharing.

## Late-bloomer elimination risks

- Block 1 independent first hit only at 300k with no consecutive confirm → a Successive-Halving rule that culls at 100k would have eliminated a eventually-feasible control under the historical screen.
- Reward A itself improves substantially from 100k (4 clean / 8 unsafe) to 300k (13/3) on its scout curve — early fidelity can be anti-conservative for safety.
- Mitigation required before irreversible prune: reserved exploration/probe budget (plan suggests 10–20% of search resources, calibrated before use); pause rather than permanent eliminate until calibration supports it; define evidence for irreversible pruning explicitly.

## Required comparator set

Before claiming H2 benefit:

1. **Uniform** allocation to H (or equal per-candidate budget).
2. **Successive Halving** (document exact rungs / η; label inspired vs exact if upstream differs).
3. Optional ORSO-inspired block allocation — only after upstream audit of pinned code / pseudocode and deviation register.
4. Same fixed reward pool, matched seeds, no LLM mutation, no new sharing changes during the scheduler comparison itself.

Metrics: paired rank correlation, safe-top-k recall, feasible-set recall, false-elimination register, constrained regret, no-selection rate, realized all-in cost including eval/restore.

## Dependencies on corrected checkpoint and resource-accounting infrastructure

H2 is **blocked** on engineering for any live prospective comparison until:

| Dependency | Current status |
| --- | --- |
| Serial exact continuation from durable checkpoint | Qualified bounded (final eng qual) |
| Hard-kill recovery with accounted work loss | Qualified bounded |
| Prospective resource accounting / dual ceilings | Verified bounded serial H1 |
| Authorization / runtime hash binding | Present post-`248154d` |
| Historical incomplete accounting | Still PARTIAL — do not hide in H2 ledgers |
| OS reboot unattended resume | NOT_VERIFIED — avoid as H2 assumption |
| Shared-replay dynamics under scheduler | Not calibrated; keep first H2 comparison isolated |
| Strategic architecture review | Open — may reorder or replace H2 relative to transfer/economics work |

## What not to build yet

- No scheduler controller implementation.
- No new multi-fidelity infrastructure beyond existing checkpoint/eval hooks.
- No speculative Master Plan v2 modules.
- No irreversible pruning policy in production code paths.

## Preparation actions that remain offline-legal

1. Inventory and label existing curves by regime (independent vs shared; reward id; seed; panel).
2. Draft `FIDELITY_CALIBRATION` analysis plan using only archived evaluations.
3. Pin upstream SH/ORSO/EvoNav references via `cardx_upstream` when authorization for Phase-4 design audit is granted.
4. Keep H2 proposal text versioned separately from any strategic v2.0 rewrite.
