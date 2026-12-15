# Addendum — Text2Reward / PEBBLE line-level trace

Source: [Text2Reward BPref audit](3d43f30a-6dda-4755-8f23-393adc662c0b) (read-only). Pins unchanged.

## Confirmation

Prior package conclusions stand: Text2Reward has no continue/refine/rollback gate; PEBBLE in-place reward-model assumptions do not transfer to an immutable typed H5 child.

## Extra line anchors (local pins)

### Text2Reward `e7f57ef…`

- Zero-shot generate: `code_generation/single_flow/zero_shot/generation.py` `ZeroShotGenerator.generate_code` ~80–93 (fence extract; unbounded retry).
- Symbol rewrite only: `post_process/post_process.py` `RewardFunctionConverter.general_to_specific` ~23–30 (no AST validation).
- Train inject: `run_maniskill/sac.py` ~106–112 `exec` onto `compute_dense_reward`; MetaWorld analogue `run_metaworld/sac.py` ~91–97.
- Human feedback path: `interactive/human_feedback_exp.py` ~23–30; prompt `interactive/classlike_prompt/feedback_prompt.py` ~3–18 — one offline rewrite; `data/feedback_basic/` **absent** at this commit.
- Matched continue-parent budget: **MISSING**.

### PEBBLE / BPref `f3ece2e…`

- First fit boundary: `train_PEBBLE.py` ~224–254 — uniform sampling, `relabel_with_predictor`, `reset_critic`, `update_after_reset` (`reset_update`, default 100).
- Later feedback: ~258–286 — relabel again; **no** further critic/actor reset; `reset_actor` never called from `run`.
- Replay stores `reward_hat` (~293–309); true reward only for teacher labeling.
- `max_feedback` caps preference queries, not env-step matched continuation vs a child edit.

## H5 implication (unchanged)

ADAPT only: fence extract ≠ validation; if a reward target changes, any critic rebuild must be explicit and budgeted. REJECT PEBBLE in-place model updates and actor-keep-after-semantics-change for typed ModularRewardSpec children.
