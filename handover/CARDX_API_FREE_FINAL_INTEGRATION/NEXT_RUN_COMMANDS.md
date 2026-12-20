# Future independent PowerShell workflow

These are launch instructions for a later authorized run. Restore API access, obtain fresh researcher authorization for provider-only qualification, and record its verdict before requesting production approval. The previous E1.1 HTTP 402 grant remains historical evidence.

```powershell
Set-Location 'D:\Thesis\Implementation\cardx\.t\int'
$Workspace = (Resolve-Path ../..).Path
$Python = (Resolve-Path ../final-env/Scripts/python.exe).Path
$env:PYTHONPATH = (Resolve-Path src).Path
$Run = Join-Path $Workspace 'runs/h15_evolution_v2_production_v1'
$Grant = Join-Path $Workspace 'runs/H15_EVOLUTION_V2_PRODUCTION_GRANT.json'
$Qualification = Join-Path $Workspace 'handover/CARDX_PROVIDER_REQUALIFICATION/ACCEPTANCE_VERDICTS.json'

# Offline production-capacity probe. No simulator or API. Run once in a new directory.
$Capacity = Join-Path $Workspace '.t/h15-production-capacity-review'
& $Python -B -m scripts.probe_h15_replay_capacity --out $Capacity
if ($LASTEXITCODE -ne 0) { throw 'Capacity qualification blocked' }
$CapacityReceipt = Get-Content -Raw (Join-Path $Capacity 'MEASUREMENTS.json') | ConvertFrom-Json
if (-not $CapacityReceipt.completed) { throw 'Capacity receipt incomplete' }

# Review capacity evidence and the actual separately approved provider report.
# Read-only offline campaign preflight.
& $Python -B -m scripts.h15_production_review preflight --root $Run --provider-qualification $Qualification
if ($LASTEXITCODE -ne 0) { throw 'Preflight blocked' }

# Separate production authorization is required before either command.
& $Python -B -m cardx.integrated.xai_campaign --environment H15_RANDOMIZED_V1 --evolution-v2 --provider-qualification $Qualification --issue-grant $Grant --run-root $Run --evidence-root $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Grant issuance blocked' }
& $Python -B -m cardx.integrated.xai_campaign --grant $Grant --detach

# Read-only monitoring
Get-Content (Join-Path $Run 'HEARTBEAT.json')
Get-Content (Join-Path $Run 'controller.log') -Tail 30
Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory
Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory | Select-Object AvailableBytes,CommittedBytes,CommitLimit
Get-PSDrive D | Select-Object Free

# Safe stop request. Workers settle at guarded dispatch boundaries.
New-Item -ItemType File -Path (Join-Path $Run 'STOP')

# Resume only with a valid original grant, settled work and the controller stopped.
Rename-Item -LiteralPath (Join-Path $Run 'STOP') -NewName ('STOP.reviewed.' + (Get-Date -Format yyyyMMddHHmmss))
& $Python -B -m cardx.integrated.xai_campaign --grant $Grant --detach --resume

# Final report, or a read-only partial report if halted
& $Python -B -m scripts.h15_production_review report --root $Run |
    Set-Content -Encoding utf8 -LiteralPath (Join-Path $Run 'OPERATOR_REPORT.json')
```

Monitor the controller PID and timestamp in the heartbeat and the launcher receipt. Passive monitoring does not keep the campaign alive. A previously dispatched provider request with unresolved receipt or an unresolved physical journal stops recovery. Preserve the existing grant and journals for researcher reconciliation.
