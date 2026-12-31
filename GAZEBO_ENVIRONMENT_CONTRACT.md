# arena-jackal-gt118-v1

Status: test consumer only. A fixture identity includes the fixture prefix and SHA256 of the canonical contract. No production donor exists.

## Differences from the reference

H10 is the integrated search default. H15_RANDOMIZED_V1 is a separate circle spawn with randomized ORCA radii 0.3–0.5 m and speeds 0.5–1.5 m/s, 12 × 12 m bounds, a 0.3 m holonomic robot, 5 m visibility, 1 m/s speed, 0.25 s steps and a 200-step limit. H10 exports all rows with a detected count. H15 filters by range. The G1 dense authored world spans 20 × 12 m. The archived random mannequin launch uses SFM, navmesh and wall_projection (benchmarks/driven-n15-1Kb2iT/launch.log:28). Neither world geometry nor behavior establishes H15 equivalence.

The proposed engineering target is one differential-drive Jackal with a four-wheel skid-steer base. The controller caps are ±2 m/s and ±4 rad/s. Our conservative normalized float32 action [a,b] in [-1,1] maps to body forward a m/s and yaw rate 2b rad/s, zero lateral command. The wheel-inclusive half extents 0.229 and 0.207795 m give a bounding disc of 0.30922445 m. A conservative geometric alarm is distinct from a native contact. No transfer from holonomic policies. The initial target has 15 people, 0.3 m goal tolerance, 500 decisions at 0.1 s. The CLI fixture uses a separate two-decision horizon, nearby goal and stationary scripted people. No live claim about SFM speed, ORCA parity or scene repeatability.

## Observation and transition

Map frame, SI, privileged float32[118]. Indices 0–1 position, 2–3 world velocity, 4–5 fixed goal, 6 disc radius, 7–8 nearest visible signed clearance, 9–12 nearest relative position and velocity, 13–14 next two gaps, 15 visible count. Slots 16–115 contain 20 relative x,y,vx,vy,radius tuples sorted by gap with stable ID order for ties. Zero padding, 15 m missing gap sentinel, 5 m center range. Last two entries are sin(yaw), cos(yaw). Angular speed stays in telemetry. LiDAR is not a policy input. A sensor-only policy requires another contract.

Each request binds sequence, environment digest, operation, seed or episode plus clock and action. Require a fresh unique episode on reset, explicit seed, zero robot twist, clear initial state, verified controller reset and roster. Each response must bind the request digest, native DART, paused status, exactly-once acknowledgement and full interval. Require ten aligned 10 ms frames with unchanged goal, stable IDs and radii, and a final clock exactly 100 ms later. Errors invalidate the episode before learner delivery. No wall-time stepping.

Minimum gap combines swept piecewise linear relative motion, pre-resolution human minimum and obstacle interval minimum. Physical human/obstacle flags and geometry remain distinct. Any contact or nonpositive gap overrides reward success, terminates and precludes clean success, including an earlier collision in the same interval. A goal without harm terminates. Horizon alone truncates. H4 uses actual world velocity and minimum interval clearance. No invented native reward. Infrastructure errors propagate separately.

The fixture supplies synthetic flags. The ROS codec requires map-aligned pose and roster with base_link twist, and exercises serialization only. Live TF, stamped command acknowledgement, motion during reset, initial scene digest including pedestrian goals, clock settlement, independent DART detection, continuous sub-tick bounds and transport timeouts must be verified at the producer. A nominal 10 Hz endpoint or a mannequin mesh cannot establish these facts.
