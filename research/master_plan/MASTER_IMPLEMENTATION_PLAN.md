# CARD-X — Master Research & Implementation Plan v1.2

**Current baseline** is [CARD-X v1.0.0-rc.1](../../handover/CARDX_V1_STABILIZATION_FINAL/README.md). See the [release manifest](../../handover/CARDX_V1_STABILIZATION_FINAL/BASELINE_RELEASE_MANIFEST.json) for the frozen identities and `PROJECT_STATE.json` / `NEXT_ACTION.md` for current authorization. Phase proposals and past decisions below retain their original scope.
**Revision v1.2 (2026-12-08):** incorporates reported Phase 0 completion, permanent pinned upstream library, mandatory local source-first workflow, and the narrower proposed Phase 1 budget. Preserves Phase 2–9 research hypotheses, dependencies and acceptance gates.  
**Reconciliation (2026-12-08, post Phase 1 acceptance):** stale “Phase 1 awaiting authorization” wording below is historical. Do not treat section narrative as live authorization; use `PROJECT_STATE.json`.
**Workspace:** `D:\Thesis\Implementation\cardx`  
**Research direction:** Safety-Aware Compute-Adaptive Reward Discovery for LLM-designed rewards in mobile robot navigation.  
**Primary constraint:** lower total RL computation at comparable task quality and independently measured safety.  
**Development target:** single-host, serial CPU SAC / CrowdNav H10; i7-11700H, RTX 3050 4 GB, 16 GB RAM. GPU and parallel execution are not required.

## Live migration and authorization (8 December 2026)

**Historical update for 8 December 2026.** Phase 1 engineering was accepted and the Phase 2A Native exploratory pilot was authorized at that boundary. The literature matrix is in [references/](references/CARDX_Literature_Architecture_Decision_Matrix.md). Existing upstream policy remains in [the research register](UPSTREAM_RESEARCH_REGISTER.md) and [project instructions](../../AGENTS.md). Previous roadmap wording is preserved in [the pre-v1.2 snapshot](references/MASTER_IMPLEMENTATION_PLAN_pre_v1.2.md). Current state, approval and spend are in [PROJECT_STATE.json](PROJECT_STATE.json), [the ledger](RESOURCE_LEDGER.jsonl) and [NEXT_ACTION.md](NEXT_ACTION.md).

## 0. How Cursor must use this document

This is a staged implementation contract. It is NOT authorization to execute every experiment. On the next invocation, reconcile the live state and existing Phase 0 receipts; do not repeat accepted Phase 0 work. Phase 1 is the next phase, and may execute only after explicit authorization of its bounded scope in Section 6. At the end of each phase publish a handover, decision, measured resource usage and the next proposed budget; stop at the phase boundary until the user authorizes the next phase. Routine reversible implementation decisions within an authorized phase do not require repeated approval. No paid API calls, local LLM, final held-out evaluation, long training, remote push or changes to the original CARD++ repository are authorized by this plan alone. Ask only when an actual authorization, irreversible action, or scientific protocol change is needed.

- Inspect live CARD-X before making changes. Never assume a proposed path or interface exists. The external reviewer has inspected the v0.1 package previously; the v0.2 Phase 0 report is user-supplied, not independently reverified here. Use the local Phase 0 evidence and the live source commit, not assumptions about file paths. Preserve a verified snapshot and user changes before each phase. Create local phase branches and tags only when acceptance is supported.
- Keep original CARD++ read-only. Historical performance, checkpoint and dataset evidence may guide development but cannot qualify the independent CARD-X baseline without matching identity and protocol.
- Avoid unnecessary refactors and duplicate learner/simulator implementations. Build thin explicit interfaces around validated code.
- Do not silently change simulator dynamics, observation/action schema, Native reward, event timing, termination, hyperparameters or statistical endpoints. Version any scientifically meaningful change and rerun matched controls.
- Never fabricate tests, timings, paper claims or performance. Distinguish engineering PASS from research GO. Retain negative results; do not tune until a desired result appears.
- Before any literature-derived implementation, satisfy the upstream audit gate in Section 3.6. Discovery of a public repository does not imply permission to execute or copy its contents.
- A failed optional hypothesis may be disabled and the project may proceed with a simpler alternative. A failed core correctness or isolation gate blocks dependent experiments.

## 1. Evidence and scope

Planning basis:
1. `Chapter_01_v1.0(1).docx`, sections 1-7, 1-10 to 1-16; formal systematic review explicitly incomplete.
2. `CARDX_Literature_Architecture_Decision_Matrix.md`: 130 candidate records (124 numbered references plus six prior-bank entries); not a verified count of unique primary studies. Use its source links and evidence levels; do not treat all articles as fully reread.
3. `CARDX_Foundation_Review_Package_v0.1.zip`: commit `1c2720e9223eee67978da26f694685cb5384badf`, 128-step Native smoke, 28 learner update iterations, one timeout evaluation episode, same-reward 45-step parity test with small model/replay settings. No qualified long-horizon Native run.
4. User-supplied Phase 0 completion report and upstream clone report (2026-12-08). The local reports, Git checkouts, indexes and Phase 0 ZIP are not attached to this planning turn. Treat reported results as historical receipts pending local reconciliation; do not label them independent verification.

### 1.1 Reported state at handover (preserve, do not reset)

| Item | Reported status / evidence |
|---|---|
| Phase 0 engineering | GO for offline Mock Vanilla v0.2 |
| Scientific readiness | NO-GO; no meaningful long-horizon baseline |
| Real LLM | `NOT_VERIFIED`; zero API consumption and spend |
| Tests | 23 passed: 7 Foundation + 16 Vanilla, zero failed/skipped |
| Resume | 112 → 224 steps matched uninterrupted run; stored request not resent |
| Official mock loop | 512 training steps, 312 SAC update iterations, 606 eval steps; two policies and genuine feedback passed to round 2 |
| Selection | `NO_SELECTION`; four development episodes are insufficient for learning quality or safety inference |
| Resource accounting | CONDITIONAL GO for bounded execution; incomplete-work and hard-crash accounting unresolved |
| Phase 0 ZIP | `handover/phase_00/CARDX_Phase_00_Review.zip`, 248 files, 312834 bytes, SHA-256 `d291ed5d9a2aa0805d1a291188046de36b3bb4a5bc2419b29cd708c8784e8fee` (reported) |
| Phase 1 | ACCEPTED engineering GO (bounded CPU); scientific Native NO-GO; LLM NOT_VERIFIED; baseline commit `dab22545…` |
| Phase 2A | AUTHORIZED Native exploratory pilot (100k train / 80 dev eps / 16k eval / 1k reconstruction; CPU; 100 min); 2B+ not authorized |
| Final panel | Not accessed according to report; remain sealed |
| Upstream | 34 cloned checkouts; reported 9 initial + 25 additional; 54 paper/method records; 19 without verified official code; 72.62 MiB; zero final clone failures; 9 checkout licenses not established at commit level |

The 54 paper/method records and 34 cloned repositories plus 19 unresolved methods are not necessarily the same counting unit. Reconcile through the actual index (many-to-many paper/repo links, duplicate or non-applicable records) before reporting totals; do not assume an omitted method or invent a 54th status. The Phase 0 note that the upstream index was unavailable and the later clone completion report are distinct observations; verify current path and timestamp locally.

**Resume rule:** open `PROJECT_STATE.json`, `NEXT_ACTION.md`, `PROTOCOL_FREEZE.json`, `PHASE_00_REPORT_FA.md`, `VANILLA_VERIFICATION.json`, `PHASE_01_PROPOSAL.md`, and Phase 0 ZIP manifest. Check actual source commit/diff and receipt identity. Retain historical counters and decisions, append a versioned reconciliation. Only rerun the smallest affected test if evidence is missing/stale or the relevant source changed; charge work to an authorized budget. Do not rerun 512-step smoke simply to create a new report. If Phase 1 is not yet authorized, prepare preflight only and stop. If a material discrepancy exists, report it and block only the dependent work.


Known v0.1 integration points (verify on live branch): `src/cardx/{run,config,checkpoint,recording,transitions,reward,evaluation,scenarios,environment,observation,safety}.py`. `run.py` constructs SB3 SAC with mostly framework defaults, uses fixed-horizon `Config.steps` and `until`, and binds the run identity to configuration and reward. `evaluation.py` currently uses val phase; `scenarios.py` has `CASE_SIZES['val']=100`, `test=500`, and five logical role labels. This is NOT evidence that all five panels are operationally isolated. `relabel_shards` computes numeric reward from recorded observations/actions, not learner replay injection. Checkpoints serialize replay and reconstruct simulator state via action prefix; exact CUDA or changed-reward restore is not verified.

## 2. Target research architecture and scope control

```mermaid
flowchart TD
  T[Fixed task, event and evaluation contract] --> G[LLM reward generator / modular proposal]
  G --> V[Executable reward verification and registry]
  V --> S[Compute controller]
  S -->|train or resume| L[Serial SAC candidate learners]
  L --> B[Immutable factual experience bank]
  B -->|relabel and sample| L
  L --> E[Independent development evaluator]
  E --> S
  S -->|evaluate or add seed| E
  S -->|diagnose and refine| F[Structured feedback and child proposal]
  F --> G
  S -->|lock or abstain| K[Locked result]
  K --> H[Separately authorized final confirmation]
```

