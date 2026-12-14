# CARD-X — Master Research & Implementation Plan v1.0

**Status:** proposed execution contract, not experimental evidence.  
**Workspace:** `D:\Thesis\Implementation\cardx`  
**Research direction:** Safety-Aware Compute-Adaptive Reward Discovery for LLM-designed rewards in mobile robot navigation.  
**Primary constraint:** lower total RL computation at comparable task quality and independently measured safety.  
**Development target:** single-host, serial CPU SAC / CrowdNav H10; i7-11700H, RTX 3050 4 GB, 16 GB RAM. GPU and parallel execution are not required.

## 0. How Cursor must use this document

This is a staged implementation contract. It is NOT authorization to execute every experiment. On the first invocation, execute Phase 0 only. At the end of each phase publish a handover, decision, measured resource usage and the next proposed budget; stop at the phase boundary until the user authorizes the next phase. Routine reversible implementation decisions within an authorized phase do not require repeated approval. No paid API calls, local LLM, final held-out evaluation, long training, remote push or changes to the original CARD++ repository are authorized by this plan alone. Ask only when an actual authorization, irreversible action, or scientific protocol change is needed.

- Inspect live CARD-X before making changes. Never assume a proposed path or interface exists. The available external review package is v0.1, not v0.2. Preserve a verified snapshot and user changes before each phase. Create local phase branches and tags only when acceptance is supported.
- Keep original CARD++ read-only. Historical performance, checkpoint and dataset evidence may guide development but cannot qualify the independent CARD-X baseline without matching identity and protocol.
- Avoid unnecessary refactors and duplicate learner/simulator implementations. Build thin explicit interfaces around validated code.
- Do not silently change simulator dynamics, observation/action schema, Native reward, event timing, termination, hyperparameters or statistical endpoints. Version any scientifically meaningful change and rerun matched controls.
- Never fabricate tests, timings, paper claims or performance. Distinguish engineering PASS from research GO. Retain negative results; do not tune until a desired result appears.
- A failed optional hypothesis may be disabled and the project may proceed with a simpler alternative. A failed core correctness or isolation gate blocks dependent experiments.

## 1. Evidence and scope

Planning basis:
1. `Chapter_01_v1.0(1).docx`, sections 1-7, 1-10 to 1-16; formal systematic review explicitly incomplete.
2. `CARDX_Literature_Architecture_Decision_Matrix.md`: 130 candidate records (124 numbered references plus six prior-bank entries); not a verified count of unique primary studies. Use its source links and evidence levels; do not treat all articles as fully reread.
3. `CARDX_Foundation_Review_Package_v0.1.zip`: commit `1c2720e9223eee67978da26f694685cb5384badf`, 128-step Native smoke, 28 learner update iterations, one timeout evaluation episode, same-reward 45-step parity test with small model/replay settings. No qualified long-horizon Native run. The actual v0.2 deliverable is pending review.

Known v0.1 integration points (verify on live branch): `src/cardx/{run,config,checkpoint,recording,transitions,reward,evaluation,scenarios,environment,observation,safety}.py`. `run.py` constructs SB3 SAC with mostly framework defaults, uses fixed-horizon `Config.steps` and `until`, and binds the run identity to configuration and reward. `evaluation.py` currently uses val phase; `scenarios.py` has `CASE_SIZES['val']=100`, `test=500`, and five logical role labels. This is NOT evidence that all five panels are operationally isolated. `relabel_shards` computes numeric reward from recorded observations/actions, not learner replay injection. Checkpoints serialize replay and reconstruct simulator state via action prefix; exact CUDA or changed-reward restore is not verified.

## 1.1 Permanent upstream research references

Start from the pin and verification evidence in the permanent CARD-X library at
`D:\Thesis\Implementation\cardx_upstream`. Consult `D:\Thesis\Implementation\cardx_upstream\REPOSITORY_INDEX.csv` and the [research register](research/master_plan/UPSTREAM_RESEARCH_REGISTER.md)
before implementing literature-inspired components. The project-wide instructions
in [AGENTS.md](AGENTS.md) define the required source and license audit. Unavailable entries
require paper and supplement review and a documented independent adaptation when
permitted. This reference requirement grants no experiment or phase authorization.

