# Shared engineering status (H1 prep, offline)

## Resolved / tightened offline (this session)

- Shared completeness marker now also records `reward_id`, `env_contract`, `consumer_replicate_id`, `allowed_replicate_ids` at publish time (`checkpoint_ext.publish_shared_sidecar`).
- Synthetic SharedReplayBuffer checks passed: zero-share path, 50/50 mixed batch, truncated→done 0, collision+timeout→done 1, donor digest binding.
- Regression: `tests/test_shared_experience.py` + `tests/test_post_audit_shared.py` + Reward B offline tests — **30 passed**.

## Remaining blockers (NOT claimed resolved)

1. **Shared exact continuation equality** — requires minimal authorized Shared runtime qualification with simulator.
2. **Shared child-process resource accounting** — must be demonstrated on the Shared path if children appear; silent zero forbidden.
3. **Historical incomplete 3C.1 shared checkpoints** — unsupported; not repaired.

## Non-claims

- Offline fixture success ≠ H1 scientific GO.
- Computational savings NOT_VERIFIED.
