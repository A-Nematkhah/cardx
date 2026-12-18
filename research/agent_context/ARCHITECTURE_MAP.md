# CARD-X — Architecture map

See the [CARD-X v1.0.0-rc.1 master handover](../../handover/CARDX_V1_STABILIZATION_FINAL/README.md#supported-implementation) for the frozen integrated architecture and its qualification. This map indexes individual modules.

## Implemented (active `src/cardx`)

| Module | Responsibility | Key symbols |
| --- | --- | --- |
| `cli.py` | Native train/validate CLI | `main` |
| `run.py` | Fixed-horizon train/validate orchestration | `train`, `validate`, `deterministic_cpu` |
| `config.py` | Run configuration + isolation check | `Config` |
| `learner.py` | SAC profiles and constructor | `make_sac`, `explicit_sac_kwargs`, `resolved_sac` |
| `session.py` | Budget-gated session wrapper (Phase 1) | `LearnerSession` |
| `environment.py` | Gymnasium adapter, truncated timeout | `SACEnvironment`, `step_circle_gt` |
| `crowdnav.py` | Headless CrowdNav adapter, action scale | `CrowdNavEnv`, `build_config`, `make_crowdnav_env` |
| `observation.py` | Flat 116-D observation | `flatten_observation`, `OBS_DIM` |
| `safety.py` | Endpoint event contract | `observe_event`, `event_before`, `clearance` |
| `scenarios.py` | Reservations, isolation, panels | `Reservation`, `PanelRegistry`, `check_isolation` |
| `reward.py` | Numeric AST reward compiler | `compile_numeric_reward`, `_scalar_reward` |
| `recording.py` | Observer + atomic checkpoint link | `TrainingObserver`, `publish_checkpoint`, `recover_checkpoint_publication` |
| `checkpoint.py` | Exact CPU restore / frozen load | `PilotEnvironment`, `advance`, `save_checkpoint`, `restore_checkpoint`, `load_frozen_model` |
| `transitions.py` | Append-only shard archive + relabel | `TransitionRecorder`, `relabel_shards`, `SCHEMA` |
| `evaluation.py` | Independent Native validation | `evaluate` |
| `resources.py` | Cumulative attempt journal | `BudgetJournal`, `account_step` |
| `discovery.py` | Vanilla iterative loop | `discover`, `generate`, `train_and_evaluate` |
| `generation.py` / `llm.py` | Extract, probe, Mock/real client | `extract`, `validate_source`, `Client` |
| `discovery_config.py` / `discovery_artifacts.py` | Experiment config, sealed evidence, LLM budget | `Experiment`, `Budget`, `feedback`, `selection` |
| `final_eval.py` | Sealed final panel runner (operator) | `confirm` |
| `_vendor/crowd_sim/...` | Simulator dynamics + Native reward | `CrowdSimVarNum.reset/step/calc_reward` |

### Dependency sketch (implemented)

```text
cli / discovery / final_eval
  → run / session → learner(SAC) → PilotEnvironment → SACEnvironment
       → crowdnav → CrowdSimVarNum → ORCA/rvo2
       → recording ↔ transitions
       → evaluation ← scenarios
  discovery → generation → reward; llm; discovery_artifacts
  run/crowdnav → resources (when a journal reservation is active)
```

No runtime import of `cardx_upstream` or CARD++.

## Proposed (not implemented as research modules)

From the master plan diagram: shared factual bank, risk-aware controller (`TRAIN/EVALUATE/ADD_SEED`), modular reward registry, selective refinement policy, multi-fidelity calibration. These are **future phases** (3–7+), gated on Native qualification and audits.

## Configs (research settings, do not edit casually)

- Native smoke / baseline: `configs/native-h10-smoke.json`, `configs/native-baseline.json`
- Vanilla smoke / baseline / real LLM template: `configs/vanilla-*.json`