| Phase | References to inspect before developing the applicable component |
|---|---|
| 0 — Vanilla verification | Text2Reward, Eureka, CARD and CrowdNav/DS-RNN where tracing existing provenance. Use the existing Phase 0 acceptance boundary. |
| 1 — Scientific contracts and measurement | CrowdNav, DS-RNN, Safety Gymnasium, EPIC, DARD, STARC, Confidence Sequences, RLiable. |
| 2 — Native and fixed-reward panel | CrowdNav, DS-RNN, Text2Reward, CARD, PBRS and the relevant contract and reward-distance references from Phase 1. |
| 3 — Shared Experience Engine | LaRes, PEBBLE/B-Pref, RLPD. Inspect HER, UVFA, Successor Features/GPI, CQL and IQL for any applicable comparator or reuse design. |
| 4 — Progressive Training | ORSO, EvoNav, Successive Halving, Hyperband, ASHA and Freeze-Thaw. Inspect BOHB, PBT and PB2 for any proposed comparator. |
| 5 — Risk-Aware Joint Compute Controller | Multi-Fidelity BAI, Optimal Multi-Fidelity BAI, Safe BAI, Resource-Constrained BAI, Track-and-Stop, Confidence Sequences, Stochastic Rising Bandits and ORSO. Inspect CPO/RCPO where comparing safety formulations. |
| 6 — Modular Reward Design | MLREF, SD-KRE, URDP, R*, Self-Alignment, PBRS. |
| 7 — Selective refinement | Eureka, CARD, RF-Agent, Text2Reward, REvolve, PRM4RL, Auto MC-Reward and DrEureka as applicable to the selected mechanism. |
| 8 — Integration | Applicable pinned references for each qualified component and CrowdNav/DS-RNN for environment and interface parity. |
| 9 — Scientific validation | RLiable, LaRes, ORSO, Successive Halving and EvoNav for prespecified analyses/comparators. CrowdNav/DS-RNN, SocNavBench, HuNavSim and PEDS for benchmark provenance and any separately approved transfer study. |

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

## 4. Research hypotheses and falsifiers

- H1 (reuse): at matched total env and update budgets, relabeled compatible experience improves sample efficiency or decreases time-to-quality without adverse safety. Falsifier: no meaningful wall-time benefit, unstable learning, adverse risk or benefit only through uncounted donor experience/extra updates.
- H2 (progressive allocation): same-learner checkpoint scheduling reduces total cost versus full independent training while maintaining eligible-candidate recall and low constrained regret. Falsifier: frequent late-bloomer elimination or no net benefit including evaluation/restore.
- H3 (main): a calibrated joint train/evaluate/add-seed controller improves cost-quality-risk frontier over uniform, SH, and matched ORSO-style scheduling. Falsifier: simple baseline matches/exceeds performance under matched resources, or uncertainty bounds fail on held-out reward lineages.
- H4 (modular representation): bounded structural/weight changes improve reuse, diagnostics or valid proposal rate without degrading downstream quality. Falsifier: expressiveness loss or overhead negates savings.
- H5 (selective refinement): selecting refinement versus continuation improves net outcome over always-refine and never-refine under equal total budget. Falsifier: benefit vanishes with extra training matched or cannot be replicated.

Do not claim H1-H5 all succeeded. Integrate only qualified modules. Main novelty may be revised if direct literature overlap or negative results invalidate H3.

## 5. Phase 0 — Verify the current Vanilla v0.2 deliverable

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

**Suggested cap:** 2,000-5,000 training steps total for initial benchmark/parity, <= 5,000 eval steps, no API. Additional realistic-buffer or failure tests require budget receipt and separate approval if exceeding cap. Set scientific checkpoint spacing from measured overhead; do not use 64-step smoke cadence for long runs.

**Acceptance:** zero unexplained semantic/parity regressions; all isolation tests pass; cost ledger reconciles; complete resolved config and warmed throughput reported; native legacy behavior preserved. Outputs `TASK_CONTRACT.md`, `METRIC_CONTRACT.json`, `PANEL_REGISTER.json`, `SAC_RESOLVED_CONFIG.json`, `RESOURCE_BENCHMARK.csv`, `PARITY_REPORT.md`. Stop if correctness fails.

## 7. Phase 2 — Qualify Native and fixed-reward reference panel (v0.3)

**Goal:** establish that H10 SAC is learnable and measure the real cost before testing any research technique.

### 2A. Native qualification

