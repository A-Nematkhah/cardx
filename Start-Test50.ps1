param([switch]$Run)
$ErrorActionPreference = 'Stop'
$expected = 'b394219817c03459e11ef391ed2725fca369a3aba8d81285b0f308b8e4aaa06b'
$request = Join-Path $env:USERPROFILE 'Documents\ChatGPT\CARDX\Test50-request-03.json'
$python = 'D:\Thesis\Implementation\cardx\.t\final-env\Scripts\python.exe'
$pin = Join-Path $PSScriptRoot 'research\architecture_a\TEST50_03_APPROVED_SHA256.txt'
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
    if (Test-Path -LiteralPath 'D:\CXG\test50-03') { throw 'Run root already exists.' }
    $digest = & $python -B -c 'import sys,json; from cardx.scenarios import canonical_digest; print(canonical_digest(json.load(open(sys.argv[1]))))' $request
    if ($LASTEXITCODE -or $digest -cne $expected) { throw 'Request mismatch.' }
    Write-Host "Independent Jackal Test50. 50000 training + 500 startup units + up to 4500 resets, 49900 updates, 3 hours, zero API. Single use."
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
