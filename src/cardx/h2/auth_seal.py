"""Re-export H2 authorization seals from cardx.auth_seal (avoid resources↔h2 cycles)."""
from cardx.auth_seal import (  # noqa: F401
    AuthorizationImmutabilityError,
    assert_journal_reserve_limits_match,
    assert_limits_unchanged,
    assert_no_cross_resource_substitution,
    assert_same_authorization_identity,
    canonical_authorization_digest,
    refuse_budget_extension,
    seal_authorization,
    verify_authorization_digest,
)
