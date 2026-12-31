# G2 experimental mannequin review

Code 7ecf67eac36d849d0b9ed9cb04ac22339f502eab on integration/arena-gazebo. This supersedes the geometry and resource observations in G2_ENGINEERING_REVIEW.md. Historical results remain unchanged.

## Isolation and evidence

The private copy in ~/cardx_g2_475316c/mannequin-exp preserves the original animated assets. The private PedSkeletonPlugin creates a separate gravity-disabled dynamic cylinder per actor and commands its pose and zero velocity each physics tick. The model uses the reported radius, a 1.66 m height, 0.85 m vertical offset and 70 kg nominal mass. These engineering assumptions and the fixed inertia tensor are uncalibrated. Pose commands can impart unrealistic impulses or lag under DART. No active collision, realism, traction or safe transfer claim follows from the SDF check.

The native witness records actor trajectory, body pose, collision ID and radius. Every tick must match the independently bound roster, map translation, collider table and HumanSim position or extrapolation. An offset over 0.1 mm fails closed. The actual effect of contacts on alignment requires live measurement. The Jazzy driver checks command echo, driven service duration and clocks. The endpoint requires an owned process group, private network namespace identifiers, DART and plugin mappings and separate reset acknowledgement. Library mappings alone cannot demonstrate active DART physics.

The endpoint is not a standalone launcher. Its parent must still own startup and teardown, bind the seeded scene independently, enforce the WSL resource and time limits, supply a single-use dispatch for each charged request and prove the controller cleared. G1 driven_benchmark.py starts driven mode after readiness. GazeboHost.unpause permits free-running. The unmodified G1 launcher also sources its own environment. Reusing that launcher directly would not establish accounting from the first tick or private plugin selection. A reset needing extra ticks must have those ticks reserved before advance. No arbitrary ROS graph may be used. No live supervisor, contiguous reset evidence or live SAC result was qualified.

## Offline evidence

114 Windows tests passed with 12 Gymnasium infinite bound warnings. Five ROS overlay and driver tests and two endpoint tests passed with callbacks and fixtures. Both native CTests passed. No ROS graph or physics was started. The private build can be reproduced on the inspected machine with overlay-v3 present.

~~~bash
cd ~/arena_ws
source cardx_environment/scripts/setup_environment.sh
G2=/mnt/d/Thesis/Implementation/cardx-pipeline/g2
BUILD=~/cardx_g2_475316c/exp-build
python -B "$G2/experiment.py"
cmake -S "$G2" -B "$BUILD" -DCMAKE_BUILD_TYPE=Release -DCARDX_EXPERIMENTAL_BODY=ON
cmake --build "$BUILD" -j1 --target body_test PedSkeletonPlugin cardx_witness contact_test
python -B "$G2/deployment.py"
ctest --test-dir "$BUILD" --output-on-failure
cd "$G2"
python -B -m unittest test_overlay test_driver test_endpoint
~~~

## Decision

Preflight and request independently produced f54b57c575c2586fddfe76b43d3fc57929c5f87dc9053463a197e3f1ddfc1403. No matching independent pin or grant exists. Do not pin this intermediate build to bypass missing supervision. Recalculate the digest after implementation changes.

Windows reported 5846061056 bytes available against 7597251560 required, a deficit of 1751190504. WSL file-cache reclamation helped temporarily but did not secure admission with dependencies loaded. WSL availability shares host RAM. D had 220879355904 bytes free. No host configuration, memory floor, budget or schedule changes. No attempt, elapsed grant time, API calls or spending. Use the PowerShell offline preflight in G2_ENGINEERING_REVIEW.md after freeing additional host RAM. Keep the one-use attempt unused until all requirements pass.

NO_GO_CARDX_GAZEBO_INTEGRATION

WAIT_AT_CARDX_GAZEBO_INTEGRATED_ENGINEERING_REVIEW
