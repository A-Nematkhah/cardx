# CARD-X v1.0.0-rc.1 Windows runbook

Use the [master handover](README.md) and [release manifest](BASELINE_RELEASE_MANIFEST.json) to select the frozen source, runtime and configuration. Commands that exercise the simulator require a separate engineering grant.

## Installed environment

The qualified runtime uses Windows x64, CPython 3.10.11 with system site-packages disabled, deterministic CPU SAC and one thread. Use the existing `.t/final-env` if its binding matches the manifest. For a fresh isolated environment, obtain the local `.t/final-wheels` wheelhouse and confirm every wheel digest listed in the runtime receipt. A rebuilt native extension needs its own qualification. [Wheel and runtime identities](qualification/RUNTIME_RECEIPT.json)

```powershell
Set-Location 'D:\Thesis\Implementation\cardx'
py -3.10 -m venv .t\qual-new
$python = (Resolve-Path .\.t\qual-new\Scripts\python.exe).Path
& $python -m pip --isolated --disable-pip-version-check install --no-index --no-cache-dir --find-links .t/final-wheels --constraint requirements-win-py310.txt pyrvo2==0.0.0 numpy==1.26.4 gym==0.15.7 gymnasium==1.3.0 stable-baselines3==2.9.0 'torch==2.11.0+cu128' pytest==9.1.1 setuptools==78.1.0
& $python -m pip check
```

## Test and inspect the baseline

Run from the root with the selected interpreter. The path settings load the tagged source tree and fix CPU thread settings. The mock command uses deterministic file-backed fixtures and has no simulator or provider workload.

```powershell
$python = (Resolve-Path .\.t\final-env\Scripts\python.exe).Path
$env:PYTHONPATH = (Resolve-Path .\src).Path
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$review = ".t\mock-$([guid]::NewGuid().ToString('N').Substring(0,8))"
& $python -B -m cardx.integrated.live_smoke --offline-gates-only --run-root "$review\run" --evidence "$review\evidence"
```

The following full-suite command requires a fresh engineering grant because the tests include CPU SAC and physical simulator fixtures. Pytest clears its base directory. Use a fresh, short path.

```powershell
$testBase = ".t\pt-$([guid]::NewGuid().ToString('N').Substring(0,8))"
& $python -B -m pytest -ra -xq --basetemp $testBase -p no:cacheprovider --tb=short tests
```

The recorded run on `adfb88d` passed 547 tests. Its grant applies only to that execution. [Test scope](qualification/THREE_BLOCKER_SCOPE.json) · [Test receipt](qualification/THREE_BLOCKER_FULL_TEST_SUITE.txt)

## Verified detached fixture

Use an ordinary PowerShell terminal. The Windows launcher exits after publishing the launch receipt. A separate terminal can read the heartbeat and fixture result. An agent job can impose additional process lifetime restrictions, which occurred in an initial probe.

```powershell
$env:PYTHONPATH = (Resolve-Path .\src).Path
$python = (Resolve-Path .\.t\final-env\Scripts\python.exe).Path
$review = ".t\wf-$([guid]::NewGuid().ToString('N').Substring(0,6))"
& $python -B scripts/detached_launch.py integrated start --fixture --run-root "$review\run" --evidence "$review\evidence"
& $python -B scripts/detached_launch.py integrated status --run-root "$review\run"
Get-Content "$review\evidence\MOCK_PIPELINE_RECEIPT.json"
```

## Future authorized live controller

These are command templates for a future researcher-approved grant and exact runtime binding. The detached Windows lifecycle was tested with a file-backed fixture. The foreground integrated H10 smoke separately qualified settled-prefix recovery.

```powershell
& $python -B scripts/detached_launch.py integrated start --run-root $runRoot --evidence $evidence --authorization $grant
& $python -B scripts/detached_launch.py integrated status --run-root $runRoot --authorization $grant
& $python -B scripts/detached_launch.py integrated stop --run-root $runRoot
& $python -B scripts/detached_launch.py integrated resume --run-root $runRoot --evidence $evidence --authorization $grant
```

