"""Admission keys for H4 on canonical events. Never rewrite executable specs."""
from fractions import Fraction


def semantic_key(spec):
    # Decimal input semantics with exact rational arithmetic, no near-equality rule.
    coefficients = {}
    for t in spec.components:
        weight = Fraction(str(t.weight))
        if t.component in ("clearance_linear@1", "clearance_normalized@1"):
            # Negative clearance suppresses shaping. At c>=0 every legal floor is inert.
            margin = Fraction(str(t.params["margin_m"]))
            key = ("clearance_hinge", margin)
            if t.component == "clearance_normalized@1":
                weight /= margin
        else:
            key = (t.component, tuple(sorted(t.params.items())))
        coefficients[key] = coefficients.get(key, 0) + weight
    return frozenset(coefficients.items())