Start with one predeclared seed at an authorized budget. Suggested cumulative checkpoints 10k, 25k, 50k, 100k; early points are diagnostic, not proof of failure. Preserve the same checkpoint and fixed horizon identity. Evaluate matched development scenarios at chosen checkpoints; suggested initial 20 episodes per look, subject to resource cap and not final inference. If Native does not reach a credible success/safety region, inspect contract parity, action scaling, rewards and learning dynamics rather than randomly changing hyperparameters. If evidence supports continuing, request a bounded extension up to 250k or 500k, and validate independent seed(s). Do not silently reuse historical CARD++ 95% success as CARD-X evidence. If Native fails, freeze further dependent expensive experiments and document alternative (matched native correction, protocol repair, or revised task) for approval.

**Suggested budget proposal:** initial 100k train steps for one seed, <=80 development episodes (~15,760 eval steps at 197 steps/episode). Extension to 250k/500k and second seed only after separate approval and throughput-based estimate. A successful seed is exploratory; multiple independent seeds are needed for a reference distribution. No fixed promise that 100k is adequate.

### 2B. Fixed candidate panel

Create a small versioned panel using valid archived LLM reward programs only if their original input semantics can be mapped and verified. Add Native/manual controls (sparse task, dense progress with safety, potential-based shaping and a diagnostic unsafe/degenerate candidate if justified). Explicitly label human-authored vs LLM-generated rewards and family lineage. Do not treat re-implemented historical rewards as the same identity. Start with 3-4 candidates, including at least one viable control if observed, and two independent training replicate seeds where affordable. Freeze a larger panel for later scheduler calibration, not chosen solely by successful outcomes. Store learning curves, episode metrics, component data where available, costs and all failed candidates. Use mock or archived reward code, no new API required for this phase.

**Acceptance:** engineering GO for valid frozen panel and reproducible runner; research GO for reference qualification requires a prespecified task-quality/safety target supported by multi-seed evidence at a declared H (or explicitly limited exploratory qualification). A meaningful target H must be informed by measured learning, not guessed from 10k. Keep Native baseline and Vanilla separate. Outputs `NATIVE_CURVES.csv`, `REWARD_PANEL.json`, `BASELINE_QUALIFICATION.md`, exact configs and run receipts.

## 8. Phase 3 — Shared Experience Engine (v0.4, LaRes-inspired)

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

**Hypothesis:** H2. Use the same SAC instance and target horizon H for each candidate; `train_until` changes only boundary. No cheap A2C proxy.

- Implement persistent candidate state and uniform schedule, Successive Halving (SH) and ORSO-inspired block allocation; label any non-exact reproduction as inspired. Same fixed reward pool, matched seeds, no LLM mutation and no new sharing changes during scheduler comparison. First use isolated replay; later repeat with frozen qualified reuse policy if needed.
- Collect complete learning curves for a prespecified calibration subset to H. Checkpoints depend on measured onset of learning (candidate proposal 10k/25k/50k/100k only if meaningful; extend H with approval before freezing). Separate entire reward families and replicate seeds for validation. The cost of full curves counts as calibration. Include poor, unsafe and delayed learners, not just winners.
- Measure paired rank correlation (Spearman/Kendall where defined), safe-top-k recall, feasible-set recall, false elimination of eventual safe high-success candidates, constrained regret, no-selection rate, realized cost. If no feasible candidate exists, mark recall/regret as undefined or explicitly defined for abstention; do not turn it into a success statistic. Record ties and denominators.
- Offline simulation of schedules using complete curves is only a replay test under fixed independent trajectories, not evidence for live shared replay or policy-changing interventions. For confirmation, perform a prospective comparison on new reward families/replicates; re-calibrate when data-sharing schedule changes curve dynamics. No final panel access.
- Protect against late bloomers: before reliable calibration, pause rather than permanently eliminate; reserve exploration/probe budget (proposed 10-20% of search resources, calibrated before use). Define what evidence permits irreversible pruning. If no reliable cheap checkpoint exists, use uniform or limited round-robin training and continue eligible candidates; do not force a Gate 1 replacement.

**Suggested budget:** reuse compatible Phase 2 curves, then request incremental cost for new full-horizon curves `sum_i (H - completed_i)`; initial calibration 3-4 lineages x 2 seeds is exploratory and unlikely to support strong out-of-family claims. Compute actual budget and request approval before collecting. At H=100k, 4 rewards x 2 seeds = 800k full steps before any reuse; do not auto-launch. Use small prospective paired pilot with explicit cap if justified.

