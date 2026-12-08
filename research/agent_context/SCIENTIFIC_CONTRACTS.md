# CARD-X — Scientific contracts

Canonical Phase 1 engineering contracts live under `handover/phase_01/` (`TASK_CONTRACT.md`, `METRIC_CONTRACT.json`, `PANEL_REGISTER.json`, `SAC_RESOLVED_CONFIG.json`). Protocol freeze hashes them in `research/master_plan/PROTOCOL_FREEZE.json`. Do not change these silently.

## Observation

- Contract: flat `float32` vector length **116** (`observation.OBS_DIM` = 16 + 5×20).
- Layout: robot `px,py,vx,vy,gx,gy,radius`; min surface clearance; nearest distances/relatives; detected human count; up to 20 human blocks `[dx,dy,dvx,dvy,radius]` sorted by clearance, zero-padded.
- Sensor/FOV primarily affects detected count; physical blocks may include humans beyond the 5 m sensor (documented Phase 1 behavior).

## Action

- Command space: `Box([-1,1]^2)`.
- Adapter scales by `v_pref` then holonomic norm clip (`crowdnav.step`, vendored `srnn.clip_action`).
- Executed velocity may differ from the diagonal command; archives store both command and executed velocity.

## Reward

- **Native:** `CrowdSimVarNum.calc_reward` before integration; train uses circle discomfort (phase override). Success +10, collision −20, discomfort/progress shaping as vendored.
- **Numeric:** `compute_dense_reward(self, action, obs)` with `self.pre_obs`; AST whitelist in `reward.py`; finite scalar or `(scalar, component dict)`.
- Identity: SHA-256 of reward source (or native marker) inside run identity; changed reward ⇒ new identity (no silent resume).

## Transition archive

- Schema version 1; collision semantics `crowdnav-pre-integration-v1`.
- Columns: pre/next obs, action, executed velocity, simulator vs SAC reward, terminated/truncated, success/timeout/collision/overlap/clearance, scenario ids.
- Relabel: offline on active shards only; not learner-buffer injection.
- Missing for later research: component series, event ledger rows, donor/policy ids (see limitations).

## Collision, timeout, terminals

- Native collision: pre-integration surface clearance `< 0` (not swept contact).
- Timeout priority when `global_time >= time_limit - 1` (≈49 s); may mask other Native classifications.
- Adapter: success/collision → `terminated`; pure timeout → `truncated`.
- Independent unsafe (when observing): `native_collision OR post_step_overlap` (`safety.observe_event`); proxy only.

## Evaluation

- Fresh `val` environments; deterministic actor; Native task metrics plus geometric diagnostics.
- Optional `unsafe_episode` / `clean_success` when event observation enabled.
- Policy-only path: `load_frozen_model` / `validate(..., frozen=True)` avoids full reconstruction.
- Development vs final: final sealed; discovery accepts only `development` partition.

## Checkpoint / reproducibility

- Checkpoint schema **v2**: `model.zip`, `replay.pkl.gz`, `state.pkl`, `checkpoint.json`.
- Exact continuation: action prefix + interleaved NumPy RNG, simulator fingerprint, Monitor/VecEnv/gym RNGs, global RNG.
- Runtime identity includes source digests, dependency versions, RVO2 binary hash — environment drift breaks resume.
- Atomic publish: pending → stage rename → link; recovery promotes verified unlinked bundles.

## SAC

- Profiles: `legacy` (SB3 defaults) vs `explicit-sb3-2.9` (pinned kwargs; requires SB3 2.9.0).
- Vanilla discovery currently constructs `Config` without setting `sac_profile` ⇒ **legacy** unless changed under an authorized protocol.
- Device: CPU; deterministic algorithms in recorded runs.
