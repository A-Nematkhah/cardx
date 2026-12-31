# G2 paused startup and capacity review

Integration code 6cafe0b32818a1021f95002019f5c32deac38cc4 on integration/arena-gazebo. This supersedes the startup and RAM observations in G2_MANNEQUIN_REVIEW.md. No live grant was issued.

## Startup path

The original Arena gazebo.launch.py at line 400 adds -r. The private paused-bringup prefix removes this flag, verifies the copied package and injects the world TickGate. OwnedWorld sets paused lockstep, disables automatic episode resets and retains 10 ms physics and ROS cadence, Jackal and native Gazebo. The original Arena files are unchanged. Do not run the original G1 launcher as a G2 worker.

The native plugin contacts a private Unix socket in Configure. The supervisor checks the peer UID and process group. PreUpdate requires an acknowledgement before every unpaused physics tick. Missing credit, invalid cadence or a lost owner terminates the dedicated server. A charged request has up to ten 10 ms ticks. The parent persists attempt progress before publishing a dispatch. The child verifies the independent pin, claim, grant, expiry, attempt journal, progress and request digest before exclusive consumption. Startup has no free ticks. If spawning Jackal needs physics before the first authorized request, startup fails. No initial motion allowance is inferred.

The held sensor reset at arena_runtime/sim/gazebo_simulator/gazebo_simulator.py lines 1309 onward may step more than once. The driver checks the held interval and reserves the last tick for a fresh zero command sample. A reset exceeding nine held ticks plus the final sample fails. Rejecting an invalid capture does not refund the dispatch. The worker monitors WSL available memory and the aggregate process tree against the G1 RSS used in admission. Windows guards remain in effect.

## Offline results

118 Windows tests passed with 12 existing Gymnasium bound warnings. 15 WSL tests passed including the native socket client, denied first tick, reset accounting and resource rejection. Two additional CTests passed. The native test directly invokes plugin callbacks with a local entity manager. It does not start Gazebo physics. The private startup, peer discovery, ROS lifecycle, body contacts and controller clearing remain unverified under real load. The Windows reserved launcher still needs an end-to-end binding of the supervised WSL authority, independent seed-specific scene and controller reset evidence. No phase runner is qualified to consume a grant. In particular, do not substitute an observed scene as its own expected reset proof.

## Capacity and decision

The independent CLI request and preflight agreed on 41fe155dd4f2891e711f7adea8da9ae4e3eff2762c4d716601aa81090b9e8aaf. This digest identifies an intermediate build. The independent approval pin is absent. Do not self-pin it.

Windows reported 5543170048 bytes free against 7597251560 required. The deficit was 2054081512 bytes. D had 220819398656 bytes free. In a separate diagnostic with the same digest and the Windows process resident, a one-time file cache reclaim reduced inactive file pages from 1522724864 to 1695744 bytes. The kernel returned EAGAIN on the full target. After 15 seconds the best free RAM was 6864826368 bytes, still 732425192 bytes short. This temporary change is not a passing admission. Additional host memory is required with WSL and the worker both active. No host configuration or threshold changed.

## Reproduce offline

After the experimental build in G2_MANNEQUIN_REVIEW.md, run in WSL:

~~~bash
cd ~/arena_ws
source cardx_environment/scripts/setup_environment.sh
G2=/mnt/d/Thesis/Implementation/cardx-pipeline/g2
BUILD=~/cardx_g2_475316c/exp-build
cmake -S "$G2" -B "$BUILD" -DCMAKE_BUILD_TYPE=Release -DCARDX_EXPERIMENTAL_BODY=ON
cmake --build "$BUILD" -j1 --target cardx_tick_gate gate_test
cd "$G2"
python -B startup.py
python -B -m unittest test_startup test_driver test_endpoint test_overlay
ctest --test-dir "$BUILD" --output-on-failure
~~~

Use the offline PowerShell commands in G2_ENGINEERING_REVIEW.md to reproduce the Windows suite, preflight and request. A rebuild requires fresh hashes. No physics, training, held-out access, LLM requests or spending occurred.

NO_GO_CARDX_GAZEBO_INTEGRATION

WAIT_AT_CARDX_GAZEBO_INTEGRATED_ENGINEERING_REVIEW
