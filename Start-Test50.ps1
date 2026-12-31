param([switch]$Run)
$ErrorActionPreference = 'Stop'
$expected = 'f647c3be7412bd156a46c7a74abc098bd09ec2d14b67180dd1e7143e046067c2'
$request = Join-Path $env:USERPROFILE 'Documents\ChatGPT\CARDX\Test50-request-01.json'
$python = 'D:\Thesis\Implementation\cardx\.t\final-env\Scripts\python.exe'
$pin = Join-Path $PSScriptRoot 'research\architecture_a\TEST50_APPROVED_SHA256.txt'
$oldScope = $env:CARDX_EXECUTION_SCOPE
$oldPath = $env:PYTHONPATH
Push-Location $PSScriptRoot
try {
    $env:PYTHONPATH = Join-Path $PSScriptRoot 'src'
    $env:CARDX_EXECUTION_SCOPE = 'offline'
    if (-not $Run) {
        & $python -B -m cardx.train50 check $request
        if ($LASTEXITCODE) { throw 'Preflight blocked. Review the diagnostic above.' }
        return
    }
    if (Test-Path -LiteralPath 'D:\CXG\test50-01') { throw 'Run root already exists.' }
    $digest = & $python -B -c 'import sys,json; from cardx.scenarios import canonical_digest; print(canonical_digest(json.load(open(sys.argv[1]))))' $request
    if ($LASTEXITCODE -or $digest -cne $expected) { throw 'Request mismatch.' }
    Write-Host "Independent Jackal Test50. 50000 training + up to 5000 resets, 49900 updates, 3 hours, zero API. Single use."
    Write-Host "Review $request before approval. Expected SHA256 $expected"
    if ((Read-Host 'Owner only: paste the exact reviewed SHA256 to authorize, or press Enter to cancel') -cne $expected) {
        throw 'Cancelled.'
    }
    if (-not (Test-Path -LiteralPath $pin)) {
        $stream = [IO.File]::Open($pin, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
        try {
            $bytes = [Text.Encoding]::ASCII.GetBytes($expected)
            $stream.Write($bytes,0,$bytes.Length)
            $stream.Flush($true)
        } finally { $stream.Dispose() }
    }
    if ([IO.File]::ReadAllText($pin).Trim() -cne $expected) { throw 'Conflicting independent approval.' }
    $env:CARDX_EXECUTION_SCOPE = 'reserved'
    & $python -B -u -m cardx.train50 run $request
    if ($LASTEXITCODE) { throw 'Stopped. Inspect preflight and ledger before further action.' }
} finally {
    $env:CARDX_EXECUTION_SCOPE = $oldScope
    $env:PYTHONPATH = $oldPath
    Pop-Location
}
