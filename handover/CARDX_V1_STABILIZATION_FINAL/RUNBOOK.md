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

The latest full suite used `python -m pytest -ra -xq --basetemp .t/bf18 -p no:cacheprovider --tb=short tests` on commit `adfb88d`. The suite includes metered simulator fixtures. The existing grant applies to the recorded run only. [Test scope](qualification/THREE_BLOCKER_SCOPE.json) · [Test receipt](qualification/THREE_BLOCKER_FULL_TEST_SUITE.txt)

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

## Proposed one-call provider connectivity pilot

The [connectivity authorization proposal](qualification/PROPOSED_CONNECTIVITY_AUTHORIZATION.json) is bound to the prepared request bytes in `.t/h4connect/request.json`. It allows one direct OpenAI Chat Completions request, with zero retries and zero simulator or training steps. The snapshot is `gpt-5.4-mini-2026-03-17`. The maximum reserved spend is **USD 0.32** at published standard pricing. The bound uses the whole 400,000-token input context at USD 0.75 per million and 2,048 output tokens at USD 4.50 per million. Confirm the snapshot, project access and current standard pricing before approving. [Model and pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini) · [Request options](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)

After separate researcher approval, the operator supplies a copy of the exact proposal with `approved=true` and integer epoch issuance and expiry timestamps spanning at most one hour. The digest of that approved file is supplied independently to the command. Set `OPENAI_API_KEY` in the operator's PowerShell environment. The command records the provider request header and returned completion identity separately from its own client request ID. The reservation survives deletion of the output directory. Any missing reply, HTTP error, or invalid admission ends the single attempt. [Provider request IDs](https://developers.openai.com/api/reference/overview/)

```powershell
$approval = '.t\h4connect-operator-approval.json'
$approvalSha256 = (Get-FileHash -LiteralPath $approval -Algorithm SHA256).Hash.ToLowerInvariant()
& $python -B -m cardx.integrated.provider_pilot --run-root .t/h4connect --execute $approval --approval-sha256 $approvalSha256
```

The stage only stores the typed admission receipt and raw successful response. The separate integrated RL launcher requires its own engineering and scientific authorization.

## Physical smoke reproduction

The [smoke harness](qualification/REPRODUCE_INTEGRATED_SMOKE.py) writes a three-slot mock proposal and an unapproved, runtime-bound engineering manifest. The historical qualification used a separately approved 3,500/24,000/800 train/development/reconstruction ceiling. The final replay deliberately interrupts the controller after the first real training worker publishes its outcome and journal settlement.

```powershell
& $python -B handover/CARDX_V1_STABILIZATION_FINAL/qualification/REPRODUCE_INTEGRATED_SMOKE.py --prepare --run-root .t/b219/r --authorization .t/b219/proposal.json
& $python -B handover/CARDX_V1_STABILIZATION_FINAL/qualification/REPRODUCE_INTEGRATED_SMOKE.py --inject-controller-interruption --run-root .t/b219/r --evidence .t/b219/e --authorization .t/b219/authorized.json
& $python -B -m cardx.integrated.live_smoke --execute --resume --run-root .t/b219/r --evidence .t/b219/e --authorization .t/b219/authorized.json
```

These are the recorded command forms. A future repetition needs a fresh scratch root, a fresh explicit engineering grant and a separate output directory. Exit 79 in the interruption command is the intentional controller fault. Resume accepts only the original grant and exact durable receipt chain. The independent panel stays sealed.
