# G2 follow-up engineering review

NO_GO_CARDX_GAZEBO_INTEGRATION. This report supersedes the 475316c status for the bounded engineering attempt. The owner authorized one conditional simulator-only attempt. No grant or pin was created. The clock has not started.

## Decision and evidence

Tested code dbbdfc18ca05f3aac216a0fc60b7af5c5d99c8b1 on integration/arena-gazebo. The initial four commits remain in history. New work:

* 76d9659 adds the native model witness, private overlays and interval join.
* 0744bf6 binds command identifiers to native and pre/post-resolver samples, observes the controller's limited Twist and checks actual ROS message callbacks.
* dbbdfc1 adds the guarded session, phase journal, request identity, one-use admission and CLI preflight.

The full Windows offline suite passed 109/109, 0 skipped in 45.77 s. Twelve existing Gymnasium warnings concern infinite Box bounds. The isolated C++ contact test passed 1/1 and two WSL overlay/callback tests passed. Earlier Arena tests are documented in GAZEBO_ACCEPTANCE_TEST_REPORT.md, including the unrelated Tiago failure. They were not repeated. No simulator, scientific panel, real learner updates, LLM calls or spending.

## Safety and capacity

The assets under src/Arena/arena_simulation_setup/assets/Common/Human/mannequin, both mannequin.sdf and rig/mannequin.sdf, contain actors with zero collision elements. The existing PedSkeletonPlugin animates actors. The Jackal native contact witness cannot establish physical pedestrian contact for this asset. The event tests use a controlled collider roster including a synthetic person. Geometry-only events are meaningful but cannot prove native contact completeness. Adding DART bodies could change the experiment and requires an explicit design decision. No collision geometry was added.

Final preflight measured 5,644,644,352 bytes free on Windows, 560,128,000 bytes Windows worker RSS, 9,705,635,840 bytes available inside WSL and 221,000,114,176 bytes free on D. WSL memory shares host RAM. The conservative startup estimate adds the largest summed process RSS from G1 stability-y3cclT (3,027,959,808 bytes), 256 MiB worker allowance and two copies of 1,500 118-wide RAW rows. This may count shared pages more than once. It is a projection, not a measured G2 peak. The unchanged host floor is 4 GiB. Required free memory was 7,597,251,560 bytes. The deficit was 1,952,607,208 bytes. D start, runtime, quota and RSS margins passed. Do not relax floors. Recheck after freeing memory. No fresh throughput or training result exists.

## Telemetry boundary

g2/Witness.cc registers ContactSensorData on each Jackal collision, observes wheel JointVelocityCmd, pose, world twist, timestamp, iteration, shape IDs and native contact pairs in PostUpdate. The command digest is sampled at both ends of a tick. g2/overlay.py makes a private copy of the two installed Python packages after checking the three exact modification sites. The overlay installs the witness on the spawned Jackal, enables publish_limited_velocity and taps HumanSim immediately before and after collision resolution. It leaves the original simulation parameters unchanged. The original source hashes and Arena status were checked again after building.

g2/observer.py collects the stamped input and limited output of the Jackal controller, lifecycle, clock, pose, native rows and HumanSim rows. The ROS callback test uses actual message types and an in-process callback registry. src/cardx/g2_sync.py and g2_evidence.py check the transaction, episode, stable roster, contiguous ticks, command echo, target wheel velocities, interval clock, reset state and scene digest. A direction change requires a corresponding wheel target change. This measures commanded targets, not mechanical traction. The 10 ms physics and 100 ms policy intervals are unchanged. The resolver may have its own 20 ms clock. Exact resolver samples are required on that cadence, with the last state held between those ticks. The conservative sweep does not prove arbitrary sub-tick motion. The current wall calculation only supports an empty axis-aligned rectangular interior. Unknown colliders and unsupported scenes must stop the operation.

