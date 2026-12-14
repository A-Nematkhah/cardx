# Resource Overhead Corrections

## Causes addressed (narrow)

1. **Repeated donor-bank loading** — `load_frozen_donor_bank_only` caches the immutable bank per process; adapter `_donor_bundle` no longer reloads 300k transitions per reward_id.
2. **Authorization self-extension** — sealed journals refuse ceiling mutation/extension (fail closed).
3. **Identity / digest drift** — worker digest must match sealed experiment authorization.

## Maintained

- One active learner / serial CPU
- Immutable frozen donor
- Exact continuation + durable checkpoints
- Conservative accounting (no weakened memory guards)

## Not claimed

- No new live smoke re-run
- Residual RAM pressure from a single large bank + one learner remains; serialization of candidate switches still required at launch
