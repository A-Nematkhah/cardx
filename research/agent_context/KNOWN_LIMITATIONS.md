# CARD-X — Known limitations

The [CARD-X v1.0.0-rc.1 master handover](../../handover/CARDX_V1_STABILIZATION_FINAL/README.md#review-and-next-research-phase) records the current integrated limits and research boundary.

## Engineering

- Exact continuation is for deterministic **CPU**, matching installed build / identity; cross-machine and changed-reward resume are not qualified.
- Checkpoint schema v2 rejects older schemas; historical restores need matching wheels.
- Hard power-loss resilience is only partially tested (controlled process-death fixtures); incomplete-work accounting remains a residual risk (Phase 0 CONDITIONAL GO; Phase 1 improved but not absolute).
- Peak resource guards are sampled; pure recorder overhead vs checkpoint I/O is not fully separated for long horizons.
- Private SB3 APIs (`_setup_learn`, `collect_rollouts`, `_n_updates`, vec/monitor fields) create upgrade fragility.
- Runtime identity hashes broad package sources — small edits break resume identity.
- Vanilla discovery uses default SAC profile `legacy` unless configuration is explicitly extended under an authorized protocol; Phase 1 benchmarks may use `explicit-sb3-2.9`.
- Windows memory measurement path in `resources.memory_bytes`; non-Windows returns nulls.
- Historical phase and baseline snapshots remain in the repository; use the live `PROJECT_STATE.json` and `NEXT_ACTION.md`, not snapshot wording, to determine current scope.

## Scientific

- No qualified long-horizon Native multi-seed baseline in CARD-X yet (scientific NO-GO).
- Smoke / short development episodes do not support quality, safety, or savings claims.
- Unsafe event is an **endpoint proxy** (Native collision or post-step overlap), not continuous-time contact proof; timeout can mask Native classifications.
- Confirmatory thresholds not frozen (`PROTOCOL_FREEZE.json`).
- Real LLM behavior, token billing metadata, and provider reliability NOT_VERIFIED.
- Shared experience, offline controller, modular reward, and selective-refinement engineering paths now exist, but their scientific efficacy is not established by implementation or smoke evidence.
- Transition archive lacks several fields useful for future shared-bank research (components, event rows, donor ids).

## H1–H5 research status and unresolved hypotheses

- **H1:** Exploratory transfer is promising, but scientific confirmation, broad generalization, and donor-inclusive savings are not verified. The 617-interaction physical-budget excess is retained in the record.
- **H2:** The shared policy remains a research candidate, not a qualified scientific result. Integrated H1/H2 savings are not verified.
- **H3:** The corrected v0.2 offline analysis found no reliable pooled advantage over H2-THIN. H3 is frozen; no v0.3 or live-RL work is authorized.
- **H4:** Engineering qualification is bounded to the recorded live path. Learning quality and scientific benefit remain not verified.
- **H5:** The offline evidence-gate and typed-patch mechanism is implemented, but child learning was not executed and scientific status remains not verified.

Novelty versus LaRes/ORSO/Eureka/CARD remains unverified. See the canonical project state and H3 worktree reports for the applicable phase boundaries.

## Unavailable or external evidence

| Item | Status |
| --- | --- |
| Thesis Chapter 1 | Outside repo: `D:\Thesis\Chapter_01_v1.0.pdf` / `.docx` |
| Project `.bib` inside cardx | Not present; references in literature matrix |
| Official EvoNav / MLREF / R* / several BAI repos | Listed in `MISSING_REPOSITORIES.md` |
| Some upstream root licenses | Unknown — no copy until clarified |
| Final held-out panel contents | Sealed / not accessed |
| CARD++ historical success rates | Not transferable as CARD-X proof |