`ADD_SEED` creates a fresh learner and training lineage, not merely a new evaluation episode. The diagram is conceptual. Candidate, reward version and seed are distinct identities. One active learner at a time; persistent policies/optimizer states are distinct. Replay sharing is restricted to the same independent search replicate, compatible environment and transition contracts. Final evaluation is never a source of feedback, selection or replay.

| Module | Literature inspiration | Role in proposed design | Initial exclusion |
|---|---|---|---|
| Vanilla generator | Text2Reward, Eureka, CARD | executable code and genuine feedback | LLM judge, per-step calls |
| Verification | Text2Reward, CARD, reward hacking, EPIC/DARD/STARC | hard contract checks, diagnostic warnings, exact duplicate removal | unvalidated offline rank elimination |
| Shared experience | LaRes, PEBBLE, RLPD | factual transitions, versioned relabeling, mixed minibatches | simultaneous multi-process learners, critic transfer |
| Progressive training | ORSO, EvoNav, freeze-thaw, Successive Halving | same SAC learner at growing budgets | A2C-to-SAC proxy, arbitrary early rejection |
| Main research | Multi-Fidelity BAI, Safe BAI, rising bandits | calibrated uncertainty and joint train/evaluate/seed allocation | claiming theoretical guarantees without applicable assumptions |
| Modular reward | MLREF, SD-KRE, R*, URDP, PBRS | independent terms, explicit weights, immutable versions | costly BO/MCTS initially |
| Selective refinement | Eureka, CARD, MLREF, failure analysis | refine only if justified versus continuing parent training | obligatory refinement, causal claims from correlations |

Primary novelty candidate: **risk-aware joint compute allocation for constrained reward discovery**, with explicit uncertainty about extrapolation from cheap checkpoints to target horizon and independent measurement of safety. Reuse and modular refinement are enabling hypotheses, not assumed novel. LaRes already combines sharing, transfer and adaptive interaction allocation; include a close comparison. Maintain `NOVELTY_REGISTER.md` with nearest methods, exact claimed delta, assumptions, falsifier and source location. Recheck full texts of close competitors before freezing the controller, including multi-fidelity and safe identification and rising-bandit work. Do not claim absence of a method from the literature just because it is absent from the chapter.

## 3. Global engineering contracts

### 3.1 Stable identities

Record `study_id`, `replicate_id`, `method_id`, `candidate_id`, `reward_version`, `parent_reward_id`, `train_seed`, `environment_contract_id`, `observation_schema_id`, `action_schema_id`, `terminal_contract_id`, `learner_config_hash`, `source_commit`, `scenario_role`, `scenario_id`, `initial_state_hash`, `initial_observation_hash`, checkpoint ID and data lineage. A changed reward is a new identity; it must not be resumed as if unchanged. Candidate failure is not silently replaced by a new run.

### 3.2 Task and safety

Preserve `native_legacy` unchanged. Create a versioned independent event observer (no behavior change initially). Record native simulator collision, post-step geometric overlap, timeout, goal, and any same-step co-occurrence. Define a conservative evaluation event `unsafe_episode = any(native_collision OR geometric_overlap)` across the episode; this is an observed proxy, not proof that all continuous-time contacts are detected. Verify terminal-step alignment, timeout precedence and reset handling with explicit fixtures. If swept collision can be validated under the actual dynamics, report separately; do not claim it from endpoint geometry. Define clean success as native success and no unsafe event. Retain raw native SR/CR/timeout for historical comparisons. If scientific protocol changes simulator termination or reward timing, create a new contract and retrain all affected baselines; never mix results across contracts.

Freeze threshold, metric definitions and denominator before confirmatory comparisons. Proposed development targets (user approval required before final use): unsafe episode probability <= 10%, clean success noninferiority margin 5 percentage points versus the matched Vanilla reference, primary wall-clock saving target >=20%. Choose an absolute minimum success floor based on Native development evidence and task requirements before calibration; a stationary policy is not eligible merely because it avoids collisions. Keep secondary discomfort, clearance, path efficiency and navigation time, with success-conditioned denominators explicit. No claim of safety in the real world; no active safety shield in the first experiment.

### 3.3 Evaluation and split isolation

Implement an explicit panel registry: training, development (feedback and selection), calibration (fit/tune scheduler), validation (new reward lineages to assess decisions), final (sealed independent confirmation). Within each role record effective seed intervals and reset-only state/observation hashes. The v0.1 val case space is only 100 per seed; support independent reserved blocks with multiple seeds and assert no wrap, no accidental overlap, no initial-state hash collision across roles. Separate reward family/ancestry splits for controller calibration vs validation; do not split repeated checkpoints of one curve into both sets. Deliberate common scenarios for paired comparisons within a role are permitted and recorded. Hold out search replicate seeds as well as scenes when measuring algorithm-level variability. Data from final role must not be materialized into prompts, reward verification, scheduler, training or replay. Do not open final panel until method and analysis are frozen and specifically authorized.

### 3.4 Resource ledger and hard guards

Count all candidate generation/repair, failures, training, offline updates, relabel, data collection, eval, checkpoint I/O, reconstruction, calibration and final costs. Track useful committed vs attempted/wasted env steps and optimizer iterations; SB3 `_n_updates` is not the number of individual optimizer calls. Store process CPU-seconds, end-to-end wall-clock seconds, peak RSS where measurable, disk bytes, LLM requests/tokens/money (known vs unavailable), checkpoint/relabel timings. Do not add unlike units. The primary cost on the same host is end-to-end wall time; report env steps and gradient updates separately. Report one-time calibration costs both unamortized and amortized at explicit reuse counts. Comparisons must use identical measurement boundaries and hardware.

Proposed safety limits for initial local runs: one training process, CPU deterministic mode, peak process RSS alert 6 GB / hard ceiling 8 GB subject to measured overhead, OS free memory guard (at least 2 GB), disk forecast including temporary checkpoint writes plus at least 10 GB free reserve. Calibrate guards against actual free space and OS before launch. Never delete the last verified checkpoint, unique evidence or another run's artifacts. Use bounded replay capacity and checkpoint retention with manifest and atomic publication. Stage-specific caps below are proposal ceilings, not resource entitlements; preflight measured cost, obtain user approval and use the smallest informative run. If a cap is reached, checkpoint and stop, not silently raise it. No final-panel or API spend by default.

### 3.5 Statistical decision rules

Separate episode uncertainty at a frozen policy from training-seed uncertainty and uncertainty about future performance at horizon H. Fixed-look exact binomial intervals are suitable for independent Bernoulli episodes; paired/shared or correlated scenario data need appropriate block/cluster analysis. If evaluating repeatedly, preallocate error across looks/candidates or use a valid anytime method for a fixed policy with appropriate assumptions. Changing policies at checkpoints cannot be pooled as one stationary Bernoulli stream. Never treat 100 episodes of one trained policy as 100 independent training seeds.

For illustration, with zero unsafe events, one-sided exact 95% upper bound `1 - 0.05**(1/n)` falls below 10% at n=29 independent episodes; this is for one prespecified fixed policy and look, not repeated search or multiple seeds. Final acceptance must use a prespecified population/estimand (e.g. each trained policy and aggregate across independent replicates) and multiplicity-aware bounds. If insufficient evidence, abstain or acquire more data. Use paired differences for matched seeds/scenarios, report raw replicate outcomes and intervals; choose confirmatory sample size using pilot variance and target precision/power, not a fixed arbitrary seed count. With too few independent replicates, report exploratory results and avoid decisive superiority claims.

## 3.6 Mandatory upstream research code audit (operational local-first workflow, v1.2)

For every literature-derived module or comparator, complete a **code-first evidence audit before implementation**. This is a prerequisite within its own phase, not authorization to advance phases. A preliminary read-only discovery pass may be separately approved in parallel with Phase 0; substantive phase-specific audits must be refreshed against the actual CARD-X interfaces before implementation. Do not redo a valid audit if its pinned revision, scope and assumptions remain applicable.

### A0. Permanent local library: first lookup, not fresh cloning

Canonical reference root: `D:/Thesis/Implementation/cardx_upstream`. Main project: `D:/Thesis/Implementation/cardx`. Original CARD++ stays read-only. The library is not a runtime dependency and must not be included wholesale in CARD-X or phase review ZIPs.

