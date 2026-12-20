# Future operator commands

The commands below are for use only after the remaining blockers are cleared and fresh production authorization is granted. The two evidence paths are inputs that must contain independently accepted, current-source qualification evidence.

```powershell
Set-Location 'D:\Thesis\Implementation\cardx\.t\v11'
$Repo = (Resolve-Path ../..).Path
$Python = (Resolve-Path ../../.venv/Scripts/python.exe).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = (Resolve-Path src).Path
$env:CARDX_EXECUTION_SCOPE = 'offline'
$Run = Join-Path $Repo 'runs/cardx-h15-v11-production'
$Grant = Join-Path $Repo 'runs/CARDX_H15_V11_PRODUCTION_GRANT.json'
$ProviderEvidence = Join-Path $Repo 'handover/CARDX_H15_V11_PROVIDER_ACCEPTED/ACCEPTANCE_VERDICTS.json'
$CapacityEvidence = Join-Path $Repo 'handover/CARDX_H15_V11_CAPACITY_ACCEPTED/REVIEWER_ACCEPTED_RECEIPT.json'
$AGS = Join-Path (Get-Location).Path 'handover/CARDX_V1_1_AGS_DEB/AGS_STOPPING_CONTRACT.json'
$DEB = Join-Path (Get-Location).Path 'handover/CARDX_V1_1_AGS_DEB/DEB_COMPOSITION_CONTRACT.json'

if ((Test-Path -LiteralPath $Run) -or (Test-Path -LiteralPath $Grant)) { throw 'Use an unused production namespace' }
if (-not (Test-Path -LiteralPath $ProviderEvidence) -or -not (Test-Path -LiteralPath $CapacityEvidence)) {
    throw 'The provider and capacity gates require their accepted receipts'
}
$DriveRoot = [System.IO.Path]::GetPathRoot($Run)
if ([System.IO.DriveInfo]::new($DriveRoot).AvailableFreeSpace -lt [Math]::Ceiling(108.76 * 1GB)) {
    throw 'The documented full-campaign disk envelope is not available'
}
& $Python -B -m scripts.h15_production_review preflight --root $Run --provider-qualification $ProviderEvidence --capacity-receipt $CapacityEvidence
if ($LASTEXITCODE -ne 0) { throw 'Production preflight did not pass' }

# Run the following only after explicit production grant issuance is authorized.
& $Python -B -m cardx.integrated.xai_campaign --environment H15_RANDOMIZED_V1 --evolution-v2 --adaptive-stopping-config $AGS --dynamic-bank-config $DEB --provider-qualification $ProviderEvidence --issue-grant $Grant --run-root $Run --evidence-root $Repo
if ($LASTEXITCODE -ne 0) { throw 'Production grant issuance failed' }
$env:CARDX_EXECUTION_SCOPE = 'reserved'
& $Python -B -m cardx.integrated.xai_campaign --grant $Grant --detach
if ($LASTEXITCODE -ne 0) { throw 'Detached launch failed' }
```

Read-only monitoring can run from a separate PowerShell session after defining the same paths.

```powershell
Get-Content -LiteralPath (Join-Path $Run 'launcher.json')
Get-Content -LiteralPath (Join-Path $Run 'HEARTBEAT.json')
Get-Content -LiteralPath (Join-Path $Run 'controller.log') -Tail 30
Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory |
    Select-Object AvailableBytes,CommittedBytes,CommitLimit
Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory
Get-PSDrive D | Select-Object Used,Free
& $Python -B -m scripts.h15_production_review report --root $Run
```

Request a safe stop with the existing marker. Allow the active bounded operation or donor phase to settle. Before resuming, confirm the prior controller and worker are stopped, reconcile unresolved receipts, and validate remaining resources and original grant expiry. Keep all original authorization and checkpoint evidence. The following retains the stop marker as a dated record.

```powershell
$Stop = Join-Path $Run 'STOP'
if (-not (Test-Path -LiteralPath $Stop)) { New-Item -ItemType File -Path $Stop | Out-Null }

# Execute after confirming that the previous controller exited and the authorization remains valid.
Rename-Item -LiteralPath $Stop -NewName ('STOP.reviewed.' + (Get-Date -Format yyyyMMddHHmmss))
$env:CARDX_EXECUTION_SCOPE = 'reserved'
& $Python -B -m cardx.integrated.xai_campaign --grant $Grant --detach --resume
```
