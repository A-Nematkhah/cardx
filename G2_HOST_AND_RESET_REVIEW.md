# G2 admission, reset and worker handover

Code c227efca8d453e0c9919f31c4c03712276f2e94b on integration/arena-gazebo. Supersedes the admission observations in G2_STARTUP_REVIEW.md. No grant, consumption marker or run directory was found. No simulator was started.

## Memory

The 80 G1 stability samples were taken after launch. The baseline on another date is not a paired Windows measurement. G1 reached 2511 MiB of Linux used memory. The sum of process RSS reached 3027959808 bytes. Neither value establishes the incremental host cost of G2.

HostWindow samples Windows available physical bytes before the WSL probe and during admission. WSL MemAvailable is never added to Windows capacity. The first launch retains the G1 RSS fallback, 274324456 bytes of worker and replay reserve, and 4294967296 bytes of headroom. During an authorized launch the Windows parent measures host deltas, counts already resident bytes once, checks the minimum against the floor and retains the separate process RSS guard. The delta is system-wide and can include unrelated changes. Per-session samples go to the phase directory. No live delta has yet been collected.

After a single external WSL file-cache reclaim during setup, the final official check sampled 26 times over 5.015 seconds with WSL held open. Admission used 7667023872 available bytes against 7597251560 required. The margin was 69772312 bytes. D had 220773654528 bytes free. Earlier checks failed. This narrow pass does not guarantee repeatability. No persistent host change or automatic privileged action was added. Issuance and each phase must recheck current capacity.

## Independent inputs

The private generator uses the installed G1 family 10 world, 20 by 12 metres, perimeter walls, the SFM planner, 0.30 m radius and 1.1 m/s. The 24 bindings cover approved engineering seed anchors and population cases. They are not a scientific panel or a complete schedule of new episode seeds. The exact scenario files reside under ~/cardx_g2_475316c/reset-worlds. The expected starts, waypoints and hashes are in g2/independent_reset.json. Gazebo numeric handles are resolved at reset subject to scoped names and the independent start digest. Drive parameters are derived from the Jackal files. Historical G1 startup logged a 50 ms resolver cadence. The 10 ms physics interval and 100 ms policy interval are unchanged. A missing resolver sample at the decision boundary, nonzero reset state or conflicting physical evidence must reject the transaction. The world bounds are explicit engineering assumptions.

src/cardx/g2_live.py connects the reserved Windows session to g2/worker.py via stdio. The worker checks the pin, grant, phase, journal and scene before ROS initialization. Controller output, command token, lifecycle, wheel targets and motion are checked separately. No proof of exact internal controller restoration is claimed. The private world must start paused without uncharged physics. Startup, ROS time alignment, entity naming, native collisions, physical reset, SAC updates, phase orchestration and recovery still require live qualification. Only a bound case can be opened. There is no unattended six-phase campaign command qualified for use.

## Checks and authorization

127 Windows tests passed in 46.04 s with 12 existing Gymnasium warnings. A previous run failed test_physical_resume_and_frozen_selection[True] once. The targeted rerun and the final full suite passed. Cause unresolved. 17 WSL tests and 2 native CTests passed offline.

In WSL after the private build described in G2_STARTUP_REVIEW.md:

~~~bash
cd ~/arena_ws
source cardx_environment/scripts/setup_environment.sh
cd /mnt/d/Thesis/Implementation/cardx-pipeline/g2
python -B reset_manifest.py
python -B -m unittest test_worker test_startup test_driver test_endpoint test_overlay
ctest --test-dir ~/cardx_g2_475316c/exp-build --output-on-failure
~~~

Use the offline CLI commands in G2_ENGINEERING_REVIEW.md. The final request-only digest is 96137b11ae5a035a5486921fe4071524d4eb73e797d6b130cbe5ab94f53ec7f5. The manifest, runtime and environment hashes were independently recomputed from the saved request. Approval requires the independent reviewer to verify the request and place the approved canonical digest at research/architecture_a/G2_ENGINEERING_APPROVED_SHA256.txt. No self-pinning. No duplicate issue or automatic renewal. The 20000 interaction and 10800 second ceilings and all six phase caps remain unchanged.

NO_GO_CARDX_GAZEBO_INTEGRATION

WAIT_AT_CARDX_GAZEBO_INTEGRATED_ENGINEERING_REVIEW