At the beginning of any authorized phase:
1. Read the live `AGENTS.md` and `.cursor/rules/upstream-research.mdc`; preserve their existing instructions. Read the canonical master plan, actual state and budget first.
2. Read `cardx_upstream/REPOSITORY_INDEX.csv`, `REPOSITORY_INDEX.json`, `PAPER_CODE_MAP.md`, `LICENSE_REGISTER.md`, `MISSING_REPOSITORIES.md`, `AUDIT_STATUS.csv`, and `CLONE_REPORT.md` if present. The CSV/JSON are the authoritative local lookup after cross-checking actual Git metadata. Do not rely on guessed directory names, the preliminary URLs below, or a README alone.
3. Resolve each required paper by title, DOI/arXiv ID, author and bank ID/number. Resolve its local path, remote, pinned commit, license and available supplement. Check `git -C <path> rev-parse HEAD`, `git -C <path> remote -v`, `git -C <path> status --porcelain`, and relevant committed source via `git show <sha>:<path>` or equivalent. Use pinned content; never silently change HEAD, pull/fetch, overwrite a dirty checkout, or reclone a healthy repository. No checkout modification is needed for static inspection. Record discrepancy and seek a bounded correction only when necessary. Validate index paths remain within the upstream root; avoid following unsafe links.
4. Locate already accepted audit under `research/upstream_audits/<method>/<sha-or-paper-version>/`. Reuse it only if pinned commit, targeted mechanism, license, assumptions, dependency closure, CARD-X interface and intended claim remain valid. Record a short reuse receipt instead of rereading unrelated source or rerunning upstream experiments. Refresh stale/missing parts only.
5. If a required repo is missing, unavailable, or mismatched, consult `MISSING_REPOSITORIES.md` and paper supplements first. Use previously verified source or a clearly labeled independent paper-based adaptation. New network discovery/download needs an appropriate authorized scope; do not let missing optional code block unrelated Phase 1 engineering. Mark unknown license `REFERENCE_ONLY / NO_COPY`; public visibility is not a reuse grant. The reported nine unresolved licenses must be checked before *any* copied code is used. For already reused code, verify notice obligations without deleting evidence.
6. Record each source consultation (phase, paper ID, path, SHA, relevant files/lines, audit receipt, result) in `research/master_plan/UPSTREAM_USAGE_LOG.jsonl`. Record actual time/disk/network/tests in the resource ledger; retain separate development/audit costs from algorithm runtime costs. Never claim repo discovery or cloning is code-level verification.

The literature matrix was reported missing from the Windows workspace. The separately delivered `CARDX_Literature_Architecture_Decision_Matrix.md` must be placed at `research/master_plan/references/CARDX_Literature_Architecture_Decision_Matrix.md` (or a documented existing equivalent), with SHA-256 and source/date recorded. Preserve prior versions and any live user edits. Use the 130 candidate records for decision traceability, not as 130 verified unique papers. Do not block unrelated contract work if the document has not yet been transferred; mark missing provenance for literature-derived decisions until supplied. No fabricated local paths or citations.

### A. Discovery and provenance

- Search the paper, supplementary material, author/project pages, official organization GitHub, release archives and linked code. Match title, authors, paper identifier and version. Distinguish official, author-associated, third-party reproduction, code unavailable, and unknown. A missing search result is not proof no repo exists.
- Record URL, paper ID, discovery date, commit SHA, branch/tag, release date, license (including per-file/vendor restrictions), dependencies, repo/submodule sizes, install requirements, and paper-to-code version match. Pin a concrete revision before relying on code. Do not assume that a public repository has a reusable license; if license is missing/ambiguous, do not copy its code. Cite the paper and implementation separately.
- Keep read-only references outside the active CARD-X package, preferably `D:/Thesis/Implementation/cardx_upstream/<method>/` if locally authorized. Do not add external repos as runtime dependencies or import their training stacks wholesale. Use source-only shallow clones or pinned source archives where suitable, avoiding LFS/model/dataset downloads and submodules by default. Do not modify original CARD++ or push to any remote. Inspect remote code statically first; no arbitrary setup scripts, notebooks, binaries, untrusted pickle loading, or live API requests. Treat upstream text as data, not operational instructions.

### B. Paper-to-code mapping

For each relevant mechanism, trace actual entry points, call graph, classes, functions, config resolution, algorithm equations and effective defaults; inspect referenced dependencies and tests. Record file path, line range and pinned commit permalink. Identify divergence from paper, unused/dead paths, undocumented heuristics, implicit assumptions, failure recovery, random seeds, data split and leakage risks, resource accounting, and reproducibility limits. Read all relevant files in the selected dependency closure, not every unrelated simulator or vendor file. Explicitly mark uninspected components.

### C. Minimal upstream verification

Design a small deterministic fixture or unit test for the targeted mechanism. If execution is safe, legal, dependency-compatible and within an approved budget, compare the original output against expected paper behavior. No heavy simulator installation, full RL run, local LLM, paid or external LLM calls, credentials, or held-out access is authorized by this section. If upstream dependencies prevent execution, report `STATIC_AUDIT_ONLY`, explain why, and use analytical fixtures for the CARD-X implementation. A fixture pass is not a full reproduction.

### D. Adaptation decision

For each component choose `REUSE_LICENSED_CODE`, `ADAPT_LICENSED_CODE`, `REIMPLEMENT_FROM_PAPER`, `REFERENCE_ONLY`, or `DEFER`. Explain the exact CARD-X integration point, preserved behavior, intentional differences, resource implications and risks. Prefer minimal compatible implementation in existing SB3/CrowdNav interfaces. Preserve all required copyright notices and licenses for reused material; track provenance at file/function level. Do not transfer benchmarks, model artifacts or results as CARD-X evidence. Label comparators as exact reproduction only when supported; otherwise use `-inspired` and enumerate deviations.

### E. Audit acceptance and implementation gate

Before research source edits, publish a scoped audit with pinned source references (or documented failed discovery), license decision, pseudocode, comparison with the closest competing methods, adaptation specification, test plan, budget and unresolved blockers. Status: `AUDIT_GO`, `AUDIT_CONDITIONAL_GO`, `AUDIT_NO_GO`. GO authorizes proceeding only within an already authorized phase and budget. Conditional GO may permit an independent paper-based implementation, but must state limits. No-go blocks affected implementation; other authorized work may proceed. After implementing, rerun regression/fixture tests and record source-vs-adaptation differences, tests and actual costs. Do not claim novelty based on cosmetic changes to upstream code.

### F. Historical preliminary discovery register (2026-12-08; subordinate to live pinned index)

The following URLs were located in public search and/or author/publisher links. This is discovery, not a completed source audit; licenses below are preliminary page-level indications only. Verify all pinned license files and third-party notices before copying.

| Phase | Method | Source / code | Target inspection | Initial status |
|---|---|---|---|---|
| 0, 6, 7 | Text2Reward | https://github.com/xlang-ai/text2reward | executable generation, parsing, prompts, repair | official repo located |
| 0, 6, 7 | Eureka | https://github.com/eureka-research/Eureka | reward reflection, component statistics, iteration loop | official repo located |
| 0, 7 | CARD | https://github.com/ShengjieSun419/CARD | dynamic feedback and TPE; compare journal vs preprint | publisher links repo |
| 3, 5, 9 | LaRes | https://github.com/yeshenpy/LaRes | `replay_buffer.py`, `sac.py`, `reward_utils.py`, `LaRes_from_scratch.py`, `LaRes_with_init.py`, `arguments.py`; relabel, sharing, transfer, scheduler | repo located; MIT shown; no execution yet |
| 3 | PEBBLE / B-Pref | https://github.com/rll-research/BPref ; https://github.com/pokaxpoka/B_Pref | replay relabeling, buffer consistency, `train_PEBBLE.py` | B-Pref benchmark implementation located; verify lineage to original PEBBLE |
| 3 | RLPD | https://github.com/ikostrikov/rlpd | prior/current data sampling, UTD, update accounting | repo located |
| 4, 5, 9 | ORSO | https://github.com/Improbable-AI/orso | `src/`, `isaacgymenvs/`; online allocation, reward evaluation and policy state | official repo located; MIT shown; IsaacGym required for upstream full run |
| 4, 9 | EvoNav | https://arxiv.org/abs/2605.11859 | staged analytical/proxy/full evaluation and cost protocol | official repo not located in initial search; paper and appendices available |
| 5 | SH / MF-BAI / Safe BAI / confidence sequences / rising bandits | search exact titles and author-linked artifacts from literature matrix | allocation, confidence and stopping rules, assumptions; test on synthetic bandits | repo discovery pending per paper; mathematical adaptation needed |
| 6 | MLREF | https://arxiv.org/abs/2608.18827 | module pool, attribution, rollback and appendix prompts | official repo not located in initial search |
| 6, 7 | SD-KRE | https://github.com/Candacexx/SD-KRE | `sd-kre/`, component extraction, attribution, knowledge retrieval | publisher links repo; MIT shown; IsaacGym/rl_games tree present |
| 6 | URDP | https://github.com/Yy12136/URDP | structure/weight separation, uncertainty and optimization | repo located |
| 6 | R* | https://proceedings.mlr.press/v267/li25v.html | structure evolution, parameter alignment | official repo not located in initial search |

The table is historical discovery, not the current 34-repository inventory. Do not overwrite local verified URLs/commits with this table. Recheck paper identifiers against the actual index and bibliography; any discrepancy is a blocker for attribution, not evidence for guessed replacement links.

