# Work Package A — Standalone exact-continuation qualification (DRAFT)

**Status: DRAFT — NOT AUTHORIZED. Requires separate explicit user authorization.**

## Objective

Qualify ordinary production standalone SAC + `event_aware_v1` /
`fixed_task_v0__progress_clip025_v0` for **exact** cross-process continuation.
This is the gate relevant to RQ-2 (ordinary SAC only).

## Protocol

Identical config, init, seed, effective SAC hyperparameters:

| Arm | Procedure |
| --- | --- |
| A1 | Continuous train 0 → 128 |
| A2 | Train 0 → 112 → publish checkpoint → **process exit** → restore in **new process** → continue to 128 |

Require exact equality of: actor; critics + targets; optimizer + entropy; online replay + cursor; simulator state; Python/NumPy/Torch RNG; gradient update counts; recorded factual transitions; reward identity and values.

Also verify: ordinary checkpoint publish/recover on production path; factual terminal observations in eval fixtures; EpisodeCleanSuccess includes all unsafe events (synthetic/offline OK); **actual** child-process accounting (do not infer reconstruction from training-step deltas).

If exact continuation fails: **stop and report the discrepancy.**

## Proposed ceilings (not spendable until authorized)

| Bucket | Ceiling |
| --- | ---: |
| train/probe | 256 |
| reconstruction | 128 |
| development | 0 |
| wall minutes | 15 |
| device | CPU |
| LLM / $ | 0 / 0 |

Count all attempted and failed interactions. No automatic increase.