The controlled tests include simultaneous success and harm, mid-step contact, hidden and swept overlap, stalled streams, false command evidence, missed physics ticks, clock drift, wrong backend, stale episode and reset failures. No live contact sensor or controller behavior is asserted. The consumer uses an independently supplied scene and drive description. Correct world-to-map alignment, actual applied controller timing, seeded scene reconstruction and runtime DART mapping remain live gates.

## Execution boundary

src/cardx/g2_channel.py charges before dispatch on a reserved session. src/cardx/g2_grant.py binds the fixed configuration, runtime and WSL environment to the canonical request digest. The pin must be provided independently at research/architecture_a/G2_ENGINEERING_APPROVED_SHA256.txt. The program does not write that pin. Issuance requires a matching fresh preflight, reserved scope, a fresh D drive root and exclusive claim. The grant expires 10,800 seconds from issuance. A failed or ambiguous phase cannot silently repeat. Existing A7 approvals do not work for G2.

The session expects a separately supervised JSON-lines process. The live supervisor that owns the isolated native model, binds an observed world and controller to the transaction file, drives the lifecycle services and publishes independent proof is still outstanding. No user-facing command dispatches an unqualified simulation. The offline fixture does not provide a live generation, policy, checkpoint or recovery claim. A future live worker must also guard actual WSL process resources, bound every reset/startup interval, and qualify episode-boundary recovery. Do not treat a pin alone as permission to skip these gates.

| Phase | Train | Development / probe | Reconstruction / lifecycle | Total | Update cap |
|---|---:|---:|---:|---:|---:|
| Contract | 0 | 2000 | 0 | 2000 | 0 |
| Benchmark | 0 | 6000 | 0 | 6000 | 0 |
| Independent | 1500 | 500 | 0 | 2000 | 1500 |
| One generation | 706 | 2200 | 94 | 3000 | 850 |
| Two generations | 1156 | 3400 | 1444 | 6000 | 1700 |
| Recovery | 0 | 0 | 1000 | 1000 | 0 |

Engineering only. The fixed mock source uses Im, 256 warm-up interactions, three candidates at ages 50/100/300, 20 development cases, at most 100 engineering checks and a separate ten-decision horizon. No borrowing across phases. The 500-step target and 50k/100k/300k production schedule remain unchanged. No held-out access.

## Reproduce without simulation

PowerShell:

~~~powershell
Set-Location D:\Thesis\Implementation\cardx-pipeline
$py = 'D:\Thesis\Implementation\cardx\.t\final-env\Scripts\python.exe'
$env:PYTHONPATH = "$PWD\src"
$env:CARDX_EXECUTION_SCOPE = 'offline'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
& $py -B -m pytest -p no:cacheprovider -q tests
& $py -B -m cardx.cli gazebo preflight
& $py -B -m cardx.cli gazebo request
~~~

In Ubuntu-24.04 on the inspected system:

~~~bash
cd ~/arena_ws
source cardx_environment/scripts/setup_environment.sh
G2=/mnt/d/Thesis/Implementation/cardx-pipeline/g2
ctest --test-dir ~/cardx_g2_475316c/build --output-on-failure
python -B "$G2/test_overlay.py"
python -B "$G2/probe.py"
~~~

For a fresh private workspace only, configure with cmake -S "$G2" -B ~/cardx_g2_475316c/build -DCMAKE_BUILD_TYPE=Release, build with cmake --build ~/cardx_g2_475316c/build -j1 and run python -B "$G2/overlay.py" once. The builder refuses to overwrite overlay-v3. Rebuilds require a new fingerprint. No Docker or machine configuration edits.

The canonical request digest reproduced by a second CLI invocation is bda82b112c7c8e4acdde3f8f30522d80eb8377ac8cb48a28c1a88bec63fd923d. Detailed hashes are in INTEGRATION_STATUS.json. Recompute after any code or environment change. The offline request cannot activate an authorization.

WAIT_AT_CARDX_GAZEBO_INTEGRATED_ENGINEERING_REVIEW