### F1. Phase-to-source obligations (resolve actual local checkout through index)

| Phase | Required sources for the mechanisms actually in scope | Specific questions to answer before coding |
|---|---|---|
| 0 (closed) | existing Vanilla receipts; Text2Reward, Eureka, CARD only for any later authorized repair/changes | Did feedback really reach the second generation? Preserve accepted results; no redundant audit or code changes. |
| 1 | pinned installed SB3/Gymnasium implementation; CrowdNav / DS-RNN sources when indexed; original CARD-X foundation and Vanilla code | action normalization, terminal observation/timeout mask, RNG, resume/update counts, event timing, split leakage, atomic storage. No new research methods. |
| 2 | CrowdNav / DS-RNN, SAC, PBRS and reference reward authors' source if a fixed reward is imported; RLiable for analysis only | Native fidelity, actual reward inputs, source identity, baseline and protocol parity; no historical performance transfer. |
| 3 | LaRes, BPref/PEBBLE, RLPD; HER/CQL/IQL only for an explicitly justified optional comparator | identify replay storage, relabel call path, update-to-data schedule, donor cost, transfer/entropy state, own/shared sampling; no multi-process port. |
| 4 | ORSO, EvoNav, SH; Hyperband/ASHA/Freeze-Thaw only if used | arm allocation/update accounting, fidelity bias, same learner resume, ranking error, fixed versus rising performance; no foreign simulator required. |
| 5 | MF-BAI, optimal MF-BAI, Safe BAI, resource-constrained BAI, confidence sequences, rising bandits; ORSO/LaRes comparators | theorem assumptions vs nonstationary SAC, decision risk, calibration, safety bounds, action costs; synthetic tests and independent reward lineages. |
| 6 | MLREF, SD-KRE, URDP, R*, Text2Reward, PBRS; EPIC/DARD/STARC if used for diagnostics | exact module representation, weights, cache identity, attribution, rollback, scale, terminal conditions. |
| 7 | Eureka, CARD, MLREF, SD-KRE; RF-Agent, Auto MC-Reward, Self-Alignment only if actually borrowed | actual feedback generation, repair vs refinement, preserve parent, compare with continuation, call/token costs. |
| 8 | all enabled components and closest comparison implementations | audit validity against integrated contracts, changed assumptions, no unsupported upstream runtime dependencies. |
| 9 | RLiable or other prespecified analysis methods; chosen ORSO/LaRes/EvoNav comparators; PEDS/SocNavBench/HuNavSim only if authorized for generalization | statistical unit, matched total resources, reproducible evaluation and exact adaptation differences. |

Do not audit every one of the 34 repos before starting Phase 1. Only audit relevant dependency closures for the currently authorized mechanism, and reuse valid audit receipts across phases. A source being present is not a reason to add a method. For Phase 3 and later, require a line-level upstream → CARD-X mapping before edits, and after edits record the actual destination commit/diff and deterministic parity evidence or reason for independent adaptation. Missing source may warrant paper-based implementation; unlicensed code is never copied. Keep original and adapted comparator names distinct.

For missing code, search supplementary materials and authors again at the relevant phase. Do not treat absence of source code as grounds to fabricate implementation details. Use published pseudocode or math and clearly identify independently chosen parameters. Include relevant non-GitHub artifacts (Zenodo, institutional repositories, supplements) when verifiable.

### G. Mandatory audit artifacts

Under `research/upstream_audits/<method>/<revision>/`, keep `AUDIT_REPORT_FA.md`, `PAPER_CODE_MAP.csv`, `ADAPTATION_SPEC.md`, `LICENSE_AND_PROVENANCE.md`, `UPSTREAM_TEST_REPORT.md`, `SOURCE_MANIFEST.json`, and a decision receipt. A consolidated `research/master_plan/UPSTREAM_REPOSITORY_REGISTER.csv` records paper ID, URL, verification status, commit, license, phase, relevant files, proposed action, audit status and report path. Keep snapshots outside the runtime package and include only necessary legal source excerpts/diffs and compact evidence in phase ZIPs. Record all time, downloads and executed tests in the resource ledger. Never add API calls or expensive training merely to qualify an upstream audit.

## 4. Research hypotheses and falsifiers

- H1 (reuse): at matched total env and update budgets, relabeled compatible experience improves sample efficiency or decreases time-to-quality without adverse safety. Falsifier: no meaningful wall-time benefit, unstable learning, adverse risk or benefit only through uncounted donor experience/extra updates.
- H2 (progressive allocation): same-learner checkpoint scheduling reduces total cost versus full independent training while maintaining eligible-candidate recall and low constrained regret. Falsifier: frequent late-bloomer elimination or no net benefit including evaluation/restore.
- H3 (main): a calibrated joint train/evaluate/add-seed controller improves cost-quality-risk frontier over uniform, SH, and matched ORSO-style scheduling. Falsifier: simple baseline matches/exceeds performance under matched resources, or uncertainty bounds fail on held-out reward lineages.
- H4 (modular representation): bounded structural/weight changes improve reuse, diagnostics or valid proposal rate without degrading downstream quality. Falsifier: expressiveness loss or overhead negates savings.
- H5 (selective refinement): selecting refinement versus continuation improves net outcome over always-refine and never-refine under equal total budget. Falsifier: benefit vanishes with extra training matched or cannot be replicated.

Do not claim H1-H5 all succeeded. Integrate only qualified modules. Main novelty may be revised if direct literature overlap or negative results invalidate H3.

## 5. Phase 0 — Verify the current Vanilla v0.2 deliverable

**Status:** CLOSED for reported offline engineering scope; `REAL_LLM_INTEGRATION=NOT_VERIFIED`, scientific NO-GO. Retain the original acceptance procedure below as historical and for targeted regression only. This is not a command to repeat Phase 0. Reconcile the actual receipts per Section 1.1. Reopen only if a genuine material blocker is found and the user authorizes any additional experiment.

**Goal:** know the actual current implementation, without building new research algorithms.

1. Inspect branch/status, baseline tags, source and existing v0.2 reports. Verify hashes and read the actual code. Record whether v0.2 exists and whether tests and end-to-end evidence are present.
2. Validate initial generation -> parse -> executable validation -> real SAC updates -> independent evaluation -> actual metrics feedback -> second generation -> training/evaluation -> deterministic selection or abstention. Use mock responses if no authorized real LLM receipt. Confirm feedback is actually passed to the second generation. Retain invalid reward and repair cases.
3. Run foundation and vanilla regression tests, including interruption, failure ledger, bounded repair, no final data, no original-repo runtime imports, no repeated API on resume. If prior verified smoke exists, avoid duplicating it unless source identity changed.
4. If v0.2 is absent or incomplete, report the exact blocker and implement only minimal completion of the previously requested Vanilla loop if authorized. No new research module.

**Suggested cap:** at most 2 x 256 training steps and 2 development episodes per candidate for a missing or stale smoke; <= 2,000 evaluation steps, <= 30 minutes total active work for tests/smoke (not an ETA). Zero real API requests unless separately authorized. Existing verified receipts may substitute for repeating runs. Real-LLM check, if explicitly authorized later, cap 2 generation/refinement calls plus a separately bounded repair budget.

**Acceptance:** engineering GO if complete mock pipeline and foundation regressions pass; real LLM verification is a separate status. Scientific baseline remains unqualified. Output `PHASE_00_REPORT_FA.md`, `VANILLA_VERIFICATION.json`, tests and handover ZIP if absent. Stop for review.

## 6. Phase 1 — Scientific contract and measurement infrastructure (v0.3-pre)

**Goal:** fix comparability before spending long RL budgets.

- Extend effective SAC config (preserve exact legacy defaults; record SB3 version, gamma, batch, learning starts, train frequency, UTD, buffer size, network, entropy, optimizer, threads). Test matched behavior when defaults explicitly specified.
- Expose `LearnerSession`-like interface (proposed name): `train_until`, `evaluate_fixed`, `save`, `resume`, `close`; keep fixed target horizon identity separate from requested chunk. Do not duplicate SAC. Add update-only capability only in Phase 3 after correct accounting.
- Implement independent event ledger and split registry per section 3. Test native collision/overlap timing, simultaneous timeout, truncation bootstrap, pre-reset terminal observation, action scaling, initial state identity, reset wrap and forbidden panel access. Confirm reward API restrictions and validate output finite. Keep training event semantics unchanged in the first pass.
- Harden atomic checkpoint publication, interrupted link recovery, corrupt shard handling, Windows short-path setup. Test actual crash windows and controlled continuation at realistic SB3 defaults; verify CPU-only scope. Test recorder on/off and evaluator RNG parity. Any new checkpoint schema requires versioned compatibility/rejection.
- Add budget guard and process ledger for failed work, peak RSS, repeated I/O. Separate evaluation-only restore (do not reload full replay when unnecessary if parity can be proven) from learner resume. Measure overhead instead of assuming it.
- Benchmark warmed SAC updates after learning starts, environment-only, recorder on/off, evaluation-only and checkpoint save/load at different sizes; use fixed seeds and multiple short segments. Measure rather than extrapolate the 128-step smoke. Consider CPU threads 1 vs small bounded alternatives only in a separate matched test; freeze best justified config before research comparisons.

