# Read-only preflight and future launch

The hardened CLI accepts either the exact historical V1.1 measurements or the release-pinned envelope. The example runs read-only and currently exits 2 because provider evidence is still unavailable.

```powershell
Set-Location 'D:\Thesis\Implementation\cardx\.t\v11'
$Repo = (Resolve-Path ../..).Path
$Python = (Resolve-Path ../../.venv/Scripts/python.exe).Path
$env:CARDX_EXECUTION_SCOPE = 'offline'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = (Resolve-Path src).Path
$Run = Join-Path $Repo 'runs/cardx-h15-v11-production'
$CapacityEvidence = (Resolve-Path 'handover/CARDX_V1_1_STORAGE_AND_PREFLIGHT_HARDENING/capacity_evidence/RECEIPT_V1_1.json').Path
& $Python -B -m scripts.h15_production_review preflight --root $Run --capacity-receipt $CapacityEvidence
```

Later, pass independently accepted current-runtime H15 provider evidence using `--provider-qualification`. Recheck free space, quiet memory and commit headroom before any production authorization. The future detached launch, safe stop and resume procedure uses the previous PowerShell runbook with the `$CapacityEvidence` path above. The provider qualification, proposed configuration and separate grant requirements still apply.

[Previous detached launch and recovery runbook](../CARDX_V1_1_FINAL_PRODUCTION_PREFLIGHT/NEXT_RUN_COMMANDS.md)
