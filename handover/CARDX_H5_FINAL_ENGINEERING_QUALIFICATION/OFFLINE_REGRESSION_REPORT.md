# Offline and final-source regression

The complete active suite ran on executable source `40cf76b56232cb701476b1372f0982decc841316` with the qualified Windows CPython 3.10 environment and one CPU thread.

| Result | Count |
|---|---:|
| Passed | 552 |
| Failed | 0 |
| Skipped | 0 |
| Collection errors | 0 |
| New parameterized cases | 5 |
| Warnings | 8 |

Elapsed pytest time was 117.90 seconds. See [FULL_REGRESSION.txt](FULL_REGRESSION.txt). The full-suite receipt includes existing physical H10 and Shared SAC failure fixtures. Their charges are recorded in [ACTUAL_RESOURCE_ACCOUNTING.json](ACTUAL_RESOURCE_ACCOUNTING.json).

The initial focused run on the frozen baseline passed 48 H5 and integrated tests. A precommit focused run passed 52 cases and found one stale expected error-message match. The validation path now explicitly identifies the development population requirement. The final source passed the complete suite.

| Requirement | Coverage |
|---|---|
| Eligible parent, persistent deficit, integrity precedence | Existing eligibility and decision tests plus descriptive parity. |
| Improving unsuccessful parent, severe unsafe, explicit deferral and missing evidence | [OFFLINE_DECISION_PROBES.json](OFFLINE_DECISION_PROBES.json) and original integrated offline gates. |
| Checkpoint and reward mismatch, stale/future evidence and wrong units | Existing checkpoint resolution and transaction tests. New hashed-store cases reject a future settlement, wrong schedule cutoff, wrong progress units, missing paid interactions and incorrect look index. |
| Duplicate scenario identity and causality boundary | Canonical paid-window comparison, synthetic duplicate rejection and integrated future-observation guard. |
| Invalid/multiple patch input and immutable parent | Existing typed edit tests and supplemental invalid/multiple probes. |
| Child identity, donor relabel, fresh learner and sidecar | Existing H1/H2/H4 suite and the [settled live frontier](LIVE_SMOKE_RECEIPT.json). |
| Lineage interruption, tamper, stale duplicate and restart | Existing durable transaction tests, expanded completion-marker recovery test and replay journal hash comparison. |
| Three slots, no fourth, one finalist or abstain | Original H4/H2/integrated tests and [OFFLINE_ADMISSION_GATES.json](OFFLINE_ADMISSION_GATES.json). The physical smoke verified admission and the child frontier. |

[HISTORICAL_INTEGRITY.json](HISTORICAL_INTEGRITY.json) records the verified design and input ZIP manifests. The worktree diff against the frozen release contains H5 sources, targeted tests and the H5 handover and state.
