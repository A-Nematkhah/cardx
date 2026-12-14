# H2 Learning-Curve Analysis

Generated: 2026-12-13T09:09:52.859253+03:30

## Scope
- Read-only retrospective using archived CARD-X curves.
- H1 quality screen (9 clean / ≤3 unsafe of 20; consecutive confirmation) is exploratory continuity only.
- Control and Treatment of the same reward are **not** distinct reward candidates.

## Regime contrast: isolated vs shared

Across Reward B Blocks 1–2 and Reward C, Shared Replay (F) always first-observed the exploratory quality target by 50k and confirmed by 100k. Isolated (O) first crossings were late or censored:

| Block | Isolated first / confirmed | Shared first / confirmed |
| --- | --- | --- |
| Reward B Block1 | 300000 / None | 50000 / 100000 |
| Reward B Block2 | 200000 / 250000 | 50000 / 100000 |
| Reward C | 250000 / 300000 | 50000 / 100000 |

Shared Replay therefore **changes early-curve informativeness**: early checkpoints under F are much more optimistic and less censored than under O for the same reward identity. A scheduler calibrated on shared curves is not transferable to isolated search (and vice versa) without re-calibration. Shared schedules that change who trains also change donor-reuse exposure; retrospective independent-curve replay cannot recover that effect.

## Early vs final performance

- Shared arms: early (50k) already near-final quality; further training mainly consolidates.
- Isolated Reward C: 50k weak (1 clean / 7 unsafe); 300k strong relative to its trajectory (12/3).
- Isolated Reward B Block2: 50k weak (1/5); confirmed only at 250k.
- Isolated Reward B Block1: meets screen at 300k once but without consecutive confirmation → censored confirm.

## Non-monotonicity, late bloomers, safety reversals

### Reward C isolated (late bloomer + non-monotonic)
- 100k: 5 clean / 3 unsafe (near screen on unsafe, short on clean).
- 150k: **worsens** to 2 clean / 6 unsafe (safety reversal vs 100k).
- 250k/300k: recovers and confirms.
- Irreversible elimination at 50k–150k would false-eliminate an eventual confirmer.

### Reward B Block2 isolated
- 150k: 10 clean / 4 unsafe (fails unsafe).
- 200k meets once; confirmation at 250k.
- Early SH prune at 50k/100k risks false elimination of a late confirmer.

### Shared Reward C discomfort observation
- At 300k: Treatment mean_discomfort_steps=1.3 vs Control 0.7 despite Treatment 20/20 clean and 0 unsafe versus Control 12/3. Primary H1 screen does not capture this secondary discomfort elevation.

## Learning-curve crossings (exploratory, matched pairs only)

Within each matched block, Treatment dominates Control on clean success and unsafe at nearly all checkpoints; crossings are not required to explain the H1 shared-benefit screen. Across rewards, ranking crossings are **not** scientifically poolable because seeds/panels/accounting differ.

## False early acceptance / elimination (qualitative)

- **False early acceptance risk (shared):** at 50k, F already meets the exploratory screen; if the true objective were final-horizon population performance, early lock without confirmation could over-accept relative to later fluctuation (Reward C F unsafe rises to 2 at 150k–250k before returning to 0).
- **False early elimination risk (isolated):** O trajectories that eventually confirm would be removed by aggressive early pruning.
- **Censoring:** Block1 Control confirmation censored; full-horizon still required for honesty.

## Implication for H2

Existing evidence supports that **early checkpoints are not reliable enough for irreversible elimination under isolated replay**, and that **shared replay compresses early curves**, so any progressive allocator must be regime-specific and, initially, pause-oriented rather than prune-oriented.