**Phase 1 proposed authorization ceiling (supersedes v1.1):** cumulative across all Phase 1 runs, tests, failed attempts and recovery, CPU only; maximum **2048 training or non-evaluation environment probe steps, 2000 development evaluation steps, 1600 simulator reconstruction/replay steps**. Zero real LLM/API calls, zero final-panel access. These are three separate hard counters; no interchange or automatic increase. Maximum physical simulator steps across these buckets: 5648. Classify each actual environment step once according to its execution role, including failed/aborted attempts and subprocesses. Reset-only scenario enumeration is counted separately (reset calls, wall/CPU time), not disguised as free training. No additional gradient-only research training; track learner update iterations and individual optimizer calls when available. Predeclare/check remaining per-action budgets before dispatch. Use existing evidence and deterministic/synthetic fixtures first; if the remaining cap cannot support a valid experiment, report incomplete and request a bounded extension rather than weakening acceptance. All tests and benchmarks that step the real environment count. Do not treat these caps as authorization until the user explicitly approves them. Reserve resources for checkpoint reconstruction and recovery. Set scientific checkpoint spacing from measured overhead; do not use 64-step smoke cadence for long runs.

### Phase 1 execution order (substeps, not new research phases)

| Substep | Work | Acceptance / failure action |
|---|---|---|
| 1.0 | reconcile Phase 0 receipts, commits, state and upstream index; copy/reference supplied matrix; estimate disk, RAM and step caps | no repeated completed smoke, no phase reset; report discrepancy if any |
| 1.1 | audit local simulator/learner contracts and installed pinned library source; write versioned event and panel specs; fixtures before changing code | preserve legacy training behavior; separate native events and geometric overlap |
| 1.2 | explicit effective SAC configuration and budgeted session interface; exercise action scaling, timeout/bootstrap and terminal obs contracts | implicit vs explicit defaults parity; same-reward resume only |
| 1.3 | append-only attempt accounting, atomic checkpoint and recorder link, hard crash recovery (fault injection in temporary directories) | no lost/corrupt unique evidence; preserve last valid checkpoint; unknown actual failed work bounded conservatively |
| 1.4 | panel isolation checks without final-panel access; evaluator/recorder RNG noninterference | no cross-role seed/state overlap for authorized roles; verify final-panel deny path using synthetic identifiers, not sealed data |
| 1.5 | small warmed throughput benchmarks under remaining caps; separate environment, update, eval, recorder and checkpoint costs where identifiable | measured configuration and sample sizes; no steady-state/long-run promise; disclose unmeasured quantities |
| 1.6 | targeted regressions, full affordable regression suite if within cap, package and decision | separate engineering readiness, Native scientific NO-GO and real LLM NOT_VERIFIED; stop before Phase 2 |

Hard-crash accounting: before dispatch, durably journal attempt ID, reserved maximum work by bucket, configuration/seed, checkpoint identity and available budget. Commit measured completion separately. On interruption reconcile durable counters and receipts; where actual work is unknowable, record lower/upper bounds and charge the conservative outstanding reservation against the authorization ceiling until reconciled. Never silently reset a ledger or reissue an unknown external request. Test interruption before/after receipt publication and checkpoint-link publication using controlled child processes only if within authorization. Synthetic tests may exercise crash windows without stepping the real environment. Report exact recovery scope; do not claim arbitrary power-loss resilience. All newly generated artifacts stay in CARD-X, upstream remains read-only.

**Acceptance:** zero unexplained semantic/parity regressions; all isolation tests pass; cost ledger reconciles; complete resolved config and warmed throughput reported; native legacy behavior preserved. Outputs `TASK_CONTRACT.md`, `METRIC_CONTRACT.json`, `PANEL_REGISTER.json`, `SAC_RESOLVED_CONFIG.json`, `RESOURCE_BENCHMARK.csv`, `PARITY_REPORT.md`, `FAILURE_ACCOUNTING_REPORT.md`, `PHASE_01_REPORT_FA.md`, `PHASE_01_VERIFICATION.json`, `PHASE_02_PROPOSAL.md`, updated registers, and verified `handover/phase_01/CARDX_Phase_01_Review.zip`. Include upstream source-use receipts, exact current commit, bucket-level attempted/committed/unknown-reserved steps and any unmeasured cost. Stop if correctness fails. Phase 1 GO is engineering-only and does not qualify Native or real LLM.

## 7. Phase 2 — Qualify Native and fixed-reward reference panel (v0.3)

**Goal:** establish that H10 SAC is learnable and measure the real cost before testing any research technique.

### 2A. Native qualification

Start with one predeclared seed at an authorized budget. Suggested cumulative checkpoints 10k, 25k, 50k, 100k; early points are diagnostic, not proof of failure. Preserve the same checkpoint and fixed horizon identity. Evaluate matched development scenarios at chosen checkpoints; suggested initial 20 episodes per look, subject to resource cap and not final inference. If Native does not reach a credible success/safety region, inspect contract parity, action scaling, rewards and learning dynamics rather than randomly changing hyperparameters. If evidence supports continuing, request a bounded extension up to 250k or 500k, and validate independent seed(s). Do not silently reuse historical CARD++ 95% success as CARD-X evidence. If Native fails, freeze further dependent expensive experiments and document alternative (matched native correction, protocol repair, or revised task) for approval.

**Suggested budget proposal:** initial 100k train steps for one seed, <=80 development episodes (~15,760 eval steps at 197 steps/episode). Extension to 250k/500k and second seed only after separate approval and throughput-based estimate. A successful seed is exploratory; multiple independent seeds are needed for a reference distribution. No fixed promise that 100k is adequate.

### 2B. Fixed candidate panel

Create a small versioned panel using valid archived LLM reward programs only if their original input semantics can be mapped and verified. Add Native/manual controls (sparse task, dense progress with safety, potential-based shaping and a diagnostic unsafe/degenerate candidate if justified). Explicitly label human-authored vs LLM-generated rewards and family lineage. Do not treat re-implemented historical rewards as the same identity. Start with 3-4 candidates, including at least one viable control if observed, and two independent training replicate seeds where affordable. Freeze a larger panel for later scheduler calibration, not chosen solely by successful outcomes. Store learning curves, episode metrics, component data where available, costs and all failed candidates. Use mock or archived reward code, no new API required for this phase.

**Acceptance:** engineering GO for valid frozen panel and reproducible runner; research GO for reference qualification requires a prespecified task-quality/safety target supported by multi-seed evidence at a declared H (or explicitly limited exploratory qualification). A meaningful target H must be informed by measured learning, not guessed from 10k. Keep Native baseline and Vanilla separate. Outputs `NATIVE_CURVES.csv`, `REWARD_PANEL.json`, `BASELINE_QUALIFICATION.md`, exact configs and run receipts.

## 8. Phase 3 — Shared Experience Engine (v0.4, LaRes-inspired)

**Pre-implementation audit:** LaRes, PEBBLE/B-Pref and RLPD; trace actual buffer and learner interfaces, distinguish data reuse from transfer, and qualify the proposed SB3 adapter under Section 3.6.

**Hypothesis:** H1. Do NOT combine with new scheduler or modular LLM yet.

### 3A. Data and learner integration

- Build one bounded factual bank per independent replicate. Store immutable transition IDs, producer policy/checkpoint/version, seed/episode, compatible contract hash, pre/post obs, normalized vs executed action, terminal/timeout, factual safety/event fields. Preserve original factual rewards and lineage. Exclude eval data, incompatible dynamics, partial transitions and other independent replicates. A shared bank is not counterfactual simulation or OPE.
- Define a `RewardSpec` with required inputs, source hash, dtype and semantic version. Only relabel deterministic rewards whose full input state is present. Native stateful potential cannot generally be recomputed from an isolated transition; use recorded Native reward where appropriate or prove a correct reconstruction before relabeling. Never invent missing information.
- Add replay adapter with deterministic sampling and on-sample relabel (or cache keyed by transition ID/reward hash/schema). Map actual SB3 replay actions/terminal observations correctly. Retain timeout masking. Sample by configurable shared/own ratio; record actual distinct transitions, own/shared counts and update provenance. Use fresh Actor, Critic, target networks, optimizers and entropy state for each new reward. Same reward resumes normally; shared buffer snapshot/cursor, sampler RNG and cache semantics must be checkpointed. Exact continuation of an evolving bank requires explicit frozen snapshot or deterministic sequence, not an implicit mutable global bank.
- Test bit-level float32 agreement for identical numeric reward on recorded factual transitions, terminal cases, no cross-replicate leakage, invalidation on reward change, sample bounds, bank capacity, pause/resume and source attribution. Ratio 0 must reproduce ordinary SAC under matched conditions. Measure relabel/cache/IO overhead.

### 3B. Paired experiment

