# Shared Experience Architecture (Phase 3B)

## Modules (`src/cardx/experience/`)

| Module | Role |
| --- | --- |
| `bank.py` | Immutable factual bank from verified training archives; capacity-bounded; rejects eval/held-out paths and duplicates |
| `relabel.py` | `RewardSpec` + `RelabelCache` keyed by `(transition_id, reward_sha256)` |
| `sampler.py` | Deterministic `MixedSampler` with recorded actual proportions |
| `sb3_adapter.py` | `SharedReplayBuffer` + `attach_shared_replay` |
| `checkpoint_ext.py` | Optional `shared_experience.pkl` sidecar |

## Data flow

```
Training archive (transitions/) 
    → ExperienceBank (factual arrays)
         ↘
Online env steps → SB3 own buffer  → SharedReplayBuffer.sample(ratio)
         ↗ RelabelCache(float32) ↗
                    ↓
              SAC.train() gradient batch
```

## Conditions

- **A:** `shared_ratio=0` → `super().sample` (ordinary SAC).
- **B:** `shared_ratio=0.5` + frozen donor bank + fresh nets (no transfer).

## Reversibility

- Sharing is opt-in via `attach_shared_replay` / `replay_buffer_class`.
- Default `make_sac` path unchanged when overrides omitted.
- No runtime dependency on `cardx_upstream`.
