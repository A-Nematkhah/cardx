# RQ-2 Scientific Protocol Proposal — 300k Exploratory Reference

Generated: 2026-12-09T10:10:30.373317+03:30

**Status: PROPOSAL ONLY — NOT AUTHORIZED. Do not execute.**

## Scientific protocol revision

User determination: 100k steps are insufficient for meaningful reward assessment in the current environment.
Replace prior RQ-2 50k scout with a **300,000**-interaction exploratory reference run.
Short horizons remain useful for learning-dynamics observation but must **not** be used as uncalibrated hard reward-elimination criteria.

## Design

| Item | Value |
| --- | --- |
| Reward | One balanced reference: `fixed_task_v0__progress_clip025_v0` |
| Seed | One fresh independent training seed |
| Algorithm | Ordinary SAC (frozen hyperparameters) |
| Training interactions | 300,000 |
| Shared Replay | No |
| Actor/Critic transfer | No |
| LLM | No |
| Eval checkpoints | 50k, 100k, 150k, 200k, 250k, 300k |
| Dev episodes / checkpoint | 20 |
| Early stop on poor intermediate | **Forbidden** |
| Assume convergence at 300k | **Forbidden** |
| Exact continuation | Required |
| Policy-only evaluation | Preserve |

## Proposed ceilings (NOT AUTHORIZED)

| Bucket | Ceiling |
| --- | ---: |
| Training/probe | 300,000 |
| Development episodes | 120 |
| Development interactions | 24,000 |
| Reconstruction | 2,000 |
| Active wall minutes | 240 |
| Device | CPU only |
| External LLM | 0 |
| Financial | 0 |
| Calibration / final held-out | prohibited |

## Realistic resource estimate (engineering, not authorization)

Derived from RQ-1 scratch scaling and Phase 2A wall experience:

| Resource | Estimate |
| --- | --- |
| Transition archive + run scratch | ~16.4 GiB |
| Six production checkpoints (model/replay/state) | ~0.5 GiB |
| Safe publish reserve | ≥ 2 GiB |
| **Recommended free disk at launch** | ≥ **24 GiB** |
| Peak RSS (process) | expect 2–4 GiB; hard stop should remain ≥ 8 GiB |
| Wall time | often ~90–180 min for 300k CPU SAC; **ceiling 240 min** provides margin for eval/checkpoints |
| RAM available at launch | ≥ 2 GiB free (host guard) |

Exact storage depends on shard size and checkpoint retention policy; retain all six eval checkpoints for exact continuation / policy-only eval.

## Authorization gate

RQ-2 requires **separate explicit user authorization** after RQ-1 engineering review.
