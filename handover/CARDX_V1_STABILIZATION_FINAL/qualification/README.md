# Final engineering qualification

The source under test is `d8681790188d60787b6f97a4b66194886c5c17cf` on `refactor/cardx-v1-stabilization`. This record supersedes the earlier stabilization verdicts where the evidence below reaches a later boundary. Gen1 remains closed at 95 clean successes, 2 unsafe episodes and 3 timeouts in 100 evaluations. Historical protocol compliance remains `FAIL`. [Gen1 verification addendum](../../CARDX_GEN1_VERIFICATION_ADDENDUM/) · [Historical integrity recheck](HISTORICAL_INTEGRITY.json)

**Real-LLM engineering pilot readiness remains `NO_GO`.** The current campaign can replay a valid settled prefix. An in-flight or failed operation with incomplete evidence stops recovery and keeps its reservation charged. A full live integrated campaign under the unchanged evaluation contract, provider authentication and physically interrupted recovery still require qualification.

## Engineering verdicts

| Requirement | Verdict | Remediation and evidence |
|---|---|---|
| CAMPAIGN_RECOVERY | PASS_WITH_LIMITATIONS | Replay ordered dispatcher claims, hash-bound worker receipts and complete journal settlements before issuing more work. Recover the exact scheduler frontier after settlement and across generations. Reject missing receipts, divergent replay, stale bindings and pending or ambiguous checkpoints. Exact replay of an interrupted physical operation requires separate reconciliation. |
| INTERRUPTION_ACCOUNTING | PASS_WITH_LIMITATIONS | Grant and worker-start markers preserve pre-start reservations. Durable journal entries retain physical bounds, charged units, committed work, update counts, wall and CPU time. Evaluation maintains the original full-panel conservative charge and records actual steps separately. Unknown work stays reserved. Hard interruption CPU and sampled disk peaks remain bounded incompletely. |
| CHECKPOINT_TRANSACTION_INTEGRITY | PASS_WITH_LIMITATIONS | Link, checkpoint, replay, sidecar marker and cursor are checked before resumed work. New outcome receipts are written within the journal reservation and their digest is stored with settlement. A published checkpoint without completed settlement remains ambiguous and blocked. |
| WINDOWS_PROCESS_INDEPENDENCE | PASS_WITH_LIMITATIONS | The detached two-generation fixture completed after the launching process exited. A duplicate launch was rejected and live status could be read from a separate process. The suite also exercises parent termination, ownership locks and durable checkpoint faults. An agent job that killed the initial detached fixture is recorded. Complete detached live-RL qualification and reboot recovery remain open. |
| CURRENT_RUNTIME_QUALIFICATION | PASS_WITH_LIMITATIONS | A clean Windows CPython 3.10.11 venv, pinned local wheels, CPU SAC, successful dependency inspection, model save/load and the final active test suite. Live campaign bindings now include source, worker, interpreter and RVO2 hashes. |
| HISTORICAL_RUNTIME_PRESERVATION | PASS | The exact historical RVO2 binary and interpreter were located in the original Python 3.10 installation. Source-tree and checkpoint implementation hashes independently matched commit `40ad83d`. Historical checkpoints and environments were left in place. |
| RVO2_COMPATIBILITY | PASS_WITH_LIMITATIONS | The new-run environment passed its own fixtures. Its RVO2 bytes differ from the historical native extension, so an exact Gen1 reproduction must use the historical binding. A cross-binary dynamics comparison or historical checkpoint load was outside this scope. |
| REPOSITORY_CLEANUP_COMPLETENESS | PASS_WITH_LIMITATIONS | Consolidated the two integrated launch paths, removed the unused controller monitor and cleaned the empty failed-download scratch directory. Historical scripts and reproducibility inputs remain indexed. Large wheel and environment directories have explicit roles. |
| DOCUMENTATION_COHERENCE | PASS | The stabilization handover remains the current entry point and links this qualification, the updated runbook and live project state. |
| FULL_FINAL_TEST_SUITE | PASS | 540 passed, zero failed, zero skipped and zero collection errors on `d868179`. Eight test warnings were retained in the [full suite receipt](FULL_FINAL_TEST_SUITE.txt). |
| MOCK_END_TO_END_PIPELINE | PASS_WITH_LIMITATIONS | Three typed slots through sealed admission, scheduler, finalist verification and feedback with deterministic workers. Bounded actual simulator tests independently exercise reward, H1, learner and checkpoint contracts. |
| MOCK_MULTI_GENERATION_PIPELINE | PASS_WITH_LIMITATIONS | The fixture verifies a first-generation candidate and applies its feedback to the second candidate set, which explicitly abstains. Durable replay is covered across generations with a synthetic journal and filesystem. |
| REAL_PROVIDER_LOCAL_INTERFACE_READINESS | PASS_WITH_LIMITATIONS | Captured response parser validates prompt and response hashes, provider IDs, model, UTC timestamp, token limits, assistant content and exact three-slot admission. Recorded provenance is explicitly local. |
| REAL_PROVIDER_LIVE_VERIFICATION | NOT_VERIFIED | No live or local LLM requests and no paid API usage. Provider-origin authentication, request reservation and verified invoice evidence remain open. |
| REAL_LLM_ENGINEERING_PILOT_READINESS | NO_GO | Live recovery with failed operations, authenticated provider grants and transport, and an integrated physical run at the frozen evaluation gate remain unqualified. |

## Execution evidence

- The final suite used 759 physical training steps, 336 evaluation steps and 399 reconstruction steps. Interrupted worker reservations raised charged bounds to 835 training and 417 reconstruction. [Actual accounting](ACTUAL_RESOURCE_ACCOUNTING.json) · [Test scope and prior reconciliation](TEST_SCOPE.json)
- [Current runtime and wheel identities](RUNTIME_RECEIPT.json), [historical runtime fingerprints](HISTORICAL_RUNTIME_RECEIPT.json).
- [Windows process receipt](WINDOWS_RECEIPT.json), [detached mock evidence](MOCK_PIPELINE_RECEIPT.json), [recorded provider receipt](LOCAL_PROVIDER_RECEIPT.json).
- [Defect history and current qualification entries](../DEFECT_REGISTER.csv), [cleanup manifest](../CLEANUP_MANIFEST.csv), [Windows commands](../RUNBOOK.md), [future provider proposal](../REAL_LLM_PROPOSAL.json).

The historic executable identity is preserved independently of the current installed environment. A historical policy was never restored to test the current code. Finalist eligibility and release remain independent decisions. H3, TAP, WRA and adaptive stopping remain disabled.
