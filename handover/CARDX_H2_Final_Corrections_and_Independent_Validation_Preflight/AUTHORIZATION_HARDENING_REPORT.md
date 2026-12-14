# Authorization Hardening Report

## Scope

Narrow fail-closed helpers in `cardx.auth_seal` (+ optional `BudgetJournal(..., sealed_authorization=...)`).
Budget extension of a running sealed authorization is **unsupported** (`refuse_budget_extension`).

## Requirements covered

1. Immutable authorization digest binding (`seal_authorization` / `verify_authorization_digest`).
2. Reject modified resource ceilings without a new sealed authorization.
3. Reject unauthorized authorization-document replacement.
4. Reject historical reservation-row mutation vs sealed ceilings.
5. Journal limit inconsistencies fail closed on sealed open / reserve replay.
6. Original authorizations and historical evidence preserved (no retroactive re-auth of calibration).
7. Scheduler/runner cannot self-grant resources via extension API (explicit refusal).
8. Exhaustion fails closed (`BudgetExceeded` / cross-resource refusal).
9. Spare evaluation capacity cannot fund training (`assert_no_cross_resource_substitution`).
10. Unknown-work accounting remains conservative (see gradient reconciliation).

## Calibration status

AUTHORIZATION_COMPLIANCE remains **NONCOMPLIANT** for the completed 50k→300k calibration.
This task does **not** retroactively authorize that run.

## Negative tests

All unauthorized cases fail closed: `True`.

AUTHORIZATION_IMMUTABILITY = PASS
UNAUTHORIZED_EXTENSION_REJECTION = PASS
