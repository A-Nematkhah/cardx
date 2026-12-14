# Revised Candidate State Machine

Preserves Astra lifecycle: REGISTERED→ACTIVE→EVALUATION_PENDING→EVALUATED↔PAUSED→COMPLETED→LOCKED→QUALIFIED/ABSTAINED, plus RECOVERY/FAILED.

Extensions:
- Regime and donor_digest are immutable bindings on the arm.
- Shared arms cannot resume against a different donor.
- Isolated arms cannot silently become shared.
- Probe obligation remains D/SHARED_PPT specific and transactional.
