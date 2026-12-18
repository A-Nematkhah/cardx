# H5 v0.1 decision

Keep the original order in `src/cardx/h5/decision.py`. Each look contains 20 paid development episodes on the same scenario-case, effective-seed and initial-state identities. The checkpoint must differ across looks and both looks must belong to the same parent and predeclared review.

1. A deterministic integrity violation holds the review. Missing, stale, inconsistent, misbound or incomparable evidence holds the review before empirical rules.
2. Latest unsafe episodes ≥16 produces `HOLD_SEVERE_UNSAFE`.
3. Latest clean successes ≥9 with unsafe episodes ≤2 produces `NO_EDIT_EMPIRICALLY_ELIGIBLE`.
4. Clean successes increasing by at least 2, unsafe episodes decreasing by at least 2, or median normalized progress increasing by at least 0.1 produces `CONTINUE_OR_DEFER_IMPROVING`.
5. In both looks require at most 2 clean successes, at most 2 unsafe episodes, at least 10 safe unsuccessful timeouts and negative normalized progress in at least half of those timeouts. Also require the parent to lack all of `progress_delta@1`, `progress_clip@1` and `goal_distance_penalty@1`. The rule returns `ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION`. Only the sealed operational transaction may enable the specific ADD of `progress_clip@1` at clip 0.25 m and weight 2.0.
6. Otherwise return `DEFER_UNRESOLVED`.

Unsafe means a native collision or positive geometric overlap count. Clean success means simulator success with zero unsafe by that definition. Normalized progress is `(initial goal distance - final goal distance) / max(initial goal distance, 1e-9)`. Negative values are valid. Available component aggregates may inform a qualitative diagnostic. They do not identify a causal reward defect. Decision receipts confer no resource or release authority.
