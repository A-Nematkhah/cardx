# Phase 3 Implementation Proposal (NO IMPLEMENTATION)

**Date:** 2026-12-08  
**Nature:** Proposal only. Do **not** implement until `PROJECT_STATE.json` sets `phase_3_implementation` / Phase 3 budget authorization.  
**Current live gate:** `phase_3a_upstream_audit: COMPLETE_AUDIT_ONLY`; `phase_3_implementation: NOT_AUTHORIZED`; Phase 2A.2 seed-2 completed (engineering GO / scientific NO-GO).  
**Inputs:** Phase 3A deep audits + `SHARED_EXPERIENCE_ADAPTATION_DESIGN.md` + master plan §8 + two-seed Native evidence.

---

## 1. Recommendation summary

| Priority | Action |
| --- | --- |
| **First experiment** | Condition **A** (scratch) vs **B** (shared + relabel + **fresh nets**) |
| Defer | **C** (actor transfer), **D** (full actor–critic transfer) |
| Defer | LaRes Thompson Sampling / multiprocess population |
| Borrow | PEBBLE-style buffer relabel semantics; RLPD-style shared/own ratio + strict UTD matching |
| Stack | Keep CARD-X pinned SB3 2.9 SAC profile; independent adapter code; no `cardx_upstream` runtime dependency |

**A vs B verdict:** Run **A vs B first**. Only A vs B cleanly tests H1 (experience reuse). C/D mix transfer hypotheses and were the default coupling in LaRes (and partially PEBBLE).

---

## 2. Upstream pins (verified)

| Method | Path | Commit | License |
| --- | --- | --- | --- |
| LaRes | `cardx_upstream/LaRes` | `ba7f452b7bec472854a35329394042778a71d37f` | MIT |
| PEBBLE/BPref | `cardx_upstream/BPref` | `f3ece2ecf04b5d11b276d9bbb19b8004c29429d1` | MIT (root); avoid nested env trees |
| RLPD | `cardx_upstream/RLPD` | `c90fd4baf28c9c9ef40a81460a2e395092844f88` | MIT |

Papers were not available as local PDFs in the upstream checkout; audits are source-primary. Before claiming paper–code deltas in a thesis chapter, pull the official PDFs into the research library in a documented step (no silent upstream repo updates).

---

## 3. Proposed work packages (when authorized)

### WP0 — Contracts (engineering)

- `RewardSpec`: inputs, dtype, source hash, semantic version, relabelability flag.
- `REPLAY_CONTRACT.md`: SB3 field mapping (action scale, terminal obs, timeout mask), bank schema, sampling RNG, checkpoint of sampler/cache.
- Refuse non-relabelable Native-potential rewards unless reconstruction is proven.

### WP1 — Bank + relabel

- Build bounded factual bank from authorized training archives (`transitions` shards), not eval.
- Relabel path: extend/harden `transitions.relabel_shards` → float32 parity tests → inject into adapter cache keyed by `(transition_id, reward_sha)`.
- Prefer immutable bank + on-sample/cached labels over LaRes/PEBBLE in-place mutation of a single live buffer.

### WP2 — SB3 sampler adapter

- Configurable `shared_ratio` (0.0, 0.5).
- Record distinct transition counts, own/shared counts, update provenance.
- `shared_ratio=0` regression: match ordinary SAC under fixed seed/config as far as SB3 nondeterminism allows; document residual gaps.

### WP3 — Paired A/B pilot

- Suggested ceiling from master plan (re-cost before freeze): ≤ 2 rewards × 2 seeds × 2 arms × 10k fresh steps (= 80k) **plus** separately declared donor cap (e.g. 10k/replicate) **plus** eval cap.
- Only launch if Phase 2 throughput shows 10k informative; otherwise request larger H explicitly.
- Outputs: `RELABEL_PARITY.json`, `REUSE_PILOT.csv`, resource rows in ledger, `TRANSFER_RISK_REPORT.md` (stating C/D not run).

### WP4 — Optional later (separate authorization)

- Condition C: PEBBLE-inspired keep-actor / reset-critic on top of B’s data regime.
- Condition D: LaRes-inspired full AC(+opt) init — high risk; requires transfer-specific falsifiers.
- LaRes-style reward rescaling as an ablation, not default.

---

## 4. Budget request template (do not spend until approved)

Declare before run:

- `train_probe` fresh steps per arm  
- donor / reconstruction interactions  
- development eval episodes × interactions  
- wall minutes, RSS soft/hard, disk  
- seeds, device (CPU expected)  
- external LLM calls = 0 for this H1 pilot  

Phase 3+ budget in `PROJECT_STATE.json` is currently `null`.

---

## 5. Key risks

1. **Non-relabelable rewards** — Native potential / missing fields → silent wrong labels. Mitigate with `RewardSpec` gate and parity tests.
2. **Donor cost leakage** — B looks better only because donor steps/updates are free. Mitigate with full ledger and matched update counts.
3. **SB3 terminal/timeout mismatch** — incorrect bootstrap if adapter drops `handle_timeout_termination` semantics (`learner.py` already sets True; preserve).
4. **In-place buffer wrap bugs** — PEBBLE relabel only walks `idx` when not carefully handling `full`; CARD-X should iterate explicit bank IDs.
5. **Transfer creep** — implementing LaRes Worker/transfer “because upstream does it” confounds H1. Keep C/D behind a second authorization.
6. **Scale confounding** — LaRes std/mean reward alignment changes effective reward; forbid in A/B v1.
7. **Cross-replicate contamination** — shared global bank across seeds invalidates independence.
8. **Horizon too short** — Phase 2 Native scientific NO-GO / single-seed exploratory evidence; 10k pilot may be engineering-only. Do not claim H1 scientific success from smoke.
9. **License hygiene** — all three are MIT, but do not copy BPref nested/custom stacks or vendored SB3; independent adaptation only.

---

## 6. Acceptance sketch (exploratory)

| Gate | Criterion |
| --- | --- |
| Engineering | Parity + ratio-0 regression + checkpoint/resume of bank cursor + complete cost rows |
| Scientific interest | Prespecified A/B comparison on development panels; confirmatory seeds before H1 claim |
| Stop | Safety regression or no wall-time benefit after full accounting |

Engineering GO ≠ scientific qualification.

---

## 7. What this proposal does **not** authorize

- Editing `src/cardx/**` now  
- Training reuse pilots now  
- Phase 2B online campaigns or real LLM spend  
- Final held-out panels  
- Claiming LaRes/PEBBLE/RLPD reproduction  
- Starting Phase 4/5 controllers  

---

## 8. Suggested next user decision

1. Accept A vs B as the first Phase 3 scientific question.  
2. After Phase 2A.2 / offline 2B prep land, approve a **dated Phase 3 budget** and WP0–WP3 scope.  
3. Keep C/D explicitly out of the first authorization text.
