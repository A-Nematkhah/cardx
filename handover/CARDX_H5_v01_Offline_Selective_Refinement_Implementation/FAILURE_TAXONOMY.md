# Failure taxonomy

- HOLD_MISSING_OR_STALE: missing fields / stale identity
- HOLD_INCOMPARABLE_EVIDENCE: mismatched scenarios/population/reward/checkpoint
- HOLD_INTEGRITY: post-admission contract violation
- HOLD_SEVERE_UNSAFE: latest unsafe >= 16/20
- NO_EDIT_EMPIRICALLY_ELIGIBLE: do not edit
- CONTINUE_OR_DEFER_IMPROVING: descriptive improvement
- ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION: selective ADD only
- DEFER_UNRESOLVED: no trigger
- Patch rejects: no-op, duplicate, archive-only, stale evidence, mismatched parent, invalid bounds, selective mask violation
- Generation: no fourth slot; no mutate admitted generation; invalid slot not force-filled
