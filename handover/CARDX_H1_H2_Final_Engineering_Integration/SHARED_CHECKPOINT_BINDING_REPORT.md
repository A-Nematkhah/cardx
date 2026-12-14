# Shared Checkpoint Binding Report

Required binding fields: search_id, candidate_id, reward_id/sha, regime, shared_ratio, donor_digest, own_replay_id, shared_sidecar_id, resource_authorization_id, absolute_committed_fidelity.

Restore rejects different donor, reward, candidate, regime, shared_ratio, or authorization id.
Existing `cardx.experience.checkpoint_ext.restore_shared_checkpoint` remains the SAC/shared sidecar authority for live resumes.
