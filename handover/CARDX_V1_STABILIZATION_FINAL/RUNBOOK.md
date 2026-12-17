# Windows execution and recovery

## Installed environment

The final tests use an isolated Python 3.10.11 venv at `.t/final-env`. A new installation can use the same local wheelhouse. Confirm wheel digests first and keep the original Python installation and historical runtime intact. [Wheel and runtime identities](qualification/RUNTIME_RECEIPT.json)

```powershell
Set-Location 'D:\Thesis\Implementation\cardx'
py -3.10 -m venv .t\qual-new
$python = (Resolve-Path .\.t\qual-new\Scripts\python.exe).Path
& $python -m pip --isolated --disable-pip-version-check install --no-index --no-cache-dir --find-links .t/final-wheels --constraint requirements-win-py310.txt pyrvo2==0.0.0 numpy==1.26.4 gym==0.15.7 gymnasium==1.3.0 stable-baselines3==2.9.0 'torch==2.11.0+cu128' pytest==9.1.1 setuptools==78.1.0
& $python -m pip check
```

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

The full suite qualification command was `python -m pytest -ra -xq --basetemp .t/fq1 -p no:cacheprovider --tb=short tests`. The suite includes metered simulator fixtures. The existing grant applies to the recorded run only. [Test scope](qualification/TEST_SCOPE.json)

## Future authorized live controller

These are command templates for a future researcher-approved grant and exact runtime binding. The commands in this subsection were checked through file-backed fixtures and remain unqualified for a live integrated campaign.

```powershell
& $python -B scripts/detached_launch.py integrated start --run-root $runRoot --evidence $evidence --authorization $grant
& $python -B scripts/detached_launch.py integrated status --run-root $runRoot --authorization $grant
& $python -B scripts/detached_launch.py integrated stop --run-root $runRoot
& $python -B scripts/detached_launch.py integrated resume --run-root $runRoot --evidence $evidence --authorization $grant
```

Stop requests take effect before the next dispatch and allow the active worker to settle. Reattach through status and the append-only worker log. Under the original unexpired grant, resume validates claim order, exact receipt digests and the latest committed checkpoint bundle. The controller rejects unresolved dispatches, failed or missing settlements and stale checkpoint bindings. Preserve those artifacts for reconciliation. The historical Gen1 recovery coordinator remains archived as a separate procedure.

## Provider transport fixture

```powershell
& $python -B -m cardx.integrated.external_llm_interface --export-packet .t\provider-packet
& $python -B -m cardx.integrated.external_llm_interface --recorded .t/pq27/completion.json --recorded-contract .t/pq27/contract.json
```

Recorded completion files require a contract supplying `prompt`, `prompt_sha256`, `response_sha256`, `model`, `request_id`, `max_input_tokens` and `max_output_tokens`. The [provider proposal](REAL_LLM_PROPOSAL.json) records remaining production authorization and provenance requirements.
