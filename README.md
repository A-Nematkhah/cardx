# CARD-X

A manifest-driven pipeline for CrowdNav reward experiments with an isolated Arena/Jackal offline fixture. The shared controller schedules work, records cost in a journal, restores checkpoints and produces a JSON report.

| Workflow | Manifest builder in `cardx.integrated` | Execution |
| --- | --- | --- |
| Native SAC and handwritten reward | `baseline_design` with `--pipeline` | Offline by default. Physical execution requires separate authorization. |
| Independent (Im) and shared (Pm) replay | `population_pipeline.population_config(literature_fixture.proposals(1, floor_m=0.), with_development=True)` | Offline or authorized physical pair with a common prefix |
| Multi-generation search | `search_pipeline.search_config()` | Offline or authorized physical Thin3 with fixed, random, recorded, manual or separately authorized HTTP proposals |

Offline runs use synthetic observations and costs. They test orchestration and recovery. They provide no evidence of navigation performance. This checkout contains a disabled-by-default HTTP client. It contains no approvals, credentials or experiment data.

## Arena / Gazebo engineering branch

Read [the review](CARDX_GAZEBO_INTEGRATION_REPORT.md) and [operator runbook](CARDX_GAZEBO_RUNBOOK.md) first. The [G2 follow-up](G2_ENGINEERING_REVIEW.md) adds an isolated native witness, ROS observer and read-only preflight. See the [experimental mannequin review](G2_MANNEQUIN_REVIEW.md) for the private build, ROS driver and the [paused startup review](G2_STARTUP_REVIEW.md) for the native gate. See the [G2 admission and reset report](G2_HOST_AND_RESET_REVIEW.md) for current evidence and authorization status. No live training, policy evaluation or physical resume is enabled.

PowerShell on the inspected host, using the existing read-only Python environment:

~~~powershell
Set-Location D:\Thesis\Implementation\cardx-pipeline
$py = 'D:\Thesis\Implementation\cardx\.t\final-env\Scripts\python.exe'
$env:PYTHONPATH = "$PWD\src"
$env:CARDX_EXECUTION_SCOPE = 'offline'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
& $py -B -m pytest -p no:cacheprovider -q tests
& $py -B -m cardx.cli gazebo smoke
& $py -B -m cardx.cli gazebo ros-probe
& $py -B -m cardx.cli gazebo preflight
& $py -B -m cardx.cli gazebo request
$run = Join-Path $env:TEMP ("cxg-" + [guid]::NewGuid().ToString('N').Substring(0,8))
$config = "$run.json"
& $py -B -m cardx.cli gazebo manifest --method Im --generations 2 | Set-Content -Encoding ascii $config
Write-Output $run
& $py -B -m cardx.cli pipeline --config $config --out $run
~~~

Use Pm with one generation for the shared replay fixture. For CrowdNav use a fresh output and the unmodified manifest builders below. Never edit a fixture manifest into a physical one. See [stop, resume, evaluation limits and standalone Arena startup](CARDX_GAZEBO_RUNBOOK.md).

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

Physical baseline execution checks an independently pinned approval, a reserved execution scope, runtime identity and resource limits. No approval is bundled. Population runs use the same controller and require their own independent grant. Only explicitly authorized HTTP proposals can use the network.

## Proposal sources

The default is Pm Thin3 with deterministic fixed proposals. For an interactive offline run build a configuration with `search_config(source="manual")`, serialize it as JSON, then use the same CLI as above. At `AWAITING_RESPONSE` read `proposals/g1-proposal.prompt.json` inside the run, write only the requested three-slot JSON to `proposals/g1-proposal.response.json` and resume. Follow each new prompt filename, replacing `.prompt.json` with `.response.json`. Attempts 2 and 3 use suffixes `-2` and `-3`. Rejected external answers get at most three total attempts per generation. Preserve settled files.

`source="http"` requires a physical search authorization explicitly binding `provider_sha256` (from `providers.provider_identity()`) and `max_requests` of three per scheduled generation. Offline execution denies network dispatch. Set `CARDX_PROVIDER_URL` to a trusted HTTPS OpenAI-compatible chat completions endpoint, `CARDX_PROVIDER_MODEL` to the model and `CARDX_PROVIDER_KEY` via the environment only. No redirects or automatic transport retries. A transport failure requires reconciliation. The report counts settled requests, not provider billing. Never include credentials in prompts or configuration.

