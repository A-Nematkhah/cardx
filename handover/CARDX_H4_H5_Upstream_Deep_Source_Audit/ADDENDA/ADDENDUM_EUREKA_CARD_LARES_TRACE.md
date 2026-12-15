# Addendum — Eureka / CARD / LaRes line-level trace

Source: [Eureka CARD LaRes audit](4ded589e-b11a-4b64-a54d-31ed719b6057) (read-only). Pins unchanged.

## Confirmation

Package conclusions stand: none of the three runs a matched-budget “keep training the same reward” arm. All rewrite from training feedback (LaRes only continues elites under the old reward inside the same evolutionary run).

## Extra anchors

### Eureka `9eee428…` — `eureka/eureka.py`

- Loop `main` ~L75–336; defaults `cfg/config.yaml`: `iteration=1`, `sample=3`, `max_iterations=3000` (paper often 5×16).
- Selection: `argmax(successes)`; historical best path for final `num_eval` (~L342–393). Correlation logged, not used for pick.
- All-fail: repeat same messages (`continue`); no continue-same-reward branch.
- Fresh `train.py` per sample; no checkpoint resume.

### CARD `6e1df1c…`

- Validity: `env_is_valid` one reset/step; blind retry ≤ `max_try_num` (traceback not fed to LLM).
- Step 0 writes query pickle only (no train); step >0 always `train_and_eval` fresh SAC/PPO (`train_max_steps=1e6` MetaWorld).
- Trajectory preference check (`correct_rate` ≥ 0.8) feeds reflection text; does **not** skip training or keep prior reward.
- `reflection_num` parsed but unused; **no** final re-rank/rollback across `code_{step}/`.
- Mechanisms in code: validity repair (yes); selective component edit (prompt tips only); reward selection (missing).

### LaRes `ba7f452…`

- Elites keep reward text + nets; non-elites get new LLM reward + affine rescale to elite μ/σ (`evluate` / mutation block).
- Transfer default `buffer_transfer=0`: factual transitions kept; non-elite rewards recomputed; policy/critics/optimizers copied from best (`utils.py` Worker ~L2119–2135); `alpha_optim` not copied.
- `buffer_transfer==1`: overwrite reward slots with elite’s stored reward.
- Thompson sampling allocates env steps; does not choose reward text.
- Elite continuation ≠ H5 equal-budget comparator.

## H5 implication (unchanged)

ADOPT fresh child learner + immutable parent retention. REJECT Eureka/CARD always-rewrite loops and LaRes elite warm-start as defaults. Matched continuation remains a CARDX-required arm absent from these codebases.
