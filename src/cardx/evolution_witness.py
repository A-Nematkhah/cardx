"""Functional comparison on explicitly scoped factual reward tuples."""
import numpy as np

from cardx.h4.composer import compose_modular_reward

NEAR_EQUIVALENCE_TOLERANCE = 0.01
NEAR_EQUIVALENCE_FRACTION = 0.95
MIN_UNPROTECTED_ROWS = 20


def diagnose(parent, child, rows, *, scope, source_environment, expected_environment):
    """Score paired factual rows. Unknown support cannot pass a development gate."""
    if scope not in ("training", "development") or source_environment != expected_environment:
        raise ValueError("Invalid witness scope or environment")
    if rows is None:
        return {"support": scope, "status": "UNKNOWN_FUNCTIONAL_INFLUENCE", "development_gate_passed": False}
    outputs = [[], []]
    activations = [{term.component: 0 for term in spec.components} for spec in (parent, child)]
    protected = 0
    for pre, action, nxt, events in rows:
        scored = [compose_modular_reward(pre, action, nxt, events, spec=spec) for spec in (parent, child)]
        if events.unsafe_event or events.success:
            if not all(value == parts["fixed_task"] == scored[0][0] for value, parts in scored):
                raise ValueError("Protected event invariance violation")
            protected += 1
            continue
        for i, (value, parts) in enumerate(scored):
            outputs[i].append(value)
            for name in activations[i]:
                activations[i][name] += int(abs(parts[f"w::{name}"]) > 1e-8)
    a, b = map(np.asarray, outputs)
    result = {"support": scope, "unprotected_rows": len(a), "protected_rows_invariant": protected,
              "component_activation_counts": {"parent": activations[0], "child": activations[1]},
              "development_gate_passed": False}
    if len(a) < MIN_UNPROTECTED_ROWS:
        return {**result, "status": "UNKNOWN_FUNCTIONAL_INFLUENCE"}
    diff = np.abs(a - b)
    p95 = float(np.quantile(diff, NEAR_EQUIVALENCE_FRACTION))
    near = bool(p95 <= NEAR_EQUIVALENCE_TOLERANCE
                and np.mean(diff <= NEAR_EQUIVALENCE_TOLERANCE) >= NEAR_EQUIVALENCE_FRACTION)
    changed = int(np.count_nonzero(~np.isclose(a, b, atol=1e-8, rtol=1e-5)))
    return {**result, "status": "NEAR_EQUIVALENT" if near else "DISTINCT_ON_AVAILABLE_SUPPORT",
            "changed_rows": changed, "changed_fraction": changed / len(a),
            "mean_absolute_difference": float(diff.mean()), "max_absolute_difference": float(diff.max()),
            "p95_absolute_difference": p95,
            "pearson": float(np.corrcoef(a, b)[0, 1]) if min(a.std(), b.std()) > 1e-12 else None,
            "development_gate_passed": scope == "development" and not near}