Stop requests take effect before the next dispatch and allow the active worker to settle. Reattach through status and the append-only worker log. Under the original unexpired grant, resume validates claim order, exact receipt digests and the latest committed checkpoint bundle. The controller rejects unresolved dispatches, failed or missing settlements and stale checkpoint bindings. Preserve those artifacts for reconciliation. Keep the original run root, append-only budget journal, authorization, checkpoint links, sidecars and worker receipts together. Confirm the writer lock is free before retrying. Restore only trusted local checkpoints. The original Gen1 artifacts require the [historical runtime binding](qualification/HISTORICAL_RUNTIME_RECEIPT.json) and their [archived recovery procedure](../CARDX_GEN1_VERIFICATION_ADDENDUM/). Arbitrary in-flight operation recovery and OS reboot survival remain unqualified.

## Recorded-response mode

```powershell
& $python -B -m cardx.integrated.external_llm_interface --export-packet .t\provider-packet
& $python -B -m cardx.integrated.external_llm_interface --recorded .t/pq27/completion.json --recorded-contract .t/pq27/contract.json
```

The paths above identify the retained local fixture. To validate a different stored response, supply its response JSON and a matching contract with `prompt`, `prompt_sha256`, `response_sha256`, `model`, `request_id`, `max_input_tokens` and `max_output_tokens`. The importer checks hashes, provider metadata, token bounds and three typed slots locally. Its receipt uses `RECORDED_COMPLETION_LOCAL_ONLY`. Store recorded inputs outside the source tree and reuse the exact prompt bytes for their contract.

## Proposed one-call provider connectivity pilot

The researcher deferred this pilot at the RC freeze. Hosted provenance remains `NOT_VERIFIED`. The [archived proposal](qualification/PROPOSED_CONNECTIVITY_AUTHORIZATION.json) identifies the intended snapshot, exact request digest, one-request limit, zero retries and zero simulator or training steps. The proposed maximum reservation was USD 0.32 under the proposal's historical pricing.

For a future pilot, set `$providerRunRoot` and `$proposal` to unused local paths. The prepare command writes the request and its unapproved proposal. Verify current availability and pricing before seeking a separate researcher approval. The approved copy at `$approval` must retain the exact proposal fields, set `approved=true` and add integer issue/expiry timestamps spanning at most one hour. Supply `OPENAI_API_KEY` through the operator environment and the approval digest independently. Keep credentials outside JSON, logs and Git.

```powershell
& $python -B -m cardx.integrated.provider_pilot --run-root $providerRunRoot --prepare $proposal
```

After separate approval, use the same run root and the approved copy.

```powershell
$approvalSha256 = (Get-FileHash -LiteralPath $approval -Algorithm SHA256).Hash.ToLowerInvariant()
& $python -B -m cardx.integrated.provider_pilot --run-root $providerRunRoot --execute $approval --approval-sha256 $approvalSha256
```

The transport records the provider request header and completion identity separately from its client request ID. It ends the attempt on a missing reply, HTTP error or invalid admission. Keep the reservation record if the outcome is uncertain. Integrated learning and verification require separate grants. The earlier [full campaign proposal](REAL_LLM_PROPOSAL.json) is historical.

## Physical smoke reproduction

The [smoke harness](qualification/REPRODUCE_INTEGRATED_SMOKE.py) writes a three-slot mock proposal and an unapproved, runtime-bound engineering manifest. The historical qualification used a separately approved 3,500/24,000/800 train/development/reconstruction ceiling. The final replay deliberately interrupts the controller after the first real training worker publishes its outcome and journal settlement.

```powershell
& $python -B handover/CARDX_V1_STABILIZATION_FINAL/qualification/REPRODUCE_INTEGRATED_SMOKE.py --prepare --run-root .t/b219/r --authorization .t/b219/proposal.json
& $python -B handover/CARDX_V1_STABILIZATION_FINAL/qualification/REPRODUCE_INTEGRATED_SMOKE.py --inject-controller-interruption --run-root .t/b219/r --evidence .t/b219/e --authorization .t/b219/authorized.json
& $python -B -m cardx.integrated.live_smoke --execute --resume --run-root .t/b219/r --evidence .t/b219/e --authorization .t/b219/authorized.json
```

These are the recorded command forms. A future repetition needs a fresh scratch root, a fresh explicit engineering grant and a separate output directory. Exit 79 in the interruption command is the intentional controller fault. Resume accepts only the original grant and exact durable receipt chain. The independent panel stays sealed.