## Physical planning without dispatch

The following local Python example builds manifests and estimates capacity. It performs no training. Use a reviewed reward triplet for an experiment. The example proposals are fixtures.

```python
from cardx.integrated.baseline_physical import projection
from cardx.integrated.literature_fixture import proposals
from cardx.integrated.population_physical import physical_config
from cardx.integrated.population_pipeline import population_config
from cardx.integrated.search_pipeline import search_config

pair = physical_config(population_config(proposals(1, floor_m=0.), block=2))
search = physical_config(search_config(block=5, method="Pm", schedule="thin3", generations=3))
for manifest in (pair, search):
    print(projection(manifest))
```

| Maximum per run | Training with prefix | Development | Reconstruction | SAC updates |
| --- | ---: | ---: | ---: | ---: |
| One paired block | 610,000 | 48,000 | 1,200 | 1,800,000 |
| Three Thin3 generations | 1,360,000 | 92,000 | 1,800 | 2,550,000 |

Each pair uses one block and output directory. Block 2 runs Im first and block 3 runs Pm first. Each arm retains three learners to 50k and 100k. The 100k difference is a single block estimate. Search uses a single 10k prefix, separate learners and replay per generation, and a common development panel. Thin3 retains 3, 2 and 1 learners to 50k, 100k and 300k respectively. The full schedule exceeds the per-generation update budget and is rejected for physical runs. Selection uses development data only. After a settled lock, one frozen finalist receives 100 separate verification episodes on its generation-specific reserved seed. The evaluation bucket includes up to 20,000 steps for this single operation. Abstention costs no verification steps. Offline verification is accounting-only and does not produce scientific scores.

The physical entry point remains `cardx pipeline --config <manifest> --out <root> --approval <grant>`. A reviewed grant must bind the exact D drive root, manifest digest, deterministic runtime identity and expiry. The population kind is `A7_PHYSICAL_POPULATION_V1`. The independent pin is `research/architecture_a/POPULATION_PHYSICAL_APPROVED_SHA256.txt` outside tracked source. Physical scope must be reserved. Keep approvals and all run data private.

Resume only from settled operations with the same approval and source. The controller verifies replay, member files and receipts before reuse. An interruption inside an operation can leave a failed or open reservation. Preserve the directory and reconcile the journal before further work. Never delete the ledger to force a retry. Legacy donor archives and older source fingerprints require their original runtime.

## Offline checks

Use a fresh short temporary path on Windows to leave room for nested checkpoint names.

```powershell
$env:CARDX_EXECUTION_SCOPE = "offline"
& $py -m pytest -q --basetemp=".runs/t-$([guid]::NewGuid().ToString('N').Substring(0,6))"
```

## Offline integration boundary

The fixed source is a deterministic local mock. It receives the current generation prompt after the prior selection settles and returns the predeclared triplet for that generation. Scores do not change fixed rewards. Random and recorded batches remain predetermined. Each proposal stores the batch, digest, prompt and parent selection digest. Resume reuses settled responses. Each generation starts fresh SAC learners from the same prefix and restores only its promoted learners within the generation. Reward feedback does not transfer network weights or replay between generations.

The CLI integration test uses synthetic training observations, counter-only updates, a fake development environment and local proposals. It exercises the real evaluator, SB3 checkpoint format, selection, ledger and resume with shortened clocks. Test-only substitutes replace physical approval and resource guards. These checks do not qualify live costs, simulator parity, a hosted provider or navigation quality. For the full allocation, 1,100,000 updates and 48,000 evaluation steps including verification exceed the 850,000 and 44,000 per-generation limits. The offline fixture remains available.

See [offline review and experimental design](OFFLINE_REVIEW.md) and [recovery design](RECOVERY_DESIGN.md).

## Source and redistribution

Extracted from the Architecture A working tree based on commit `3ff27f4eb63ca2a32be6ab5fdfa14fb43ae3c8d6`, including local pipeline changes. See [source provenance](PROVENANCE.json), [CrowdNav license](LICENSE-CrowdNav.txt) and [Python-RVO2 license](vendor/python-rvo2/LICENSE). The source CARD++ snapshot had no repository-wide license. Confirm redistribution rights before public release.