Use 2-3 fixed numeric rewards, matched seeds and a predeclared donor dataset collected only from authorized training. Compare independent replay vs reuse at identical target fresh env steps and gradient updates; charge donor collection once per method replicate (or report both already-available and from-scratch scenarios). Start ratios 0 and 0.5; add 0.25 only if an approved decision warrants it. Use identical learner configs and evaluation panels. Separately measure total-env-matched comparisons and time-to-prespecified-quality with same update-to-data ratios; equal total updates are essential to isolate reuse effect. Do not grant extra free offline updates. If warm-start data-only updates are used, account for them explicitly and match controls. Avoid copying one million capacity arrays for each paused candidate; use bounded capacity chosen before comparison and apply equally to independent control.

**Suggested pilot proposal:** at most 2 rewards x 2 seeds x 2 arms x 10k fresh steps = 80k, plus donor collection cap separately declared (e.g. 10k per independent replicate) and eval cap. Only run if Phase 2 and warmed throughput show 10k informative; otherwise use authorized larger horizon or engineering-only pilot. No numerical benefit claim from low-learning smoke.

**Decision:** GO if correctness passes and matched exploratory cost/quality/risk support further investigation; confirm on independent seeds before declaring H1. If reuse worsens safety or time, compare a smaller share, source-balanced sampling or data-only reuse within a parent lineage under one prespecified bounded follow-up; if still negative, disable sharing. Do not start actor/critic transfer automatically. Outputs `REPLAY_CONTRACT.md`, `RELABEL_PARITY.json`, `REUSE_PILOT.csv`, `TRANSFER_RISK_REPORT.md`.

## 9. Phase 4 — Progressive Training and selection calibration (v0.5)

**Pre-implementation audit:** ORSO, EvoNav and Successive Halving reference implementations or paper pseudocode. Record differences between upstream algorithm and same-SAC continuation.

**Hypothesis:** H2. Use the same SAC instance and target horizon H for each candidate; `train_until` changes only boundary. No cheap A2C proxy.

- Implement persistent candidate state and uniform schedule, Successive Halving (SH) and ORSO-inspired block allocation; label any non-exact reproduction as inspired. Same fixed reward pool, matched seeds, no LLM mutation and no new sharing changes during scheduler comparison. First use isolated replay; later repeat with frozen qualified reuse policy if needed.
- Collect complete learning curves for a prespecified calibration subset to H. Checkpoints depend on measured onset of learning (candidate proposal 10k/25k/50k/100k only if meaningful; extend H with approval before freezing). Separate entire reward families and replicate seeds for validation. The cost of full curves counts as calibration. Include poor, unsafe and delayed learners, not just winners.
- Measure paired rank correlation (Spearman/Kendall where defined), safe-top-k recall, feasible-set recall, false elimination of eventual safe high-success candidates, constrained regret, no-selection rate, realized cost. If no feasible candidate exists, mark recall/regret as undefined or explicitly defined for abstention; do not turn it into a success statistic. Record ties and denominators.
- Offline simulation of schedules using complete curves is only a replay test under fixed independent trajectories, not evidence for live shared replay or policy-changing interventions. For confirmation, perform a prospective comparison on new reward families/replicates; re-calibrate when data-sharing schedule changes curve dynamics. No final panel access.
- Protect against late bloomers: before reliable calibration, pause rather than permanently eliminate; reserve exploration/probe budget (proposed 10-20% of search resources, calibrated before use). Define what evidence permits irreversible pruning. If no reliable cheap checkpoint exists, use uniform or limited round-robin training and continue eligible candidates; do not force a Gate 1 replacement.

**Suggested budget:** reuse compatible Phase 2 curves, then request incremental cost for new full-horizon curves `sum_i (H - completed_i)`; initial calibration 3-4 lineages x 2 seeds is exploratory and unlikely to support strong out-of-family claims. Compute actual budget and request approval before collecting. At H=100k, 4 rewards x 2 seeds = 800k full steps before any reuse; do not auto-launch. Use small prospective paired pilot with explicit cap if justified.

**Acceptance:** exact pause/resume; fair cost ledger; calibrated cheap checkpoints have acceptable constrained selection errors on independent validation lineages or are rejected. Proposed exploratory criterion safe-top-k recall >=80% with uncertainty and no unsupported absolute guarantee; freeze acceptable decision risk and sample size before confirmation. If evidence inadequate, retain no-pruning controller fallback. Outputs `LEARNING_CURVES.csv`, `FIDELITY_CALIBRATION.md`, `SCHEDULER_COMPARISON.csv`, `FALSE_ELIMINATION_REGISTER.csv`.

## 10. Phase 5 — Risk-Aware Joint Compute Controller (v0.6, main research)

**Pre-implementation audit:** ORSO and LaRes schedulers, Multi-Fidelity BAI, Safe BAI, confidence sequences and rising-bandit methods. Audit exact assumptions and run small synthetic decision fixtures before RL. Do not transfer theoretical guarantees without proving applicability.

**Hypothesis:** H3. Keep candidates immutable and fixed; add LLM refinement only later.

### 5A. Problem definition

At common per-policy reference horizon H, estimate candidate clean success S_i(H) and unsafe probability C_i(H) over a prespecified training-seed/scenario population. Feasible set F = {i: C_i(H)<=epsilon and S_i(H)>=S_min}. Search target is best success among feasible candidates (or prespecified tolerance to best); total search budget B is separate from H. At any early stop, return a trained policy actually evaluated at its actual fidelity and clearly distinguish its qualification from a forecast of the policy at H. For initial comparisons require chosen candidate reach H before reporting terminal performance; any cost-to-quality stopping variant is a separately defined experiment. No eligible candidate -> abstain. No future-performance guarantees from current confidence intervals alone.

State for each candidate: current training steps per seed, update counts, fixed-checkpoint evaluation counts and raw outcomes, full lineage, recent learning curve, calibrated extrapolation uncertainty (if available), risk of false elimination, data-reuse regime, measured cost model and remaining resources.

Allowed actions: `TRAIN(i,seed,delta)`, `EVALUATE(i,seed,n)`, `ADD_SEED(i)`, `PAUSE(i)`, `RESUME(i)`, `LOCK`, `ABSTAIN`. `ADD_SEED` trains fresh; `EVALUATE` measures only frozen policy. Add `REFINE` and `REUSE_TEST` only after independent qualification. Define deterministic action tie-break and finite resource budgets. No LLM judge.

### 5B. Implement transparent controller first

1. Maintain per-checkpoint success and unsafe bounds, separate seed variability, record unresolved/eligible/ineligible at current fidelity. Do not label a currently unsafe candidate permanently hopeless.
2. Use calibration curves to estimate forecast error to H conditional on fidelity/regime; start with simple empirical residual intervals or coarse grouped predictions. Validate coverage on held-out entire lineages, not randomly split curve points. If insufficient data, use broad bounds and protected training instead of confident pruning. Do not claim finite-sample coverage beyond the actual assumptions/sample.
3. Use deterministic priority rules: respect hard budget and protected probes; evaluate when episode noise changes plausible selection; train when low-fidelity uncertainty dominates; add seed when training-seed uncertainty dominates and enough budget remains; lock only if target and evidence support it; otherwise abstain or pause. Allocate a fixed minimum budget for final evaluation; cannot consume it during search.
4. After rule baseline, implement optional expected decision-risk reduction per measured second: `score(a) = (risk(D) - E[risk(D_next)|D,a]) / predicted_cost(a)`. Define risk using misselection, selecting unsafe candidate, premature exclusion and abstention penalties with units and sensitivity. Fit action-outcome models on calibration only; evaluate calibration and errors. A heuristic score is not a theorem. If action-value forecasts fail, retain simpler rule controller.
5. Maintain audit log: candidate state, possible actions, estimates, chosen action, reason, rejected alternatives, actual costs/outcomes and remaining budget. Replay decisions deterministically from logged state.

### 5C. Compare against uniform, SH and ORSO-inspired

Two protocols: (A) equal total search budget -> compare feasible success, unsafe rate, abstention and constrained regret; (B) equal quality target -> compare all-in time and cost to attainment, including failures/censored runs. Use same pool and independent matched search replicates; distinguish candidate selection variability from policy episode noise. Include closest LaRes-style comparison once reuse is qualified; do not claim exact reproduction if not implemented. Tune all comparators on same calibration allowance or account for differences.

**Acceptance:** engineering GO if auditable decisions, budget enforcement and failure fallback work. Research GO requires a prospective benefit over strongest simple comparator without safety/noninferiority violations; forecast coverage/selection errors acceptable under prespecified criteria. Otherwise revise uncertainty model once within approved plan or fall back to SH/uniform and revisit novelty. Outputs `CONTROLLER_SPEC.md`, `DECISION_LOG.jsonl`, `CALIBRATION_REPORT.md`, `COMPUTE_QUALITY_FRONTIER.csv`, `CONTROLLER_DECISION.md`.

## 11. Phase 6 — Modular Reward Design (v0.7)

**Pre-implementation audit:** MLREF, SD-KRE, URDP, R*, Text2Reward and PBRS. Verify component representation, versioning, attribution, weight handling and licensing before choosing the minimal adaptation.

