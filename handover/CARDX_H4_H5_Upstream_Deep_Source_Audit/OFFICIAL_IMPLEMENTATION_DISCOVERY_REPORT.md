# Official implementation discovery (Priority A + additions)

Audit date: 2026-12-15. No paid APIs. No training. Serial acquisition under disk caps.

## A1. Diagnostic-Driven Refinement (`arXiv:2605.28918`)

**Verdict: PAPER_ONLY**

- Authors: Youting Wang, Yuan Tang, Bowen Liu, Xuan Liu, Dingyan Shang (independent emails on HTML).
- Searched: arXiv abs/HTML/PDF, OpenReview link in HTML, exact-title GitHub, author-name GitHub, Zenodo/OSF name search via web.
- Paper states a “supplementary release” with prompts, frozen rewards, thresholds, configs, scripts, model text, validator outcomes — **no public URL found**.
- Do not invent a repository.

### Paper-implemented mechanism summary (not code-verified)

| Stage | Paper description |
|---|---|
| Generation | LLM writes `reward_fn(obs,action,reward,terminated,truncated,info,state)` |
| Validation | Sandbox validation before use |
| Probe RL | PPO probe (`N_p`: 500 MiniGrid / 200 MuJoCo) |
| Diagnosis | Heuristics: flooding (mean shaped >0.5 & success <0.2); weak shaping (both <0.1); plateau (inactive under default 500-ep probes) |
| Refine decision | If success ≥ τ stop; else up to 3 refinement rounds |
| Full train | PPO `N_f` (3000 MiniGrid typical) |
| Matched budget | §9.5: iterative total 4500 eps vs extended one-shot/no-shaping; sparse MiniGrid favors refinement; Hopper favors more training |
| Best-of-k | Best-of-3 selection control; selection helps; iterative vs Bo3 not always statistically resolved |

**Transfer decision:** ADAPT taxonomy + matched-budget falsifier as **scientific protocol**, not as code dependency. REFERENCE_ONLY for thresholds (recalibrate on CARDX metrics).

## A2. MLREF (`arXiv:2608.18827`)

**Verdict: PAPER_ONLY**

- Author page `jk21lcl.github.io/publication/2026-08-19-mlref`: paper download only.
- Coauthor pages similarly lack a code badge.
- `github.com/daanpanis/MLRef` exists but is **empty (size 0)** and unrelated; **not** acquired as MLREF.

### Paper mechanisms (unverified in code)

Persistent named module pool; linear combination \(R=\sum w_k m_k\); reflection refinement; hybrid credit; merge with margin threshold; **rollback to previous pool** if no variant meets threshold.

Rollback scope in paper: **module pool / reward modules**. No verified statement that policy, optimizer, and replay are restored as a unit.

**Transfer decision:** ADAPT immutable component reuse/provenance (already H4). DEFER merge/rollback evolution until official code or independent reimplementation is authorized. REJECT unvalidated LLM/correlation credit scores for live pruning.

## A3. R* (PMLR v267 / ICML 2025)

**Verdict: PAPER_ONLY**

- Proceedings page and author materials: no official code.
- Author Awesome-Evolutionary-Reinforcement-Learning marks R* “Not found”.
- **Do not treat LaRes as R*** (different paper; LaRes is separately pinned).

Paper: structure population + LLM mutation + module crossover; critic population for trajectory preference labels; preference learning for parameters.

**Transfer decision:** REFERENCE_ONLY structure vs weight separation (already H4). DEFER preference critics / population evolution.

## A4. RDA (`arXiv:2606.01672`)

**Verdict: OFFICIAL_PARTIAL**

| Artifact | Status |
|---|---|
| Project page | https://nitinkamra1992.github.io/reward-design-agent/ |
| Official GitHub | https://github.com/nitinkamra1992/reward-design-agent @ `0b5c2ed…` MIT |
| Contents acquired | `rewards/rda/*.txt` (16 tasks), `index.html`, LICENSE — **videos omitted** |
| Full agent loop | **Not present** in official repo |
| Unofficial configs | BIRD `configs/methods/rda.yaml` — **not** official RDA |

Behavioral evidence → revision: paper/project describe VLM visual trajectory reports → subtask scores → revise subtasks + reward. Fixed iterations (5), multiple candidates. Not a continue-vs-refine gate.

**Transfer decision:** REFERENCE_ONLY for subtask-structured reward examples. REJECT VLM video judge dependency for CARDX H5. REJECT adopting BIRD’s RDA config as “official RDA”.

## Additional methods (≤5, mechanism-focused)

1. **ORSO** (pinned existing) — online reward **selection** under shared budget; continues training arms; closest executable “allocate compute” relative, not reward editing.
2. **BIRD / ERA-U/S** (`arXiv:2610.04364`, unofficial for third parties) — matched IRD protocol; incumbent retention unless beaten; peak own-reward checkpoint. Useful for experimental design reference only.
3. **Diagnostic paper** counted under A1 (matched budget + taxonomy) — highest relevance to H5 central question among paper-only sources.
4. **REvolve** (already in inventory, not re-audited deeply here) — human-feedback evolution; out of H5 typed-patch scope.
5. **DrEureka** — sim-to-real; out of selective refinement gate scope.

## Negative acquisition results (preserve)

- No official Diagnostic / MLREF / R* executable repositories verified.
- Empty/unrelated GitHub names must not be promoted to official status.
- RDA official release ≠ runnable framework.
