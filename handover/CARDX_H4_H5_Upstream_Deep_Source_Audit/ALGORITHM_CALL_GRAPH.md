# Algorithm call graphs (source-traced)

Pinned commits verified locally 2026-12-15. Stages marked **MISSING** when not present in executable code. Paper-only stages labeled **PAPER_ONLY**.

## Eureka — `9eee42808b52d8abc14845d1547bfde886403ccc`

Entry: `eureka/eureka.py` `main(cfg)`

| Stage | Location | Evidence |
|---|---|---|
| Generation | `eureka.py` ~L47–L120; prompts under `eureka/utils/prompts/*.txt` | Loads `initial_system`, `initial_user`, `reward_signature`; `cfg.sample` candidates; default `cfg.iteration=1`, `sample=3` in `cfg/config.yaml` (paper often 5×16 — **default≠paper**) |
| Validation | Parse/extract code blocks ~L127–L165; TorchScript/env injection | Signature mismatch → execution_error feedback |
| RL training | Subprocess PPO with `max_iterations={cfg.max_iterations}` ~L197 | IsaacGym stack |
| Policy evaluation | TensorBoard `gt_reward` / success logs ~L229–L249 | Subsample epochs |
| Failure diagnosis | **Heuristic via prompt tips**, not a learned classifier | `code_feedback.txt` tips (near-zero success → rewrite; flat component → rescale/rewrite/discard; magnitude imbalance → rescale) |
| Refinement decision | **Fixed loop** `for iter in range(cfg.iteration)` | No continue-vs-refine arm; all-fail → repeat iteration from checkpoint ~L279–L286 |
| Reward modification | Best sample’s feedback becomes next user message ~L288–L336 | Always rewrite opportunity |
| New training | Each candidate trains anew each iteration | No “continue same reward longer” comparator in loop |
| Final selection | Track global best success ~L296–L305; `num_eval` re-eval ~L342+ | |

**Matched budget vs continue same reward:** NOT implemented in this path.

## CARD — `6e1df1c6046229501ba2be55c28526760a842e89` (REFERENCE_ONLY redistribute)

| Stage | Location | Evidence |
|---|---|---|
| Generation | `code_generation/self_reflection/generation.py` + benchmark prompts | Coder LLM |
| Validation | `env_is_valid` in `metaworld_exp_one_step.py` / `maniskill_exp_one_step.py` | Code validity |
| RL + eval | `*_exp_one_step.py` training loops | |
| Preference / introspection | Optional; `--exclude preference` branches ~L431 / ~L596 | Trajectory preference is optional module, not CARDX default |
| Reflection | `generation.py` `self_reflection` ~L115–L121; `benchmark_prompt/common_prompt.py` | Feedback → new reward; tips mirror Eureka |
| Skip RL / request new | Validity failure → regenerate; near-zero success tip says rewrite | Not a selective “continue parent” decision |
| Stopping | `--reflection_num` default 10 | Fixed schedule |

**Selective refinement vs repair/selection:** Dominantly **validity repair + iterative rewrite + selection among attempts**, not evidence-gated single local patch vs continuation.

## SD-KRE — `8179ceb6b44412b2e966ad3cef5e5d6bb8522367`

| Stage | Location | Evidence |
|---|---|---|
| Generation | `sd-kre/sd_kre.py` modular prompts ~L297–L386 | Component-structured Eureka-like loop |
| Component DB | `ComponentDatabase` init ~L284–L285; retrieval ~L428–L432 | Historical high-value snippets into prompt |
| Importance | `sd-kre/utils/component_analyzer.py` `analyze_component_importance` ~L87–L150 | **Correlational** `np.corrcoef` + **heuristic** variance/range scores — **not causal ablation** |
| RL/eval/refine | Same outer Eureka-style iteration | Fixed iterations |
| Matched continue | MISSING | |

## URDP — `d967e727d4e4ed4cf423a5347810072957b1c9b7`

| Stage | Location | Evidence |
|---|---|---|
| Generation | `URDP/URDP.py` sample loop ~L101–L145 | `cfg.sample` |
| Frequency / usefulness | `calculate_reward_frequencies`, `calculate_usefulness_scores` ~L241–L248 | LLM-agreement style screening |
| Grouping / select | `find_similar_groups` ~L285–L305 | Keep representative per group |
| Weight optimization | `BayesianWeightOptimizer` import + rounds | Nested RL evaluations; inventory previously noted ~10 optimization rounds |
| Matched continue | MISSING | Nested BO **inflates** RL cost vs single train |

**Nominal cost:** One outer Eureka-like generation × sample trainings × BO rounds — default path is **multiples** of a single full train (exact multiplier depends on `cfg` YAML; treat as high nested cost; do not adopt).

## RF-Agent — `7e99ca92d95d30eb0c639f240b5bbee0f9fc5c5d` (REFERENCE_ONLY)

| Stage | Location | Evidence |
|---|---|---|
| Tree search IRD | `RF_Agent/rfagent.py` + prompt packs | Expansion / candidate evaluation in agent loop |
| Lineage useful without full tree | Parent/child reward versions as search nodes | **ADAPT idea only:** retain parent pointer + rollback-to-parent selection; **REJECT** full MCTS/tree compute |

## LaRes — `ba7f452b7bec472854a35329394042778a71d37f`

| Stage | Location | Evidence |
|---|---|---|
| Generation / mutation | `LaRes_with_init.py` `get_reward_functions` ~L178+ | Population rewards |
| Multi-reward labeling | `evluate` stores `other_rewards` list into buffer ~L74–L107 | **Factual transitions + multi reward labels** |
| Elite mix sample | `replay_buffer.py` `sample_with_elite` / `_encode_sample_elite` | Mixes reward indices with `dynamic_weight` |
| Policy/critic transfer | `utils.py` elite actor/q load; `sac.py` KL/L2 to elite | **Policy + critics** can be constrained toward elite; not “fresh child only” |
| Optimizer state | Not cleanly snapshotted as reward-version rollback | |
| Matched continue-vs-edit | Evolutionary always-on search | MISSING as H5-style gate |

## Text2Reward — `e7f57ef…` (REFERENCE_ONLY)

Generation + human few-shot correction paths under `code_generation/` and `run_*`. Iterative improvement is human-in-the-loop / regen, not automated continue-vs-refine gate.

## PEBBLE / B-Pref — `f3ece2ec…`

| Stage | Location | Evidence |
|---|---|---|
| Reward-model update | `train_PEBBLE.py` + `reward_model.py` | Preference queries |
| Relabel | `replay_buffer.relabel_with_predictor` ~L244–L245, L283 | |
| Critic reset | `agent.reset_critic()` after unsupervised phase ~L247–L253 | |
| Applies to H5 typed child? | **No** — learned scalar reward model ≠ immutable ModularRewardSpec child |

## ORSO — `2be5e520…` (additional)

`src/train_orso_budget.py`: while `b < total_budget`, allocate iterations across reward arms (MAB). **Continue training selected rewards**; generate/replace invalid arms. Closest executable “budget allocation” cousin; not local typed patch.

## A1 / A2 / A3 — PAPER_ONLY

Call graphs exist only as paper algorithms. See `OFFICIAL_IMPLEMENTATION_DISCOVERY_REPORT.md`.

## RDA — OFFICIAL_PARTIAL

Executable call graph **MISSING** in official repo. Only frozen example rewards under `rewards/rda/*.txt`. Evolutionary VLM loop described on project page / paper only.
