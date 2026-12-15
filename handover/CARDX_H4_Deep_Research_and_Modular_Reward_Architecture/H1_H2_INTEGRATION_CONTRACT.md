# Reuse actual CARDX source paths

Snapshot inspected: `A-Nematkhah/cardx` main `710db5c24af91a1a5ce03e34a371839b2c543f80`. Direct GitHub source retrieved (not local worktree). Required adaptations, not code changes made here:

| Actual file | Existing mechanism | H4 extension |
|---|---|---|
| src/cardx/event_reward.py | CanonicalEvents, fixed_task_reward, compose_event_aware_reward, EventAwareReward, event_aware_reward_identity hardcoded dispatch | Add explicit modular resolver/factory branch, existing legacy composer identities unchanged. |
| src/cardx/independent_panel_rewards.py | IV A–D adapters and identity functions | Reference parity, no rewriting. Existing IV-D identity payload doesn't explicitly include clearance floor and stall thresholds; new identity binds all parameters and code. Do not reinterpret old hashes. |
| src/cardx/observation.py | 116 fields, sorted human block, absolute positions | Named feature adapter, correct coordinates and actual velocity. |
| src/cardx/reward.py | restricted numeric AST compiler and _scalar_reward | Preserve legacy path; optional protected dense fallback, separate identity; reject unsupported component outputs. |
| src/cardx/experience/relabel.py | RewardSpec, event_aware_spec_for, RelabelCache hardcoded ID registry | Extend execution spec to bind modular artifact, instantiate same callable; no second replay buffer. |
| src/cardx/experience/bank.py | immutable ExperienceBank, transition_id and canonical_events | Bind component cache to bank contents and row identities. |
| src/cardx/experience/checkpoint_ext.py | publish/verify/restore shared sidecar and reward digest | Preserve exact shared restore; bind registry/spec manifests and cache policy, reject changes. |
| src/cardx/environment.py | SACEnvironment uses event-aware callable with canonical events and clean tracker | Keep existing ABI dispatch, no changes to simulator/evaluator. |
| src/cardx/run.py | _resolve_reward, _reward_and_identity, _settings, validate_checkpoint | Persist explicit modular spec identity/path and load in fresh process/validation; avoid passing as unrestricted numeric source. |
| src/cardx/h2/live_train.py | reward_spec_for, build_identity, execute_shared_segment | Route modular immutable identity through existing shared adapter and authorization; no live call now. |
| src/cardx/generation.py / discovery.py / llm.py / prompts/task.txt | Fenced Python extraction, deterministic validation, provider budget and one-code iterations | Add separate typed parser and fixed-three-slot orchestration adapter; leave Vanilla behavior intact. |

Caveat: main may lag completed local H2 closure. Before implementation read actual current HEAD and state; no overwriting or merging unrelated changes. No assumptions that isolated H3 tree is active. Preserve `H2_THIN_450K` and `SHARED_PPT_V1` as research policies. Existing external donor digest `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f`; check actual bank provenance, no retraining. Exact parity on actual frozen donor and online/offline inputs plus new-identity restore preflight mandatory before future live use. Module representation must not alter environment, reward mask, SAC, donor ratio or training authorization.
