# Reward C Two-Arm Protocol (Proposed; Not Authorized)

## Classification

**Exploratory** matched transfer screen under Reward C. Not confirmatory H1. Not safety certification. Evaluation episodes are policy measurements, not training replicates.

## Arms (primary; P removed)

| Arm | Definition |
| --- | --- |
| **O (Control)** | Independent SAC; Reward C; `shared_ratio=0`; no donor; no actor/critic transfer |
| **F (Treatment)** | Shared Replay SAC; Reward C; frozen full 300k donor A; `shared_ratio=0.5`; no actor/critic transfer |

### Why P was removed

P (100k prefix) vs F confounds **dataset size** with **donor-policy maturity/coverage**. Primary experiment uses full-bank F only.

### Future option (not implemented; not in this budget)

**Volume-matched maturity experiment:** two equal-sized banks (e.g. both 100k) from early vs late chronological stages of the same donor. Remaining confounders: stage still correlates with state support, success density, and unsafe density; equal N ≠ equalized coverage. Random equal-size subsets are a later contrast.

## Matching

| Item | Value |
| --- | --- |
| network_seed | 73001 |
| learner_seed | 73002 |
| train_member | `h1-reward-c-outer-v0` |
| train_env_seed | 4200000 (free vs H1 Block2 registry seeds) |
| development panel | new `reward-c-dev`, seed **4300000**, 20 episodes/look (not `rq2-fresh-dev`) |
| Init | identical seeds ⇒ matched init fingerprint across O and F |
| Order | randomized before launch; recorded |
| SAC | `sac_profile=legacy` |
| Donor digest | `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f` |
| Recipient composer SHA | `1ec50b092e5a8067bf8fab1d9b44a26776bf32c4a95d02c2d8fe43b5b3e566d2` |
| Device | CPU serial; one learner |

## Horizon / checkpoints

- Committed train/arm: 300000; physical ceiling/arm: 302000 (waste 2000)
- Eval schedule: 50k–300k × **20** episodes
- Recovery publications: every **10000**
- Scientific eval cadence: every **50000**
- No interim success stop; complete horizon unless harm/integrity/budget fail-closed
- No optional 60-episode post panel

## Primary endpoint (exact)

**Confirmed cost-to-quality** under the H1 continuity screen, with censoring.

Let screen S = (clean ≥ 9 and unsafe ≤ 3) on a 20-episode look.

- **Confirmed step** = earliest boundary T ∈ {100k,…,300k} such that S holds at T and at T−50k. (50k can be first-observed only.)
- If never confirmed by 300k: **censored at 300k** (no imputed success).
- **Primary contrast:** paired difference (confirmed_O − confirmed_F) in committed train steps, with censoring indicators.
- Active wall-to-confirm is reported on the post-hardening meter only; not pooled with historical H1 walls as algorithmic proof.

H1 continuity screen is an **exploratory historical comparison**, not final scientific safety certification.

## Secondary endpoints (all reported; no free-form and/or acceptance)

1. Clean successes at 100k (count/20)
2. Unsafe episodes at 100k (count/20)
3. Clean successes at 300k (count/20)
4. Unsafe episodes at 300k (count/20)
5. Full learning curves at all six boundaries
6. Active wall seconds (post-hardening meter)
7. Physical train/dev/reconstruction consumption
8. Gradient updates completed

## Negative transfer / harm (exact)

Prior ambiguity resolved: **“shared clean ≥5 worse” means five evaluation episodes out of the same 20**, not five percentage points.

**Negative transfer** for F if any hold:

1. O achieves confirmed screen by 300k and F does not (F censored; O confirmed).
2. F triggers severe-harm stop and O does not.
3. At 300k: `clean_F ≤ clean_O − 5` **and** `unsafe_F ≥ unsafe_O` (episode counts).
4. Integrity / donor digest / authorization / accounting failure on F.

**Exploratory unsafe screen (not population safety proof):** at the nominated 100k look, observed unsafe proportion **> 0.10** fails the screen (i.e. ≥3/20). Distinctions:

- Observed proportion = k/20
- Statistical uncertainty at n=20 is wide; not inverted to population bounds for acceptance
- Scientific safety qualification is **not claimed**

## Severe-harm stop (retained with policy)

If an arm records **≥12 unsafe / 20 at two consecutive looks**:

1. Stop that arm immediately.
2. Charge all physical spend including waste under dual ceilings.
3. Do not resume the arm.
4. Keep the other arm’s plan unless integrity/budget forbids.
5. Primary endpoint for the stopped arm = **harm-censored**.

## Acceptance / falsification (no ambiguous and/or)

**Exploratory positive signal** (supports further transfer work only) iff **all** hold:

1. F confirmed step is strictly earlier than O confirmed step, **or** O is censored at 300k while F is confirmed; **and**
2. No negative-transfer criteria fire; **and**
3. No severe-harm on F; **and**
4. Integrity holds.

**Falsify / suspend C-family shared thesis for this donor** if negative transfer fires, or both arms censored without confirm, or F harm-censored while O is not.

Do not repair Reward C coefficients inside the same authorization after seeing results.