**Acceptance:** exact pause/resume; fair cost ledger; calibrated cheap checkpoints have acceptable constrained selection errors on independent validation lineages or are rejected. Proposed exploratory criterion safe-top-k recall >=80% with uncertainty and no unsupported absolute guarantee; freeze acceptable decision risk and sample size before confirmation. If evidence inadequate, retain no-pruning controller fallback. Outputs `LEARNING_CURVES.csv`, `FIDELITY_CALIBRATION.md`, `SCHEDULER_COMPARISON.csv`, `FALSE_ELIMINATION_REGISTER.csv`.

## 10. Phase 5 — Risk-Aware Joint Compute Controller (v0.6, main research)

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

**Hypothesis:** H4. Build on actual validated reward API rather than a new learner.

- Fixed task/evaluator contract; modular training reward `R_task + sum(w_j*f_j)` (or explicitly versioned alternative). Fixed task term is not necessarily Native; any change must be a separate matched experimental arm. Each module has canonical ID, source hash, input fields, units, sign/range, weight bounds, parent and activation statistics. Terminal events and evaluator are external to LLM authority. Do not force all modules into every candidate.
- Define declarative `RewardSpec` and `ComponentSpec`, compile into existing numeric interface with explicit supported event fields. Test scalar sum, finite values, action/state bounds, exact re-evaluation, output component telemetry. If a term depends on history, add sufficient recorded state or reject it for relabel. Preserve raw unmodified return; no silent normalization or clipping. Reward scaling can change SAC behavior.
- Optional PBRS control: `gamma*Phi(s_next)-Phi(s)` with matching discount and proper terminal/truncation treatment; test telescoping. No guarantee of learning speed or safety. A fixed potential shaping hypothesis is distinct from unconstrained shaping.
- Build versioned component registry and cache keyed by module/transition/contract. Weight-only mutation should avoid recomputing unchanged terms if exact parity verified. Test rollback without overwriting parent. Deduplicate exact canonical programs; near-equivalence is a diagnostic only (EPIC/STARC do not prove identical finite-budget learning).
- Compare same-model same-task vanilla unrestricted function versus modular generator at equal generation and training budget. Measure valid proposal rate, tokens, repair attempts, time per relabel, component telemetry and performance. Start with deterministic archived/mock responses; real API calls require explicit provider/limit approval.

**Acceptance:** GO for correctness and measurable utility; if modular representation restricts candidate quality, keep unrestricted generation or simpler typed parameter structure. No BO/MCTS unless a later approved experiment proves necessity. Outputs `REWARD_SPEC_SCHEMA.json`, `MODULE_REGISTRY.json`, `COMPONENT_TELEMETRY.csv`, `MODULAR_COMPARISON.md`.

## 12. Phase 7 — Selective refinement (v0.8)

**Hypothesis:** H5. A candidate's poor current behavior may mean undertraining, sampling noise, weak coverage, or reward defect. Do not infer causality merely from component correlation.

- Feedback builder uses genuine per-episode outcomes, recent learning trajectory, unsafe/near-event windows, component activation/scale, progress, uncertainty, resource usage and source IDs. Keep small informative evidence and explicitly state missing fields. No LLM-as-judge. Archive input/output and parent/child version.
- Rule-based trigger: if deterministic contract violation, repair before RL; if curve is improving or future uncertain, prefer continuation/probe; if repeated observed defect with enough evidence, allow one bounded module/weight edit. Compare against continued parent training at matched total resource budget. Child reward always distinct, uses qualified reuse only or fresh learner; no implicit changed-reward checkpoint resume.
- Run controlled arms: always refine, never refine (continue same initial reward), selective refine; equal initial reward and total compute, matched generation opportunity/LLM budget where possible, report actual calls. Use a small paired pilot first; if no gain, retain simpler rule or disable iterative refinement beyond validity repair.

**Acceptance:** verified evidence pipeline and parent rollback; measured improvement versus continuation, not just versus an undertrained parent. Outputs `FAILURE_TAXONOMY.md`, `FEEDBACK_SCHEMA.json`, `REFINEMENT_COMPARISON.csv`, `REWARD_LINEAGE.json`.

