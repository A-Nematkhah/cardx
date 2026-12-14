# Phase 3C Scientific Pilot Proposal (NOT EXECUTED)

**Gate:** Requires separate dated budget + explicit user authorization after Phase 3B acceptance.  
**Preconditions met for engineering:** Shared Experience E2E checkpoint continuation PASS; H1 still NOT_VERIFIED.

---

## 1. Why not 10k

| Evidence | Implication |
| --- | --- |
| Native seed1 & seed2 SR@10k = **0.00** | Success-rate discrimination at 10k is uninformative for Native; do **not** assume numeric rewards differ |
| Native SR becomes nonzero by 25k (0.15 / 0.10) | 25k is the earliest horizon where SR may move |
| Native SR@50k = 0.25 / 0.15; @100k = 0.40 / 0.30 | 50k strengthens learning-curve comparison but costs 2× |

**Recommendation:** Primary scientific horizon **25 000** fresh steps per arm; optional extension authorization to **50 000** only if 25k SR/progress remains flat for both A and B under the chosen numeric rewards.

Do **not** transfer Native learning curves to numeric rewards as expectations—only as **budget-scaling** evidence.

---

## 2. Estimands (keep separate)

### Comparison 1 — Matched fresh interactions (learning efficiency)
- Same fresh env steps, same gradient updates, same seeds/init for A vs B.
- Donor bank available only to B.
- **Does not** treat donor collection as free; report it separately but do not add it into this estimand’s denominator.

### Comparison 2 — Matched total computational cost (discovery efficiency)
Include **all** of:
- Donor collection env steps + donor training updates (cold-start).
- Relabel/cache wall time.
- Fresh A/B training steps + updates.
- Checkpoint I/O, reconstruction on resume, eval episodes, peak RSS, disk.
- Amortized view: donor cost / K rewards when the same bank is reused.

Never claim savings from Comparison 1 alone.

---

## 3. Rewards (distinct families)

From `handover/phase_02b/REWARD_CATALOG.csv` (validated offline):

| reward_id | family | Role |
| --- | --- | --- |
| `ctrl_goal_oriented` | goal_oriented_control | Primary consumer reward #1 |
| `ctrl_safety_oriented` | safety_oriented_control | Primary consumer reward #2 |
| `ctrl_dense_progress` | dense_progress_control | Optional third; **not** paired against Vanilla mock progress as “independent” |
| `native_reference` | native_reference | **Excluded** from relabel arms (REFERENCE_NOT_NUMERIC) |

Do not treat `ctrl_dense_progress` and `vanilla_mock_iter000` as two families.

---

## 4. Donor and replicate structure

| Role | Proposal |
| --- | --- |
| Donor replicate | Independent training seed D under a declared donor reward (or factual archive collected under authorized donor policy) |
| Recipient seeds | Matched pairs `(s_A, s_B)` with identical init seeds for A/B nets; **≠** donor seed |
| Bank scope | Per recipient replicate allow-list; no cross-replicate leakage |
| Provenance | Bank `content_digest`, archive manifest digest, donor reward SHA, partition=`training` only |
| Cold-start | First consumer reward pays full donor collection+training in Comparison 2 |
| Amortized | Same frozen bank reused for reward #2 with donor cost divided by K |

Historical Native archives may be used **only** if protocol explicitly charges their original collection cost in Comparison 2 cold-start accounting (not “free engineering leftover”).

---

## 5. Arms and matching

| Arm | Data | Networks |
| --- | --- | --- |
| A | Own online only (`shared_ratio=0`) | Fresh actor/critics/optim/entropy |
| B | Own + donor @ `shared_ratio=0.5` | Fresh (identical architecture/hparams) |

- Matched fresh interactions: 25k (primary).
- Matched `_n_updates` / `gradient_steps` (no extra B updates).
- Eval: frozen development panel only; 0 held-out / calibration.
- Device: CPU unless separately authorized.

---

## 6. Metrics and criteria (predeclared)

**Primary (Comparison 1):** development SR, unsafe-event rate (native∪overlap), mean normalized goal progress at 25k.  
**Secondary:** timeout, clearance, discomfort, path efficiency, wall time, RSS, actual shared ratio, shared batches.  
**Safety constraint:** B must not worsen unsafe rate vs A by a predeclared margin on the same panel (panel repeats are **not** independent safety samples).  
**Acceptance (exploratory interest):** matched-fresh benefit on progress or SR without safety regression → consider confirmatory seeds.  
**Failure / stop:** safety regression after correct accounting; or no learning signal by 25k for both arms → request 50k extension or redesign rewards—not transfer C/D.  
**Statistical limit:** 2 seeds = descriptive only; not confirmatory H1 qualification.

---

## 7. Proposed budget template (ask; do not spend)

Illustrative **25k primary** (2 rewards × 2 seeds × 2 arms):

| Bucket | Order-of-magnitude ask |
| --- | --- |
| Fresh train_probe | 2 × 2 × 2 × 25 000 = **200 000** |
| Donor collect/train (cold-start, 1 bank/seed) | 2 seeds × 25 000 = **50 000** (or charge historical equivalent) |
| Development eval | 2 × 2 × 2 × 4 checkpoints × 20 eps × ≤200 steps ≈ **64 000** cap (tighten in freeze) |
| Reconstruction | checkpoint resumes; declare ≤ **5 000** |
| Wall | re-cost from Phase 3B throughput (~3–5 s / 256 steps smoke) before freeze |
| LLM | **0** |

Optional 50k extension doubles fresh+donor lines—authorize separately.

---

## 8. Negative transfer / leakage risks

- Donor policy distribution shift vs consumer reward optimum.
- Geometric terminals ≠ Native event semantics.
- Eval panel reuse ≠ independent safety evidence.
- Uncounted donor cost masquerading as B efficiency.
- Relabel using incomplete fields (must reject, not impute).

---

## 9. Non-goals

Actor/Critic transfer (C/D), Phase 4, Native extension, held-out access, claiming H1 from engineering smoke or this proposal alone.
