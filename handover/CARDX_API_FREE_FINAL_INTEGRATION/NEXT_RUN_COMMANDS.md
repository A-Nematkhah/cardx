# Future independent Windows workflow

Complete the offline capacity probe when host headroom is sufficient. When API access returns, seek fresh authorization for a provider-only qualification of Gen1 and the compact Gen2/Gen3 wire format, with production-sized fixtures and measured completion usage. Preserve the frozen E1.1 HTTP 402 evidence and its consumed authorization. A provider-only qualification design and grant need separate approval.

The fresh provider acceptance report must contain `REAL_PROVIDER_EVOLUTION_V2_COMPATIBILITY.verdict=PASS`, `H15_INTEGRATION_READINESS.verdict=GO_FOR_H15_INTEGRATION`, and `H15_PROMPT_FORMAT` with `memory_format=cardx_h15_development_memory_compact_v1` and the exact `runtime_source_sha256` in [the preflight record](FINAL_PRODUCTION_PREFLIGHT.json). Verify local xAI credentials and actual pricing only under the applicable authorization. The commands below do not grant any authority by themselves.

```powershell
Set-Location 'D:\Thesis\Implementation\cardx\.t\int'
$Workspace = (Resolve-Path ../..).Path
$Python = (Resolve-Path ../final-env/Scripts/python.exe).Path
$env:PYTHONPATH = (Resolve-Path src).Path
$Run = Join-Path $Workspace 'runs/h15_evolution_v2_production_v1'
$Grant = Join-Path $Workspace 'runs/H15_EVOLUTION_V2_PRODUCTION_GRANT.json'
$Qualification = Join-Path $Workspace 'handover/CARDX_PROVIDER_REQUALIFICATION/ACCEPTANCE_VERDICTS.json'

# Use a fresh path for the offline probe. This step uses no simulator or provider.
$Capacity = Join-Path $Workspace ('.t/h15-final-capacity-' + (Get-Date -Format yyyyMMddHHmmss))
& $Python -B -m scripts.probe_h15_replay_capacity --out $Capacity
if ($LASTEXITCODE -ne 0) { throw 'Capacity qualification blocked' }
$CapacityReceipt = Join-Path $Capacity 'MEASUREMENTS.json'

# Retain the successful receipt and use its actual path for subsequent preflights.
& $Python -B -m scripts.h15_production_review preflight --root $Run --provider-qualification $Qualification --capacity-receipt $CapacityReceipt
if ($LASTEXITCODE -ne 0) { throw 'Production preflight blocked' }

# Separate researcher production authorization is required before either command.
& $Python -B -m cardx.integrated.xai_campaign --environment H15_RANDOMIZED_V1 --evolution-v2 --provider-qualification $Qualification --issue-grant $Grant --run-root $Run --evidence-root $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Grant issuance blocked' }
& $Python -B -m cardx.integrated.xai_campaign --grant $Grant --detach

# Read-only monitoring
Get-Content (Join-Path $Run 'launcher.json')
Get-Content (Join-Path $Run 'HEARTBEAT.json')
Get-Content (Join-Path $Run 'controller.log') -Tail 30
Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory
Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory | Select-Object AvailableBytes,CommittedBytes,CommitLimit
Get-PSDrive D | Select-Object Free

# Safe stop at the next guarded controller boundary. An active donor stage may settle first.
New-Item -ItemType File -Path (Join-Path $Run 'STOP')

# Resume after shutdown with settled receipts and the original unexpired grant.
Rename-Item -LiteralPath (Join-Path $Run 'STOP') -NewName ('STOP.reviewed.' + (Get-Date -Format yyyyMMddHHmmss))
& $Python -B -m cardx.integrated.xai_campaign --grant $Grant --detach --resume

# Read-only report generation with an optional operator output file.
& $Python -B -m scripts.h15_production_review report --root $Run |
    Set-Content -Encoding utf8 -LiteralPath (Join-Path $Run 'OPERATOR_REPORT.json')
```

The detached controller runs independently of the session. Use the launcher receipt and heartbeat to identify the process. An unresolved provider dispatch or indeterminate physical attempt requires reconciliation before recovery. Preserve the original authorization and its resource ledgers.
