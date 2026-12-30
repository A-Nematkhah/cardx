# CARD-X

A single manifest-driven pipeline for reward experiments in CrowdNav. The shared controller schedules work, records cost in a journal, restores checkpoints and produces a JSON report.

| Workflow | Manifest builder in `cardx.integrated` | Execution |
| --- | --- | --- |
| Native SAC and handwritten reward | `baseline_design` with `--pipeline` | Offline by default. Physical execution requires separate authorization. |
| Independent (Im) and shared (Pm) replay | `population_pipeline.population_config(literature_fixture.proposals(1, floor_m=0.), with_development=True)` | Offline with a common prefix |
| Multi-generation search | `search_pipeline.search_config()` | Offline with fixed, random or recorded proposals |

Offline runs use synthetic observations and costs. They test orchestration and recovery. They provide no evidence of navigation performance. This checkout contains no provider client, pilot launcher, approvals or experiment data.

## Windows setup

Use a short checkout path, 64-bit Python 3.10 and MSVC C++ Build Tools for the bundled RVO2 extension. The Windows constraints record the original environment including its CUDA build of Torch. For that build use a compatible wheel source. SAC runs on CPU.

```powershell
py -3.10 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install ./vendor/python-rvo2
& $py -m pip install -e ".[test]"
& $py -m pip check
```

## Run and recover

Use a new output directory for every independent attempt. The following PowerShell example creates a baseline manifest for block 5 and runs the offline controller.

```powershell
$env:CARDX_EXECUTION_SCOPE = "offline"
New-Item -ItemType Directory -Force .runs | Out-Null
$config = & $py -m cardx.integrated.baseline_design 5 --pipeline
[IO.File]::WriteAllLines("$PWD\.runs\baseline.json", [string[]]$config)
& $py -m cardx.cli pipeline --config .runs/baseline.json --out .runs/b5
Get-Content .runs/b5/report.json
```

To request an orderly stop, create an empty `STOP` file in the run directory. After the worker exits, preserve the entire directory. Clear the stop request only when ready to continue. Keep the original manifest, code and runtime unchanged.

```powershell
& $py -m cardx.cli pipeline --config .runs/baseline.json --out .runs/b5 --resume
```

The controller checks the run identity in `pipeline.json`, receipts under `operations/` and settlements in `ledger/attempts.jsonl`. A budget stop preserves earlier work. Inspect the journal before any new attempt. Only load trusted checkpoints. Historical checkpoints belong to their original checkout because cleanup changes the source fingerprint.

Physical baseline execution checks an independently pinned approval, a reserved execution scope, runtime identity and resource limits. No approval is bundled. The paired pilot and online search are outside this release.

## Offline checks

Use a fresh short temporary path on Windows to leave room for nested checkpoint names.

```powershell
$env:CARDX_EXECUTION_SCOPE = "offline"
& $py -m pytest -q --basetemp=".runs/t-$([guid]::NewGuid().ToString('N').Substring(0,6))"
```

## Source and redistribution

Extracted from the Architecture A working tree based on commit `3ff27f4eb63ca2a32be6ab5fdfa14fb43ae3c8d6`, including local pipeline changes. See [source provenance](PROVENANCE.json), [CrowdNav license](LICENSE-CrowdNav.txt) and [Python-RVO2 license](vendor/python-rvo2/LICENSE). The source CARD++ snapshot had no repository-wide license. Confirm redistribution rights before public release.
