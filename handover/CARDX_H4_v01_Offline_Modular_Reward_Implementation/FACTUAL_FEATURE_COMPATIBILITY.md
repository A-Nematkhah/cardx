# Factual feature compatibility

Named features only (H10 indices / CanonicalEvents):
- progress: pre/post position-goal norms from obs[0:2], obs[4:6]
- stall / alignment: post velocity obs[2:4], goal obs[4:6]
- clearance: `CanonicalEvents.minimum_clearance` (not fabricated proxy)
- Protected events (unsafe OR success) suppress all shaping; unsafe (-20) precedes success (+10)
- Missing pre_obs rejected (no coerce-to-zero)