## 13. Phase 8 — Integrated CARD-X (v0.9)

Integrate only components with engineering GO and enough research evidence for their intended role. All optional features behind frozen config flags; preserve Native and Vanilla entrypoints. Central controller may invoke validated replay and refinement actions, but each added action must have costs and traceable state transitions. Recalibrate decision behavior after integration because shared experience changes learning curves and candidate populations become dynamic. Keep whole-search seed as experimental unit. Add failure injection for invalid generation, budget exhaustion, interrupted training, corrupt replay/cache, checkpoint link failure and no eligible candidate. Resume must not repeat completed expensive work or paid requests.

Run end-to-end mock smoke with at least two candidates, train/eval/resume and a deterministic selection/abstention. Then request bounded real-LLM pilot if needed; no full campaign without budget approval. Produce all-in cost trace, exact reward version and actual selected policy, development results and GO/NO-GO. No final data. If integration loses independent gains, ablate components and use the smallest qualified system. Outputs `INTEGRATION_REPORT.md`, `PIPELINE_TRACE.jsonl`, `INTEGRATED_CAPABILITY_MATRIX.csv`, review ZIP.

## 14. Phase 9 — Scientific validation and thesis evidence (v1.0)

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
| 0 Vanilla audit | reuse evidence; missing smoke <=512 train + 2k eval steps | zero by default |
| 1 contract | 2k-5k train + <=5k eval steps | zero |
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

Create `research/master_plan/` in live CARD-X and keep:
- `MASTER_IMPLEMENTATION_PLAN.md` (this document)
- `PROJECT_STATE.json`: phase, status, commit, completed acceptance checks, current approved budget, counters, checkpoints, blockers, next action
- `NEXT_ACTION.md`: exact next allowed task and required authorization
- `EXPERIMENT_REGISTER.csv`: hypothesis, method, reward panel, seed, environment, config hash, budgets, outcomes, decision, evidence paths
- `RESOURCE_LEDGER.jsonl`: append-only attempts including failures, step/update accounting, CPU/wall, memory/disk, LLM
- `DECISION_REGISTER.md`: rationale, evidence, alternative, risk, GO/NO-GO scope
- `NOVELTY_REGISTER.md`: exact source comparisons and falsifiable hypotheses
- `PROTOCOL_FREEZE.json`: freeze version, hash, data access policy, approval scope

For each phase produce `handover/phase_NN/PHASE_NN_REPORT_FA.md`, technical report, source diff or full compact active source, configs, tests/logs, raw small metrics/curves, manifests and a verified ZIP. Exclude credentials, virtualenv, huge replay/checkpoint dumps and final data; list excluded evidence with paths/hashes and recovery status. Validate ZIP CRC and manifest hashes, no secrets. Include commands used, actual current commit and unresolved limitations. State separate engineering/research decisions. Report resource counts for attempted and committed work. Do not claim elapsed work continued while offline.

## 18. First execution prompt (copy into Cursor with this file)

Read `research/master_plan/MASTER_IMPLEMENTATION_PLAN.md` in full. Treat it as the research roadmap, not permission to execute all phases. Work only in `D:\Thesis\Implementation\cardx`. Begin Phase 0: verify the actual Vanilla v0.2 implementation and evidence against Foundation v0.1. Create the persistent state and registers. Preserve existing code and scientific artifacts. Use verified smoke evidence or minimal offline mock smoke only within the proposed Phase 0 cap if needed. Do not run long RL training, call external LLM APIs, open final held-out scenarios or implement Phase 1+ yet. Produce a Persian Phase 0 report and a compact verified review ZIP, with actual code references, tests, costs, readiness decision and precise Phase 1 proposed budget. Stop at the phase boundary for user review. Do not invent results or treat a missing artifact as a pass. If blocked, explain exactly what is missing and complete all other safe in-scope checks.

## 19. Final caveats

The architecture is a reasoned research proposal, not an experimentally optimized method. The v0.2 repo has not been inspected in this planning turn; proposed phases must adapt to its actual implementation. The literature matrix is not a completed formal systematic review. Target horizons, thresholds, sample sizes, pilot caps, memory/disk guards, phase labels and paths are proposed engineering/research choices that require validation and, where consequential, user approval. No training, repository modification, real API request or final evaluation was performed when writing this plan.
