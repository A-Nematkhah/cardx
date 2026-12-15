import json
import subprocess

cmd = (
    "$procs = Get-CimInstance Win32_Process | "
    "Where-Object { $_.CommandLine -match 'run_h2_independent_validation|run_h2_shared|supervise_h2' }; "
    "$procs | ForEach-Object { "
    "[PSCustomObject]@{ pid=$_.ProcessId; ppid=$_.ParentProcessId; name=$_.Name; "
    "cmd=$_.CommandLine.Substring(0, [Math]::Min(240, $_.CommandLine.Length)) } "
    "} | ConvertTo-Json -Compress"
)
out = subprocess.run(
    ["powershell", "-NoProfile", "-Command", cmd],
    capture_output=True,
    text=True,
    check=False,
)
print("stdout:", out.stdout)
print("stderr:", out.stderr)
print("rc:", out.returncode)
