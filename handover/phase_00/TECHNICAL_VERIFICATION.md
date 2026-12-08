# Phase 0 technical verification

## Stable evidence set

The archived official run is the canonical Phase 0 smoke evidence. Its v0.2 review ZIP manifest, 94 committed source files, release runtime identity, two chains of request → response → source → validation → learner → independent metrics, and final development-selection receipt were verified. The local completed run agrees on reward source, candidate outcomes and feedback, but has a different runtime-source digest and separate time figures. Recomputing the stored learner rewards from both successful and diagnostic local runs gave zero float32 mismatches. Trusted binaries were hashed without deserializing for this archive check.

## Code path and recovery

| Contract | Owner | Acceptance evidence |
|---|---|---|
| Run config and mock/paid distinction | `discovery.py:238`, `discovery_config.py:34`, `llm.py:59` | Verified release manifest, fresh offline fixture, socket guard |
| Exact response and feedback | `discovery_artifacts.py:84`, `generation.py:14–67`, `discovery.py:29–64` | Parsed original archived responses and reran five probes. Rebuilt the exact second prompt from original development results |
| Controlled negative cases | `generation.py:27`, `discovery.py:40`, `discovery_artifacts.py:93` | Fresh invalid-source, repair success/exhaustion and fake-transport timeout fixtures |
| Real SAC on separate learners | `discovery.py:88`, `run.py:105`, `checkpoint.py:157` | Official 256 serialized steps and 156 optimizer iterations per candidate. Local payload and transition digests checked |
| Development outcome, feedback and selection | `evaluation.py:7`, `discovery_config.py:75–107` | Exact outcome recomputation, observed case IDs, deterministic abstention and tie-break fixture |
| Same-identity CPU resume | `checkpoint.py:122–138, 179–290`, `discovery.py:67–135, 212–235` | Fresh controlled stop at step 112, resume to step 224 and uninterrupted parity |
| Historical failure and process accounting | `discovery.py:150–185, 272–321`, `discovery_artifacts.py:55–103` | Failure receipts preserved and all successful receipt totals independently reconciled |
| Isolation | `discovery_config.py:48`, `final_eval.py:15–41` | Admission denies final role. A synthetic overlapping reservation fails before rollout. Live final panel was outside scope |

The recorder manifest lists both active and superseded shards. Training hard-limits rely on flushed recorded rows, including superseded work. Assessment gaps include unflushed work lost on process death, wall/disk/RSS enforcement during a long call, failed evaluation before its receipt, and on-disk corruption of transition shards behind a completed iteration. Completed iteration verification hashes the checkpoint payloads and the sealed summaries. Independent archive verification checked the actual shard bytes for the available local artifacts. Those checks are prerequisites for long runs, not evidence of an observed live corruption.

An ambiguous external request with a reservation is fail-closed. A completed request is reused. This verifies the client adapter through a synthetic transport only. Current settings do not qualify availability, vendor-specific request arguments, tokens or actual charge. Public literature sources in the novelty register concern future hypotheses and did not send project data to any LLM API.

## Commands executed and cost boundaries

- Inspected `git status --short --branch`, `git tag --list`, `git diff foundation-v0.1 HEAD`, Git blob bytes, and existing evidence with Git and PowerShell.
- Used `.venv-clean/Scripts/python.exe -I -B .t/phase0_tests.py` and `.venv-clean/Scripts/python.exe -I -B .t/phase0_evidence.py` with the existing CPU environment. The latter validates artifacts rather than training. The former calls pytest with `-v -p no:cacheprovider --basetemp .t/p0t`. Execution uses the installed wheel that matches current working-copy bytes. Log path identifiers were normalized in the review package.
- The 512-step limit applies to additional standalone smoke. Zero such steps were run. The requested regression suite includes multiple short learner fixtures and generated 660 test training step calls, 336 development calls and 387 reconstruction calls. The suite totals and the historical release totals describe different work.
- The first attempt to launch the audit test script occurred before the helper existed and exited before collecting tests. The first evidence check revealed end-of-line byte differences at the identity check and performed no simulator calls. After recording that finding, the revised check completed.

The audit did not reconstruct historical checkpoints by loading their binaries. It reverified historical byte integrity and recomputed replay rewards without stepping the simulator. Fresh same-runtime checkpoint behavior comes from the independent regression suite.