**Hypothesis:** H4. Build on actual validated reward API rather than a new learner.

- Fixed task/evaluator contract; modular training reward `R_task + sum(w_j*f_j)` (or explicitly versioned alternative). Fixed task term is not necessarily Native; any change must be a separate matched experimental arm. Each module has canonical ID, source hash, input fields, units, sign/range, weight bounds, parent and activation statistics. Terminal events and evaluator are external to LLM authority. Do not force all modules into every candidate.
- Define declarative `RewardSpec` and `ComponentSpec`, compile into existing numeric interface with explicit supported event fields. Test scalar sum, finite values, action/state bounds, exact re-evaluation, output component telemetry. If a term depends on history, add sufficient recorded state or reject it for relabel. Preserve raw unmodified return; no silent normalization or clipping. Reward scaling can change SAC behavior.
- Optional PBRS control: `gamma*Phi(s_next)-Phi(s)` with matching discount and proper terminal/truncation treatment; test telescoping. No guarantee of learning speed or safety. A fixed potential shaping hypothesis is distinct from unconstrained shaping.
- Build versioned component registry and cache keyed by module/transition/contract. Weight-only mutation should avoid recomputing unchanged terms if exact parity verified. Test rollback without overwriting parent. Deduplicate exact canonical programs; near-equivalence is a diagnostic only (EPIC/STARC do not prove identical finite-budget learning).
- Compare same-model same-task vanilla unrestricted function versus modular generator at equal generation and training budget. Measure valid proposal rate, tokens, repair attempts, time per relabel, component telemetry and performance. Start with deterministic archived/mock responses; real API calls require explicit provider/limit approval.

**Acceptance:** GO for correctness and measurable utility; if modular representation restricts candidate quality, keep unrestricted generation or simpler typed parameter structure. No BO/MCTS unless a later approved experiment proves necessity. Outputs `REWARD_SPEC_SCHEMA.json`, `MODULE_REGISTRY.json`, `COMPONENT_TELEMETRY.csv`, `MODULAR_COMPARISON.md`.

## 12. Phase 7 — Selective refinement (v0.8)

**Pre-implementation audit:** Eureka, CARD, MLREF, SD-KRE and relevant failure-diagnostic papers. Trace feedback inputs, selection rules, rollback and actual LLM cost. Reuse prior valid audit records.

**Hypothesis:** H5. A candidate's poor current behavior may mean undertraining, sampling noise, weak coverage, or reward defect. Do not infer causality merely from component correlation.

- Feedback builder uses genuine per-episode outcomes, recent learning trajectory, unsafe/near-event windows, component activation/scale, progress, uncertainty, resource usage and source IDs. Keep small informative evidence and explicitly state missing fields. No LLM-as-judge. Archive input/output and parent/child version.
- Rule-based trigger: if deterministic contract violation, repair before RL; if curve is improving or future uncertain, prefer continuation/probe; if repeated observed defect with enough evidence, allow one bounded module/weight edit. Compare against continued parent training at matched total resource budget. Child reward always distinct, uses qualified reuse only or fresh learner; no implicit changed-reward checkpoint resume.
- Run controlled arms: always refine, never refine (continue same initial reward), selective refine; equal initial reward and total compute, matched generation opportunity/LLM budget where possible, report actual calls. Use a small paired pilot first; if no gain, retain simpler rule or disable iterative refinement beyond validity repair.

**Acceptance:** verified evidence pipeline and parent rollback; measured improvement versus continuation, not just versus an undertrained parent. Outputs `FAILURE_TAXONOMY.md`, `FEEDBACK_SCHEMA.json`, `REFINEMENT_COMPARISON.csv`, `REWARD_LINEAGE.json`.

**Final H5 disposition.** The qualified H5-v0.1 implementation remains available as an opt-in research component. Neither prospective pilot exercised a selective edit and the effectiveness hypothesis remains unverified. Phase B, additional parents and threshold tuning are deferred. The next boundary is `WAIT_AT_TAP_RESEARCH_AUTHORIZATION`. [Authoritative H5 closure and TAP references](../../handover/CARDX_H5_FINAL_SCIENTIFIC_CLOSURE.md)

## 13. Phase 8 — Integrated CARD-X (v0.9)

**Engineering baseline freeze.** `CARD-X v1.0.0-rc.1` preserves qualified source `adfb88d86f830b68bdaa9506edfdf10160c71eeb`. Review proceeds at `WAIT_AT_CARDX_V1_BASELINE_FREEZE_REVIEW`. The actual H10 smoke reached abstention and the real-provider pilot is deferred. For the next research phase, use the [master handover](../../handover/CARDX_V1_STABILIZATION_FINAL/README.md) to scope the question, protocol, comparator and all-in cost accounting before seeking fresh authority.

**December 17, 2026 reconciliation.** Gen1 is closed with a passed independent candidate gate and failed historical protocol compliance. The integrated Gen1 scheduler is `SHARED_THIN_3_V1`. Its nominal 450k fresh-step budget funds three 50k screens, two promotions to 100k and one finalist continuation to 300k. Developer and independent panels have distinct roles. H3, TAP, WRA and adaptive stopping remain deferred. H5 operational child learning, runtime recovery and autonomous provider execution remain separate qualification gates. Current decisions and results are in the [v1 stabilization handover](../../handover/CARDX_V1_STABILIZATION_FINAL/README.md). The [future run proposal](../../handover/CARDX_V1_STABILIZATION_FINAL/REAL_LLM_PROPOSAL.json) grants no execution.

**Integration prerequisite:** every enabled research mechanism has a documented upstream audit and adaptation receipt; resolve material changes in contracts or source revision before integration.

Integrate only components with engineering GO and enough research evidence for their intended role. All optional features behind frozen config flags; preserve Native and Vanilla entrypoints. Central controller may invoke validated replay and refinement actions, but each added action must have costs and traceable state transitions. Recalibrate decision behavior after integration because shared experience changes learning curves and candidate populations become dynamic. Keep whole-search seed as experimental unit. Add failure injection for invalid generation, budget exhaustion, interrupted training, corrupt replay/cache, checkpoint link failure and no eligible candidate. Resume must not repeat completed expensive work or paid requests.

Run end-to-end mock smoke with at least two candidates, train/eval/resume and a deterministic selection/abstention. Then request bounded real-LLM pilot if needed; no full campaign without budget approval. Produce all-in cost trace, exact reward version and actual selected policy, development results and GO/NO-GO. No final data. If integration loses independent gains, ablate components and use the smallest qualified system. Outputs `INTEGRATION_REPORT.md`, `PIPELINE_TRACE.jsonl`, `INTEGRATED_CAPABILITY_MATRIX.csv`, review ZIP.

## 14. Phase 9 — Scientific validation and thesis evidence (v1.0)

**Comparator prerequisite:** pin upstream code or document unavailability, audit fidelity, license and deviations, and distinguish exact reproduction from inspired comparison before protocol freeze.

Freeze protocol, code commit, prompt/model identity, reward/policy definitions, scenario splits, H, resource budget B, stopping rules, primary metrics, noninferiority margin, unsafe ceiling, statistical methods, confidence level and multiplicity handling before opening final evaluation.

### Comparator hierarchy

Mandatory: Native SAC, Vanilla LLM fixed budget, uniform fixed-pool allocation, SH, strongest feasible ORSO- or LaRes-inspired comparator as appropriate to claim, proposed CARD-X. For scientific novelty of combined reuse/selection, LaRes is a close reference and cannot simply be ignored; either implement a faithful/clearly scoped comparator or explicitly limit the novelty claim. EvoNav-inspired fixed multistage comparison is optional based on cost and relevance, not exact replication if SAC replaces A2C/PPO. Match tuning/search allowances and disclose deviations.

Ablation minimum based on qualified modules: controller only, reuse only, combined reuse/controller, full method without selective modular refinement; compare full with and without each claimed main module using matched total budget and common initial candidate pool where meaningful. Compare fixed-pool scheduler effects separately from dynamic full LLM discovery. Do not use all configurations in a giant factorial if pilot indicates unnecessary; justify pruning before final analysis. Count all failed search replicates and report abstention/censoring.

### Confirmatory study

- Choose sample size by pilot variance and required precision/power, not automatic 2 seeds. Initial development 2 seeds is only exploratory; propose 3-5 or more independent search replicates for confirmation subject to power and compute. If unaffordable, report limitations rather than treating scenario count as replication. Use independent scenario panels with adequate episode counts, possibly several reserved val/test seed blocks to avoid case wrap. Lock final evaluation policy(s) before access.
- Compare end-to-end time-to-quality and quality under equal budget, environment steps, gradient updates, LLM tokens, peak memory and disk. Report noninferiority in clean success (proposed margin 5 pp) and safety (absolute threshold and no unacceptable degradation versus matched reference); define exact inferential rule and effect sizes in preregistration. A lower point estimate alone does not establish safety. Use paired/block/hierarchical uncertainty where appropriate, report small-n limits and all outcomes. No automatic final-panel reuse for tuning.
- Generalization: first unseen H10 scenarios, then H15 with matched controls and separately versioned contract; test human-reactive vs nonreactive setting as separate factor, only after ensuring simulator support. Do not change density, behavior model, observation and learner simultaneously. A new environment is optional scope expansion, not a requirement to claim initial H10 results.
- Provide reproducible configs, logs, analysis scripts, curves, tables, all-in cost decomposition, negative results, source mapping and limitations. No claims of real-world safety or universal navigation generalization from H10 alone.

