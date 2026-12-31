# Local operator runbook

Current status and commands are in [G2 engineering review](G2_ENGINEERING_REVIEW.md). Physical dispatch is blocked. The original offline review below is preserved for comparison.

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
& $py -B -m cardx.cli gazebo request
$run = Join-Path $env:TEMP ("cxg-" + [guid]::NewGuid().ToString('N').Substring(0,8))
$config = "$run.json"
& $py -B -m cardx.cli gazebo manifest --method Im --generations 2 | Set-Content -Encoding ascii $config
Write-Output $run
& $py -B -m cardx.cli pipeline --config $config --out $run
~~~

Use Pm with one generation for the shared replay fixture. For CrowdNav use a fresh output and the unmodified manifest builders in README.md. Never edit a fixture manifest into a physical one. See the steps below.

## Stop and resume an offline run

Keep the run directory and config path. In a second shell set $run to the same absolute path printed by the first shell with Write-Output $run. Use a STOP file only in that run directory.

~~~powershell
New-Item -ItemType File -Path (Join-Path $run STOP)
~~~

Wait for PAUSED. Preserve the STOP file by renaming it, then resume in the original shell.

~~~powershell
Rename-Item -LiteralPath (Join-Path $run STOP) -NewName ("STOP.closed-" + [guid]::NewGuid())
& $py -B -m cardx.cli pipeline --config $config --out $run --resume
Get-Content (Join-Path $run report.json) -Raw | ConvertFrom-Json | Select-Object status,fixture_only,real_interactions,fixture_attempted,verification
~~~

For an offline SAC inference and restore check run the following. It creates an untrained model in a temporary directory. Live trained-policy evaluation is unsupported. Do not use the CrowdNav evaluator or final panel.

~~~powershell
& $py -B -m pytest -p no:cacheprovider -q tests/test_jackal_inference.py
wsl.exe -d Ubuntu-24.04 -- python3 -B src/cardx/g1_archive.py
~~~

## WSL checks

From PowerShell open wsl.exe -d Ubuntu-24.04. The following Bash commands inspect the local environment and reproduce the offline checks.

~~~bash
cd ~/arena_ws
export PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
source cardx_environment/scripts/setup_environment.sh
gz sim --versions
glxinfo -B
ros2 interface show arena_runtime_msgs/srv/LockstepAdvance
(cd src/Arena/arena_runtime/arena_runtime && python -B -m pytest -p no:cacheprovider -q --tb=short tests/unit/test_{gazebo_*,lockstep_gates,collision_tracker_events,pedestrian_frames,reset_plan}.py tests/test_phase_clock.py)
(cd src/Arena/humansim/arena_humansim && python -B -m pytest -p no:cacheprovider -q tests/contracts/test_collision_contract.py)
(cd src/Arena/task_generator && python -B -m pytest -p no:cacheprovider -q tests/unit/test_{sampling_area,scenario_localize,robot_random_area,environment_obstacles_placement,robot_plans,zone_corners}.py)
~~~

## Standalone G1 only, after separate permission

The commands below were checked against the launch scripts and their Bash syntax. They were not run live. The wrapper starts free-running G1 and does not start CARD-X, reserve a budget or prove lockstep. Never use this as a substitute for the missing supervised G2 launcher.

~~~bash
cd ~/arena_ws/cardx_environment
export G1_ROS_DOMAIN_ID=93
./scripts/launch_headless.sh env.n:=1 lockstep:=false sim.dt.physics:=0.01 sim.dt.ros:=0.01 run_seed:=2a human:=arena task.obstacles:=random 'task.random.dynamic.n:=[15,15]' 'task.random.dynamic.models:=[mannequin]'
~~~

For GUI use launch_gui.sh in place of launch_headless.sh. Stop the owned foreground launcher with Ctrl+C and confirm shutdown. In another terminal use the same G1_ROS_DOMAIN_ID before sourcing setup_environment.sh. Do not drive a free-running session. No live CARD-X launch command is valid on this branch.

## Authorization request for review

Run the request command above for the exact proposed limits and source identity. This prints REQUEST_ONLY_NOT_AUTHORIZATION. No pin, signed grant or reservation is created. Requested root D:\CXG\eng01 must be fresh. One native Gazebo instance, fixed mock source, independent replay, zero external calls and zero spend. Elapsed cap 10,800 s across launches. Total 20,000 attempted policy intervals inclusive of evaluation, warm-up, benchmarks and reconstruction. Record physics ticks separately. Phase ceilings are contract 2,000, benchmark 6,000, independent 2,000, one-generation 3,000, two-generation 6,000 and recovery 1,000. These are maximum allocations, with no automatic top-up. Proposed engineering-only seed ranges appear in the request. No scientific seeds are authorized.

The current validator accepts A7_PHYSICAL_BASELINES_V1 or A7_PHYSICAL_POPULATION_V1 with reserved scope and a separate matching SHA256 pin under research/architecture_a. Neither pin exists. Neither kind covers this engineering path. A dedicated review must bind the exact approved configuration, runtime source hash, WSL hashes, D root, fresh expiry, cumulative caps, isolated engineering ages, evaluation horizon, update ceiling and scenario IDs before issuing an independent pin. Existing floors remain 70 GiB D at start, 50 GiB at runtime, 4 GiB free RAM, 8 GiB RSS and 20 GiB disk quota. A new pin alone cannot qualify missing telemetry.

### Proposed bounded addendum for independent review only

The request is not executable. Bind the following engineering-only proposal to the runtime and WSL hashes in this review if accepted. Do not use the scientific seed registry or the scientific evaluation panel.

* B and benchmarks use a single simulator with 100 ms policy intervals. Include failed and discarded attempts. Reserve before dispatch. Stop if any cumulative or phase limit is exhausted, including startup, reset and reconstruction advances. No maximum is a target.
* C requests at most 1,500 independent fixed-reward training steps and 500 evaluation steps, with at most 1,500 updates.
* D and E each start fresh with 256 scripted-action warm-up interactions in Gazebo. Proposed engineering ages 50/100/300, active counts 3/2/1, original Thin3 decisions and abstention. Use isolated ten-decision evaluation rollouts on close-goal engineering scenes. Keep 20 cases per active slot and at most 100 post-lock test-only cases. Do not shorten the 500-step target profile in place. Bind the short horizon as a distinct contract. This checks plumbing only.
* D maximum including all promotions is 256 + 450 + 1,200 + 1,000 = 2,906, with at most 850 gradient attempts. E is 256 + 900 + 2,400 + 1,000 = 4,556 with at most 1,700 gradient attempts. Total optimizer ceiling across C/D/E is 4,050. No extra optimizer steps during recovery. Reserve residual margins for required lifecycle intervals, never transfer between phase caps. If a reservation cannot fit, stop.
* Require exactly one fixed generation in D and two in E. No API, public execution, scientific interpretation or automatic retries. Recompute hashes after implementing the live worker, then obtain the independent approval with a UTC expiry no later than three hours from launch.
