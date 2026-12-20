# Reproduction commands

Run from the feature worktree. The runtime environment setting is inherited by Python subprocesses. Use a fresh short scratch directory on Windows.

```powershell
$env:CARDX_EXECUTION_SCOPE = 'offline'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:CARDX_AUDIT_EVIDENCE_ROOT = (Resolve-Path ../..).Path
$physical = 'independent_shared_workers or concrete_step_and_two_instances or mid_episode_goal_change_and_motion_bounds or orca_responds_to_humans_and_ignores_robot or collision_and_success_use_original_protected_events or training_archive_reward_relabel_and_checkpoint_reconstruction or sac_environment_dispatches_modular_event_aware_abi or native_timeout_precedence_and_post_step_event or terminal_observation_bootstraps_timeout_not_terminal or zero_ratio_ordinary_sac_parity or buffer_capacity_and_wraparound or shared_samples_reach_gradient_without_extra_updates or checkpoint_interrupt_exact_continuation or shared_sac_resume_and_donor_effect or recording_preserves_training_and_checkpoint_continuation or interrupted_training_resumes_without_request_replay or native_entry_points_resume_and_validate or fresh_evaluation_gets_h15_profile_and_actual_scene_identity or h15_traits_geometry_and_seed_identity or visibility_masks_entire_policy_observation_and_keeps_h10_legacy'
../../.venv/Scripts/python.exe -m pytest -q --basetemp D:/Thesis/Implementation/cardx/.t/q11review -k "not ($physical or worker_guard_ignores_windows_venv_launcher_pair)"
```

The Windows worker guard case was run separately with read-only CIM access. The historical Reward C donor archive sample ran from the parent repository with the feature worktree's `src` configured on pytest's import path. The historical accidental legacy cases are expected to hit the enforced denial when selected under offline authority.

The production-size no-simulator probe is `scripts.probe_h15_v11_capacity`. Its `--out` must point at a fresh scratch location and its runtime scope must be offline. The one authorized physical smoke has already been consumed. The launch JSON files are argument templates for a future, independently authorized issuance after provider requalification.
