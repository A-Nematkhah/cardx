# Addendum — SD-KRE / URDP / RF-Agent line-level trace

Source: [SDKRE URDP RFAgent audit](3d0e4bcc-0112-43dd-bab7-28988bdbfa9a) (read-only). Pins unchanged.

## Confirmation

Package conclusions stand: all three use **fresh trains** (no policy checkpoint resume); no matched continue-same-reward arm. SD-KRE importance remains correlational+heuristic. RF-Agent lineage can inform lightweight parent retention without adopting UCT.

## Extra anchors

### SD-KRE `8179ceb…`

- Importance: `component_analyzer.py` ~87–197 — `|corrcoef|` weight 0.4 + heuristic variance/range/trend 0.2 each; missing → 0.5.
- `enable_counterfactual` / `component_importance_threshold` / stage max-components appear in `cfg/config_modular.yaml` but are **not read by any `.py`**.
- `get_relevant_components` sorts by mean stored score; task string ignored.
- ShadowHand overrides search `max_iterations` to 10000 / final 15000 in `sd_kre.py`.

### URDP `d967e72…`

- Nominal upper bound (defaults, no early stop, K=3 weighted): **`n_optimization_rounds=10` × 3000 × 3 = 30 fresh trains / 90,000 RL iterations**.
- `num_eval` in config is **unused**; multi-seed final eval missing.
- Early stop: 2 rounds gain ≤0.01, or unchanged BFGS weights; outer diversity stop std&lt;0.02 and range&lt;0.1.
- Disk artifact risk: early-stop can leave last weight vector, not best-round snapshot; `shutil.copy` may treat LLM string as path (`URDP.py` ~695/747).
- Prompt text vs code disagree on stop thresholds and “do not numerically optimize.”

### RF-Agent `7e99ca9…`

- Search: `rfagent_algo.py` UCT + actions `0i/1m/2m/3e/4r/5d`; ~80 sims × 500 iter (+ 5×500 final) order of magnitude, all fresh.
- **Lightweight lineage without full tree:** `MCTSNode.parent`, `path`, `reward_func`, `exec_file_path`, `reward_cur`; `elite_set` top-10; `mcts_tree.json` via `save_tree`. Rollback of a **reward file** = copy prior `exec_file_path`. UCT/`5d` not required for that.
- No policy-weight rollback.

## H5 implication (unchanged / sharpened)

- REJECT SD-KRE score pruning and unused “counterfactual” config as if implemented.
- REJECT URDP nested BO cost profile.
- ADAPT RF-Agent **parent pointer + stored reward artifact + elite list** only; REJECT full MCTS budget.
- Continue-train still MISSING in all three — CARDX must supply the equal-budget arm.
