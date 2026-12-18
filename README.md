# CARD-X v1.0.0-rc.1

CARD-X is a research baseline for reward design and efficient candidate search in flat CrowdNav H10. The qualified system pairs deterministic, single-environment CPU SAC with shared replay (H1), Thin-3 allocation (H2), typed modular rewards (H4), and offline feedback and refinement (H5). It runs independently of the original CARD++ checkout.

- [Master handover](handover/CARDX_V1_STABILIZATION_FINAL/README.md) for supported scope, evidence, limitations and the research roadmap.
- [Windows runbook](handover/CARDX_V1_STABILIZATION_FINAL/RUNBOOK.md) for installation, tests, mock and recorded-response modes, deferred provider configuration, and checkpoint recovery.
- [Release manifest](handover/CARDX_V1_STABILIZATION_FINAL/BASELINE_RELEASE_MANIFEST.json) for the frozen source, documentation, configuration, runtime and evidence identities.
- [Live state](research/master_plan/PROJECT_STATE.json) and [next action](research/master_plan/NEXT_ACTION.md) for execution authority.

The local baseline tag is `cardx-v1.0.0-rc.1`. Its executable source matches `adfb88d86f830b68bdaa9506edfdf10160c71eeb`, which passed 547 tests with zero failures, skips or collection errors. The review boundary is `WAIT_AT_CARDX_V1_BASELINE_FREEZE_REVIEW`. The real-provider pilot is deferred and hosted provenance remains `NOT_VERIFIED`.

## Start on Windows

Install the qualified CPython 3.10.11 x64 environment using the [pinned wheel instructions](handover/CARDX_V1_STABILIZATION_FINAL/RUNBOOK.md#installed-environment). From the repository root, an existing qualified environment can run the local mock gates:

```powershell
$python = (Resolve-Path .\.t\final-env\Scripts\python.exe).Path
$env:PYTHONPATH = (Resolve-Path .\src).Path
$review = ".t\mock-$([guid]::NewGuid().ToString('N').Substring(0,8))"
& $python -B -m cardx.integrated.live_smoke --offline-gates-only --run-root "$review\run" --evidence "$review\evidence"
```

The same module is the canonical integrated entry point. The Windows controller is `scripts/detached_launch.py integrated`. Mock gates and recorded-response validation use local fixtures. The [full regression suite](handover/CARDX_V1_STABILIZATION_FINAL/RUNBOOK.md#test-and-inspect-the-baseline) includes metered simulator work and requires a separate engineering grant.

## Research records

The archived Gen1 finalist passed its independent 100-episode gate with 95 clean successes, 2 unsafe episodes and 3 timeouts. Its historical protocol compliance remains `FAIL`. The RC smoke qualified the current simulator path through abstention. Hypothesis effects, generalization, donor-inclusive savings and autonomous real-LLM training remain unverified. [Gen1 verification](handover/CARDX_GEN1_VERIFICATION_ADDENDUM/) · [Experiment history](handover/CARDX_V1_STABILIZATION_FINAL/HISTORY.md) · [Research roadmap](research/master_plan/MASTER_IMPLEMENTATION_PLAN.md)
