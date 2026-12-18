# CARD-X v1.0.0-rc.1 master handover

**`CARDX_V1_ENGINEERING_BASELINE_FROZEN`** · **`WAIT_AT_CARDX_V1_BASELINE_FREEZE_REVIEW`**

The local baseline tag is `cardx-v1.0.0-rc.1` on `refactor/cardx-v1-stabilization`. The qualified source is `adfb88d86f830b68bdaa9506edfdf10160c71eeb`. The qualification handover was committed at `ad012550c29072274ebad5e9bba59788a308293c`. The [release manifest](BASELINE_RELEASE_MANIFEST.json) records the final documentation commit, frozen configuration and runtime identities, and evidence digests. The package metadata version remains `0.2.0`.

## Supported implementation

| Stage | Frozen behavior |
| --- | --- |
| Task and learner | Flat CrowdNav H10 Task A, native ORCA/RVO2, deterministic single-environment CPU SAC, one thread. Integrated entry point is `python -B -m cardx.integrated.live_smoke`. |
| H1 shared replay | Uses the existing frozen Reward A donor bank, ratio 0.5. Candidate-specific H4 labels enter the shared-replay adapter. The live smoke recorded 128 own and 128 shared samples per batch. |
| H2 allocation | `SHARED_THIN_3_V1` screens three at 50k, advances two to 100k and continues an eligible finalist to 300k, up to 450k fresh steps. The bounded `SHARED_THIN_3_SMOKE_V1` milestones are 500, 1,000 and 2,000. The Task A development gate is at least 9 clean and at most 2 unsafe over 20 episodes. The independent panel gate is at least 56 clean and at most 4 unsafe over 100. |
| H4 rewards | Admits three typed, sealed modular reward specs with protected task events and executable identities. Separately records local mock, recorded and manually attested provenance. The component cache is off. |
| H5 feedback | Builds typed feedback and refinement lineage. The deterministic mock fixture verified its first generation and abstained in its second. Operational child learning and autonomous generation transitions remain unqualified. |
| Recovery | Workers publish checkpoints and durable settlement receipts. The controller replays settled claims and checks bundle and runtime identity. An unresolved, failed or mismatched claim stops replay and keeps the charge. |

H3 controllers, TAP, WRA and adaptive generation stopping remain deferred. Generation 2, the final held-out panel and policy release remain outside the baseline authorization. Native and Vanilla remain available through their existing entry points for their historical contracts. [Windows runbook](RUNBOOK.md) · [Foundation architecture](../../docs/ARCHITECTURE.md)

## Readiness verdicts

| Requirement | Verdict | Evidence |
| --- | --- | --- |
| ENGINEERING_BASELINE_QUALIFICATION | PASS | 547 tests passed, with zero failed, skipped or uncollected tests and eight recorded warnings. [Suite receipt](qualification/THREE_BLOCKER_FULL_TEST_SUITE.txt) |
| SOURCE_FREEZE_INTEGRITY | PASS | Frozen source, test, script, vendor and configuration paths match the qualified Git blobs. The recorded runtime binding also identifies the executable and native dependencies. [Manifest](BASELINE_RELEASE_MANIFEST.json) |
| HISTORICAL_EVIDENCE_INTEGRITY | PASS_WITH_LIMITATIONS | All 82 catalogued SHA-256 checks matched, covering the archived Gen1 closure, verification, checkpoint, donor and reward evidence. [Integrity catalog](EVIDENCE_INTEGRITY.json) |
| LIVE_SIMULATOR_INTEGRATION | PASS_WITH_LIMITATIONS | Actual H10 CPU SAC trained three H4 slots with shared replay. After 2,500 fresh training steps and five unchanged development panels, each panel recorded 0/20 clean and 17–18/20 unsafe. The controller correctly returned `THIN3_NO_ELIGIBLE_FINALIST`. [Live smoke receipt](qualification/INTEGRATED_LIVE_SMOKE_RECEIPT.json) |
| PHYSICAL_RECOVERY_QUALIFICATION | PASS_WITH_LIMITATIONS | Bounded Shared-SAC subprocess interruption and exact step-12-to-20 continuation, plus integrated settled-prefix restart after step 500. The Windows detached fixture completed after launcher exit and rejected a duplicate launch. [Physical receipt](qualification/PHYSICAL_RECOVERY_RECEIPT.json) · [Windows receipt](qualification/WINDOWS_RECEIPT.json) |
| LOCAL_LLM_INTERFACE_VALIDATION | PASS | Mock transport and recorded completions exercised provenance, admission, authorization, duplicate prevention and failure handling locally. [Local recorded receipt](qualification/LOCAL_PROVIDER_RECEIPT.json) · [Suite receipt](qualification/THREE_BLOCKER_FULL_TEST_SUITE.txt) |
| REAL_PROVIDER_PROVENANCE | NOT_VERIFIED | Researcher deferred the proposed connectivity request. [Archived proposal](qualification/PROPOSED_CONNECTIVITY_AUTHORIZATION.json) |
| AUTONOMOUS_REAL_LLM_TRAINING_QUALIFICATION | NO_GO | Hosted provenance, live eligible-finalist verification and operational next-generation training remain open. |
| SCIENTIFIC_HYPOTHESIS_CONFIRMATION | NOT_VERIFIED | The smoke verifies engineering behavior. Causal effects, safety generalization and donor-inclusive savings require matched independent evidence. |

The historical `gen1_slot_1` checkpoint at 300,000 cumulative steps passed its independent panel with **95 clean successes, 2 unsafe episodes and 3 timeouts in 100**. Historical Gen1 protocol compliance remains **`FAIL`** and the recorded scientific outcome for that candidate and panel remains `PASS_WITH_LIMITATIONS`. [Gen1 closure](../CARDX_GEN1_FINAL_CLOSURE/) · [Verification addendum](../CARDX_GEN1_VERIFICATION_ADDENDUM/) · [Verified closure archive](../CARDX_GEN1_FINAL_CLOSURE_VERIFIED_v2.zip)

## Review and next research phase

1. Review the tagged baseline and qualification receipts. Use the [runbook](RUNBOOK.md) for installation, offline mock and recorded-completion checks, metered test commands, and exact checkpoint and controller commands. Read [live state](../../research/master_plan/PROJECT_STATE.json) and the [boundary](../../research/master_plan/NEXT_ACTION.md) before granting new work.
2. Start the next research design from H10, the fixed eligibility criteria and this pinned environment. Specify a matched comparison and complete module cost accounting before any estimate of H1 or H2 benefit. For H4 and H5, predefine comparators for typed reward design and selective refinement versus continued parent training. [Research roadmap](../../research/master_plan/MASTER_IMPLEMENTATION_PLAN.md)
3. If hosted operation becomes necessary, seek a separate connectivity decision using the provider contract in the runbook. Any live learning or verification requires its own approved scope. Existing pilot and experiment grants are historical.

The tested native build differs from the original Gen1 RVO2 binary. Exact historical restore requires the original binding. Arbitrary interrupted integrated operations, live detached training, OS reboot recovery and full aggregate resource measurement remain unqualified. The [failed smoke receipt](qualification/FAILED_LIVE_SMOKE_RECEIPT.json) preserves the first attempt and its 500 charged physical training steps. The [defect register](DEFECT_REGISTER.csv), [experiment history](HISTORY.md), [handover index](HANDOVER_INDEX.csv) and [qualification receipts](qualification/README.md) locate the remaining issues and original records.
