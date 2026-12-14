# Fixed-Task Reward Spec Proposal

Generated: 2026-12-09T00:20:49.745957+03:30
Coefficients are **reference proposals**, not approved scientific thresholds.

## Composer

`R_total = R_fixed_task(events) + F_shaping(...)`

`R_fixed_task` lives outside generated shaping source.

```text
unsafe_event = native_collision OR geometric_overlap
if unsafe_event: return -20
if success: return +10
return 0
```

Protected transitions (`unsafe_event` or `success`): force `F_shaping = 0` so shaping cannot cancel ± terminals.

### Critique

- Strength: exposes success/collision to SAC; clear precedence.
- Risks: arbitrary magnitudes; repeated −20 on nonterminal overlap; truncate/geo mismatch.
- Does **not** guarantee safe policies or episode-level optimality.
- Remaining hacks: timeout after progress farming; oscillation outside overlap; exploiting geometry vs Native success if mis-wired (scout must use Native success for +10).

Modes preserved: `native`, `numeric_flat_v1`, new `event_aware_v1+fixed_task_v0` only as a new version.
