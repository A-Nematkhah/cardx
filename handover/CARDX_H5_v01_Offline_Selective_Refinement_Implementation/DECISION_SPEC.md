# H5-v0.1 Decision Spec (frozen, uncalibrated)

Ordered priority:
1. Integrity / safety HOLD
2. Empirical eligibility (>=9 clean, <=2 unsafe /20) => NO_EDIT
3. Descriptive improvement (clean +>=2 OR unsafe ->=2 OR median progress +>=0.1) => CONTINUE_OR_DEFER
4. Narrow missing-goal trigger => ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION
5. Otherwise DEFER_UNRESOLVED

Units: episode counts out of 20; median normalized_goal_progress (unitless).
Heuristic only — not causal. Not authorization for train/release/generation.
Operational rollback ≠ equal-budget continued-parent scientific comparator.
