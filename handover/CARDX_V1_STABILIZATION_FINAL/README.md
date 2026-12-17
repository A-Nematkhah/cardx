# CARD-X v1 stabilization handover

**Current review** · [Three-blocker qualification](qualification/README.md#three-blocker-review--18-december-2026) records the disposition at `WAIT_AT_CARDX_REAL_PROVIDER_PILOT_AUTHORIZATION`. The one-call connectivity pilot is ready for separate approval. Full real-LLM training remains `NO_GO`. The tables below preserve the earlier stabilization review at `46897cc`.

Gen1 is closed. `gen1_slot_1` reached 300,000 cumulative steps and passed independent verification with **95 clean successes, 2 unsafe episodes and 3 timeouts in 100 episodes**. Historical protocol compliance remains **FAIL**. The scientific result remains **PASS_WITH_LIMITATIONS**. This candidate result leaves H1 through H5 scientific claims unverified. [Closure](../CARDX_GEN1_FINAL_CLOSURE/) · [Verification addendum](../CARDX_GEN1_VERIFICATION_ADDENDUM/) · [Evidence recheck](EVIDENCE_INTEGRITY.json)

## Architecture and ownership

| Stage | Implementation and qualification |
|---|---|
| Task and provider | H10, CPU SAC, Task A. `integrated/external_llm_interface.py` exports the typed task and validates response provenance. Gen1 used manually attested ChatGPT. The baseline `llm.Client` is separate and does not provide integrated H4 campaign authorization or full provenance. |
| Three slots and reward identity | `h4/generation.py`, sealed JSON in `h4/integration.py`, fixed event semantics in the composer. Repairs carry the admitted executable digest. Public payloads cannot provide trusted parent metadata. H4 component cache stays OFF. |
| Shared experience | H1 uses the existing frozen Reward A donor with ratio 0.5. H4 recipient labels pass through the shared replay adapter. Historical donor costs are included analytically once. |
| Allocation | `h2/engine.py` and `integrated/live_driver.py` drive `SHARED_THIN_3_V1`. Three candidates screen at 50k, two continue to 100k and an eligible finalist continues to 300k. The maximum fresh cost is 450k. `SHARED_THIN_3_SMOKE_V1` is the 500/1,000/2,000 fixture profile. ASTRA, shared PPT, PPT-no-probe and fixed uniform policies remain reference or experimental paths. Changing the horizon requires a versioned policy update. |
| Evaluation and verification | Fresh-process evaluation stores actual scenario case, seed and reset digests in canonical rows. Native collision, geometric unsafe, native success and clean success remain separate. The finalist state machine enforces the frozen independent panel size. Policy release remains separate. |
| Generation feedback | H5's typed feedback and refinement evidence store remain available offline. The mock fixture consumes Gen1-result feedback and reaches abstention in its second generation. It uses synthetic train/evaluation receipts. The production H5 child route and autonomous next-generation dispatch remain unqualified. |
| State and recovery | `PROJECT_STATE.json` records research authorization. Per-worker `BudgetJournal` records durable attempt grants and settlements. Campaign accounting checks physical and charged limits separately. The dispatcher and worker claim operations before physical work. Candidate bindings must agree with the checkpoint cursor. The integrated scheduler rejects age-only restart until full journal reconstruction is qualified. |

H3 experimental controllers, TAP, WRA and Adaptive Generation Stopping remain deferred. The full scientific protocol and planned confirmatory comparators remain in the [research roadmap](../../research/master_plan/MASTER_IMPLEMENTATION_PLAN.md).

## Acceptance verdicts

| Criterion | Verdict | Basis |
|---|---|---|
| REPOSITORY_INTEGRITY | PASS_WITH_LIMITATIONS | Active source and historical-package diffs checked. Full verification across every ignored archive remains open. |
| HISTORICAL_EVIDENCE_INTEGRITY | PASS_WITH_LIMITATIONS | 82 hash comparisons passed within closure, verification ZIP, checkpoint, donor manifest and reward scope. |
| KNOWN_DEFECT_RECONCILIATION | PARTIAL | CX-01 through CX-16 and the earlier overlapping audit IDs preserved and cross-referenced. Additional commissioning defects and limitations recorded. |
| SOURCE_CODE_QUALITY | PASS_WITH_LIMITATIONS | Integrated fixes and test isolation implemented. Repository-wide dead code and all legacy launchers have not been comprehensively qualified. |
| ARCHITECTURE_COHERENCE | PARTIAL | Single scoped mock path. Future live provider and authoritative campaign replay are incomplete. |
| DOCUMENTATION_COHERENCE | PASS_WITH_LIMITATIONS | Current status and commands consolidated. Historical documents remain dated. |
| HANDOVER_CONSOLIDATION | PASS_WITH_LIMITATIONS | Chronological inventory indexed by Git introduction or local timestamp with available manifests. Contents of every archived package are not independently reviewed. |
| H1_INTEGRATION | PASS_WITH_LIMITATIONS | Shared replay, donor effects and faulted continuation verified in bounded CPU fixtures. No causal savings claim. |
| H2_INTEGRATION | PASS_WITH_LIMITATIONS | Frozen Thin-3 policy and eligibility verified with fixtures and archived Gen1 evidence. New integrated live run remains unverified. |
| H3_ISOLATION | PASS | Integrated admission rejects H3 activation and the proposal disables it. |
| H4_INTEGRATION | PASS_WITH_LIMITATIONS | Historical parity, typed identity, repair and relabel regressions passed. Current live capacity unverified. |
| H5_INTEGRATION | PARTIAL | Offline refinement and fixture/operational lineage separation passed. Operational H5 child training remains unavailable. |
| CONFIGURATION_INTEGRITY | PARTIAL | Activation, expiry, provider zero-call and role bounds checked. Clean install has unresolved dependency conflicts. |
| CHECKPOINT_INTEGRITY | PASS_WITH_LIMITATIONS | Historical bundle checked without deserialization. New synthetic and bounded live CPU checkpoint fixtures passed. |
| RECOVERY_CORRECTNESS | PARTIAL | Worker-level exact continuation passed. Integrated restart is blocked on reconciled campaign replay and failure settlement. |
| PROCESS_INDEPENDENCE | PARTIAL | Synthetic Windows parent-death, worker ownership and publish-fault tests passed. Whole integrated detached lifecycle remains unverified. |
| RESOURCE_ACCOUNTING | PARTIAL | Nonfinite/fractional deltas, duplicate settlement, physical totals and measured overrun behavior exercised. End-to-end failed attempt reconciliation and aggregate disk/time/CPU limits remain open. |
| TEST_SUITE_STATUS | PASS_WITH_LIMITATIONS | 529 active tests passed. Subsequent hardening passed 135 focused tests, with 37 targeted checks rerun on the final source. |
| MOCK_END_TO_END_PIPELINE | PASS_WITH_LIMITATIONS | Single and linked two-generation fixture scheduler, verification, feedback and abstention passed. No provider network calls or simulation in the fixture. |
| REAL_LLM_INTERFACE_READINESS | PARTIAL | Strict H4 envelopes and provenance types exist. Authenticated integrated provider client and charge receipts remain open. |
| REAL_LLM_CAMPAIGN_READINESS | BLOCKED | No independently authenticated grant mechanism, complete live restart/accounting qualification or clean runtime match. |

## Evidence and operator routes

- [Defect registry](DEFECT_REGISTER.csv), [cleanup manifest](CLEANUP_MANIFEST.csv), [handover index](HANDOVER_INDEX.csv) and [repository inventory](INVENTORY.md).
- [Windows runbook](RUNBOOK.md), [environment qualification](ENVIRONMENT.md) and [proposed real LLM configuration](REAL_LLM_PROPOSAL.json).
- [Engineering test scope](ENGINEERING_TEST_SCOPE.json), [actual accounting](RESOURCE_ACCOUNTING.json), [bounded validation](ENGINEERING_TEST_RESULTS.txt), [active suite](FINAL_TEST_RESULTS.txt), [focused regressions](FINAL_FOCUSED_TEST_RESULTS.txt), [final source checks](LAST_SOURCE_CHECKS.txt), [mock receipts](MOCK_PIPELINE_RECEIPT.json) and [300k policy fixture](SCIENTIFIC_POLICY_FIXTURE_RECEIPT.json).
- The implementation started from `40ad83d` on `refactor/cardx-post-h1-engineering-hardening`. The branch is `refactor/cardx-v1-stabilization`. [Git identity](GIT_IDENTITY.md).

Resume from the review evidence and the current [next action](../../research/master_plan/NEXT_ACTION.md). Before any new execution, close the campaign recovery and aggregate budget gaps, qualify the runtime and separate the real provider's approval and evidence from fixture and manual inputs.