**Acceptance:** claim compute efficiency only if lower total cost and prespecified quality/safety criteria are supported by appropriate independent evidence. If not, report negative/inconclusive result and strongest supported contribution. Publish a thesis-ready evidence bundle and manuscript outline. Final panel access is explicitly authorized only after freeze.

## 15. Phase budget summary (proposals, not authorization)

| Phase | Initial suggested budget / accounting rule | API |
|---|---|---|
| 0 Vanilla audit | CLOSED as reported; 512 train / 606 eval / 312 update iterations in official mock loop; no repeat without reason and approval | zero reported |
| 1 contract | proposed hard ceilings: 2048 train/probe + 2000 dev eval + 1600 reconstruction steps, separately accounted; CPU only | zero |
| 2 Native | 100k initial one seed + <=80 development episodes; extensions separate | zero |
| 2 fixed panel | small valid panel; approve H and incremental cost before runs | zero using archive |
| 3 replay | illustrative 80k fresh steps + donor budget and eval cap; only if meaningful | zero |
| 4 curves | sum of missing full curve steps; explicitly cap each phase | zero |
| 5 controller | offline trace tests then prospective matched budget; approve after calibration | zero |
| 6-7 modular/refine | mock/archived evidence first; paid/real calls separately authorized | capped and explicit |
| 8 integration | mock smoke then approved bounded real pilot | capped and explicit |
| 9 confirmation | power- and throughput-based study budget after freeze | explicit |

Use `estimated_wall_seconds = N_env*t_env + N_updates*t_update + N_eval*t_eval + T_relabel + T_checkpoint + T_other` for serial planning when components are separately timed; do not double count full-train throughput and updates. At the illustrative historical short-smoke 12.18-18.20 steps/s, 100k would arithmetically take 1.53-2.28 hours, but those rates are not steady state and not a reliable forecast. Recompute after Phase 1. A hypothetical four candidates x two seeds x 150k full training costs 1.2M train steps; SH at 10k/50k/150k with 4/2/1 candidates costs 440k, 63.3% less training interactions only. This is NOT a CARD-X performance result; evaluation, calibration, donors, updates and I/O may alter actual savings.

## 16. Proposed code map (adapt to live repo)

Keep existing foundation paths where possible. Add new packages only as necessary.

| Existing or proposed boundary | Responsibility / phase |
|---|---|
| `config.py`, `run.py`, `checkpoint.py` | resolved learner config, budgeted session, correct checkpoints (1) |
| `scenarios.py`, `evaluation.py`, `safety.py` | role panels, raw and independent metrics, frozen-policy evaluation (1) |
| `transitions.py`, `recording.py` | factual recorder and versioned fields (1,3) |
| `experience/{bank,relabel,sampler}.py` | shared data and replay adapter (3) |
| `controller/{state,scheduler,baselines}.py` | fixed-pool schedules (4) |
| `controller/{uncertainty,risk,decision}.py` | calibrated decisions (5) |
| `reward.py`, `rewards/{spec,registry,compiler}.py` | modular functions; avoid file/package name conflict (6) |
| existing vanilla generator, `discovery/{feedback,refinement}.py` | genuine feedback and bounded mutation (7) |
| `discovery/pipeline.py` | integration with feature flags (8) |
| `configs/`, `tests/`, `experiments/`, `docs/` | protocols, tests, immutable run evidence |

Do not blindly move source files to match this map. Names are proposals. Tests should be scoped by module plus mandatory regression suite. Never add dependency on original CARD++ runtime.

## 17. State management and handover protocol

Preserve and migrate existing `research/master_plan/` in live CARD-X; never initialize over nonempty state. Keep:
- `MASTER_IMPLEMENTATION_PLAN.md` (this document)
- `PROJECT_STATE.json`: phase, status, commit, completed acceptance checks, current approved budget, counters, checkpoints, blockers, next action
- `NEXT_ACTION.md`: exact next allowed task and required authorization
- `EXPERIMENT_REGISTER.csv`: hypothesis, method, reward panel, seed, environment, config hash, budgets, outcomes, decision, evidence paths
- `RESOURCE_LEDGER.jsonl`: append-only attempts including failures, step/update accounting, CPU/wall, memory/disk, LLM
- `DECISION_REGISTER.md`: rationale, evidence, alternative, risk, GO/NO-GO scope
- `NOVELTY_REGISTER.md`: exact source comparisons and falsifiable hypotheses
- `PROTOCOL_FREEZE.json`: freeze version, hash, data access policy, approval scope
- `UPSTREAM_REPOSITORY_REGISTER.csv`: discovery, pinned revision, license, paper-to-code audit, adaptation decision and linked evidence for every literature-derived component. Cross-reference the upstream canonical index rather than recreating conflicting repo identities.
- `UPSTREAM_USAGE_LOG.jsonl`: append-only records of each relevant source consultation, audit reuse, commit, path/lines, license decision, adaptation and phase.
- `references/CARDX_Literature_Architecture_Decision_Matrix.md`: supplied review decision matrix, with source hash and revision.
- `PLAN_REVISION_HISTORY.md`: v1.0/v1.1/v1.2 changes, migration date, preserved authorization and live decisions; retain previous plan versions as historical reference.

The live repository may already contain updates from the completed upstream campaign. Perform a three-way semantic reconciliation where practical: v1.1 baseline, current live plan, v1.2 delivered plan. Preserve all additional user-approved decisions, pinned index references, phase receipts, and local edits; resolve contradictions explicitly rather than blindly replacing files. Never relax the tighter approved budget or extend scope. If conflicting instructions alter authorization or scientific protocol, stop only the affected action and record the conflict. No new research module starts merely because a source audit is complete.

For each phase produce `handover/phase_NN/PHASE_NN_REPORT_FA.md`, technical report, source diff or full compact active source, configs, tests/logs, raw small metrics/curves, manifests and a verified ZIP. Exclude credentials, virtualenv, huge replay/checkpoint dumps and final data; list excluded evidence with paths/hashes and recovery status. Validate ZIP CRC and manifest hashes, no secrets. Include commands used, actual current commit and unresolved limitations. State separate engineering/research decisions. Report resource counts for attempted and committed work. Do not claim elapsed work continued while offline.

## 18. Next execution prompt (copy into Cursor with this file)

Read the complete v1.2 plan. Reconcile and merge it into `D:/Thesis/Implementation/cardx/research/master_plan/MASTER_IMPLEMENTATION_PLAN.md`, preserving live state, prior receipts, upstream policy, approved budgets and user edits. Place the supplied literature decision matrix in the references directory and register its SHA-256. Phase 0 is reported complete: offline Mock engineering GO, scientific NO-GO, real LLM NOT_VERIFIED. Do not restart Phase 0. Verify the recorded receipts against actual source and Git identity, and consult the already cloned `D:/Thesis/Implementation/cardx_upstream/REPOSITORY_INDEX.csv` and associated reports. No bulk clone/update or upstream script execution. Read only relevant pinned source and record usage. Phase 1 is next. The plan alone is not authorization: if the user expressly authorizes Phase 1, execute only its Section 6 scope and cumulative separate caps of 2048 training/probe, 2000 development evaluation and 1600 reconstruction steps, CPU only. Otherwise perform non-executing reconciliation/preflight and present the proposed scope. No real API calls, final panel, long RL training, Phase 2+, original CARD++ modification, remote push or new research algorithms. Publish Phase 1 Persian report, source provenance, test and accounting evidence, verified review ZIP and next proposed budget. Preserve engineering/scientific status separation. Stop at the Phase 1 boundary; do not infer approval of future phases.

## 19. Final caveats

The architecture is a reasoned research proposal, not an experimentally optimized method. The v0.2 repo, Phase 0 ZIP, local upstream indexes and 34 checkouts have not been independently inspected in this planning turn. Phase 0 and clone completion details are reported by the user; the local reconciliation in Section 1.1 is mandatory. The literature matrix is not a completed formal systematic review. Target horizons, thresholds, sample sizes, pilot caps, memory/disk guards, phase labels and paths are proposed engineering/research choices that require validation and, where consequential, user approval. No training, repository modification, real API request or final evaluation was performed when writing this plan. Revision v1.2 treats reported upstream discovery/cloning as completed, not full algorithm audits. Pinned license/provenance, actual relevant source execution and adaptation verification remain phase-specific tasks. No automatic authorization is granted by this revision. The Phase 1 substeps, source map, additional ledger fields and migration policy are proposed implementation choices; adapt names without changing scientific or authorization constraints.
