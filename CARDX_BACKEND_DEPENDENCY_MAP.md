# Dependency map

Paths below are relative to src/cardx at f150715 unless otherwise stated. The critical boundary is the environment object plus its identity, replay and recovery data.

| Path and lines | Dependency and effect |
|---|---|
| cli.py:8–40, integrated/baseline_pipeline.py:40–95,215–276,320 onward | CLI dispatch, H10 baseline binding, reservations, manifest and receipt verification, STOP boundaries. |
| config.py:21,49, environment_profile.py:4–55, integrated/baseline_design.py:43–60, integrated/seed_blocks.py:11–43 | H10/H15 profile hashes, offsets, case partitions and block seeds. No live Gazebo allocation. |
| backends.py:4–18, run.py:234–240, evaluation.py:14–32, h2/population.py:89–115 | Common construction. Existing production callers explicitly choose CrowdNav. Validation uses val case counters. Training prefix and reset observers depend on PilotEnvironment. |
| crowdnav.py:20–127,178–195,202–240,248–317 | Task defaults, ORCA, feedback fields, resource guards, position clipping, normalized action scaling, timeout and ground truth reward. Raw circle default 20 overridden to 10 by environment.py:10,30–43. |
| _vendor/crowd_sim/envs/crowd_sim_var_num.py:64–152,303–365,366–464,465 onward | Agent spawning, phase seed offsets and counters, native integration and pre-step danger/collision/goal/timeout reward. Base crowd_sim.py:121–151,485–565 owns FOV, goal switching and visibility. |
| environment.py:13–26,30–96, observation.py:9–13,66–131 | Val steps temporarily switch phase to train. Human count, sim.robot, sim.humans, relative fields, range, stable gap sorting and padding. |
| safety.py:8–26, event_reward.py:99–162,467–487, evaluation.py:30–80 | Native and endpoint overlap flags, clearances, clean success, identity and per-human validation. Empty roster cannot use the original min iterator. |
| scenarios.py:8–21,59–99,136, recording.py:18–51, transitions.py:26–29 | Scenario state hashing, reset counters, robot state in recorder, 116-wide pre/post single-learner archives. |
| checkpoint.py:72–116,123–190,192–240,277–369 | Learner and simulator RNG, robot/human state fingerprints, exact PilotEnvironment type, case counters, reset and prefix reconstruction. No valid physical Jackal restore. |
| learner.py:10–39, h2/live_train.py:21, h2/population.py:29–99,120–196 | SAC itself uses Gym spaces. H10 physical identity, learner RNG, cycles, snapshots, replay binding and event capture constrain callers. |
| experience/paired.py:15–93, experience/population.py:21–152,186–219 | Owner rings vs shared view, source IDs, campaign/contract, dynamic RAW dtype, reward recomputation, terminal capture. Fixture width 118, CrowdNav 116. |
| integrated/architecture_a_worker.py:5–16, integrated/baseline_physical.py:51–155,283 onward | 1931-byte RAW estimate, 116-wide baseline projection, RAM/disk, D root and independent grant checks. |
| integrated/architecture_a_physical.py:12–39,75 onward, integrated/population_physical.py:31–93,117–187,267 onward | Planning, physical prefix, continuation, donor validation, locked checkpoint verification. No Jackal physical worker. |
| reward.py:77, independent_panel_rewards.py:77–91, h4/components.py:11–44, h4/trajectory_screen.py:18–45 | Flat indexing and frozen 0.25 m progress bound. The original screen is analytic. It does not certify a 0.1 s drive. |
| integrated/literature.py:82–126, integrated/architecture_a.py:33–103,122–230, integrated/architecture_a_feedback.py:44–119 | Original holonomic prompt, grammar, admission, decisions and feedback. Fixture replaces task context only. |
| integrated/search_pipeline.py:19–113,115 onward, integrated/population_pipeline.py:110–185,247 onward | Fixed generation schedule, replay source, promotion, lock and verification. Original synthetic rows in integrated/architecture_a_fixture.py:7–30 stay separate. |
| gazebo.py:20–101,103–201, gazebo_fixture.py:14–114,115 onward, arena_codec.py:23–94 | Jackal frames, swept gaps, transaction rules, script, CDR codec and CLI. |

## WSL sources under ~/arena_ws

* cardx_environment/scripts/launch_scenario.sh:9–26, src/Arena/arena_bringup/launch/simulator/sim/sim.launch.py:217 and src/Arena/arena_runtime/arena_runtime/arena_runtime/sim/gazebo_simulator/gazebo_simulator.py:291,393–460,689–798,1077 implement native launch, multi-step, spawning and movement.
* Under src/Arena/arena_runtime/arena_runtime/arena_runtime, arena_runtime_node.py:781–813 handles driven start/advance and env/robot_manager/collision_tracker.py:59–74,132,172,295 samples geometry. Under src/Arena/arena_robots/arena_robots/robots/jackal, control.yaml:1–36, control.gazebo.yaml:3 and caps.yaml:24–33 specify skid steer, control rates and limits.
* src/Arena/humansim/arena_humansim/arena_humansim/core/agent_manager.py:1824–1838 integrates, resolves collisions and then builds frames. Final positions can conceal pre-resolution penetration.
* cardx_environment/tests/driven_benchmark.py:60–88,116–150 uses /clock, /arena/env_0/arena_peds, /arena/env_0/arena_env_node/jackal/{cmd_vel,odom,lidar} and /arena/sim_lifecycle/lockstep/{start,advance}. tests/reset_episode.py:37–60,91–117 checks lifecycle/reset_episode and state/episode under /arena/env_0/arena_env_node. tests/clearance.py:33–74 requires TF. tests/wall_contact.py:20–46 checks pose and collision_events. These are source endpoints, not a discovery snapshot of a running graph.
