# Source file guide

Every Git-tracked file from the baseline is listed. Paths resolve beneath source/. Reverse edges are static direct Python imports or native includes. Indirect runtime and class/API wiring are covered by the architecture and data-flow documents. Line numbers refer to the packaged bytes.

## .gitattributes

Pins LF for Python, JSON, Markdown and selected metadata. RVO2 working-copy bytes can differ from Git blobs. Size 20 bytes. SHA-256 `d711b6ba64c7208f3059111e2a74a2453348584bef1fec237198ad08befe28b9`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Git checkout patterns → Normalized Git blobs.
- Direct dependencies: Git. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. NEW_IMPLEMENTATION.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Release snapshot.

## .gitignore

Excludes virtualenvs, build products, caches, scratch data and runs. Size 137 bytes. SHA-256 `d8d428cc54430ed479fff10ac28692bb56041b438c6168fc183ebe9394fa5cce`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Working-tree paths → Status filter.
- Direct dependencies: Git. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. NEW_IMPLEMENTATION.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Baseline hygiene.

## LICENSE-CrowdNav.txt

MIT notice of the extracted simulator. Size 1069 bytes. SHA-256 `80bac5b771dfc0812273b8a482558b02116d1c78c8d6beb7a17dfd7ff584a139`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Distribution → Attribution.
- Direct dependencies: none. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: engineering documentation. COPIED_UNCHANGED.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Retain with simulator.

## PROVENANCE.json

Reference revisions, path map and source/destination hashes. Size 15914 bytes. SHA-256 `d75216bca11a54e2ddf408ded6ca5ce0d994df62d85ceb363e957c2eec1649a0`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Digests → Provenance inventory.
- Direct dependencies: Git. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: engineering documentation. NEW_IMPLEMENTATION.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Foundation source identity.

## README.md

Build, native train/resume/validate, numeric reward and archive operating instructions. Size 3008 bytes. SHA-256 `61bdb37cd7416ceccac4d84dda074a4fd8d54386d53b20a289a5dabbe7bf8d9b`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: PowerShell commands → Runnable workflow.
- Direct dependencies: pyproject; cardx.cli. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: engineering documentation. NEW_IMPLEMENTATION.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Installation contract.

## configs/native-h10-smoke.json

Sets seed 1, 128 steps, 64 checkpoint, 32 shard, one thread and one separate validation episode. Size 182 bytes. SHA-256 `386f14740d3ddb2d822a312b79bad2bdd68ca82465f94861ffa68c58038006fd`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Experiment constants → Config and scenario reservation.
- Direct dependencies: Config. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. NEW_IMPLEMENTATION.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Native control example.

## docs/ARCHITECTURE.md

Original component, licence and checkpoint description. Size 2555 bytes. SHA-256 `1e095c1407b39ec4e9fcbe98394ddb5748f7f9b397c70cf844442f9b136eafab`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Foundation → Engineering summary.
- Direct dependencies: PROVENANCE.json. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: engineering documentation. NEW_IMPLEMENTATION.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Historical record.

## docs/PARITY.json

Original four trajectory hashes, 45 learner snapshots summary and two validation outcomes comparison. Size 1023 bytes. SHA-256 `b4ba602d56d62bef51405e113743d381970934ac36e68ea6b7cdd42663ca9bf9`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Reference harness → Comparison receipt.
- Direct dependencies: tests/reference_parity.py. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: engineering documentation. NEW_IMPLEMENTATION.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Regression anchor.

## docs/READINESS_FA.md

Original Persian engineering readiness decision and measured scope. Size 3563 bytes. SHA-256 `ae1cc676a32d91b173c1ee70503e40d8cd63f20cd5f55918e553b190b9a1e862`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Verification artifacts → Decision.
- Direct dependencies: PARITY.json; VERIFICATION.json. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: engineering documentation. NEW_IMPLEMENTATION.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Historical record.

## docs/VERIFICATION.json

Original clean install, CLI/resource, validation and wheel receipts. Size 2323 bytes. SHA-256 `530f8e65458e4d9f3e316c693dcaeff176bb16813fa2fa074d1ef77be8a0f1fa`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: CLI and pytest → Machine-readable evidence.
- Direct dependencies: tools, wheels. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: engineering documentation. NEW_IMPLEMENTATION.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Reproduction target.

## pyproject.toml

Setuptools package metadata, exact top-level runtime pins, Pytest extra and console script. Size 479 bytes. SHA-256 `33fdeb87e5c3a965b7cbffdc376d0189207c428e4d4e72bfb9df08b22802395c`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Python 3.10 build context → Wheel and cardx entry point.
- Direct dependencies: setuptools; wheel. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. NEW_IMPLEMENTATION.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Runtime distribution.

## requirements-win-py310.txt

Windows transitive constraints. Backend and artifact hashes are unspecified. Size 474 bytes. SHA-256 `a195ab513b4d17dd54f01b02c513ec4f96e716e31651a2a83633493faaac32ba`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: pip resolver → Pinned resolved versions.
- Direct dependencies: pip. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. NEW_IMPLEMENTATION.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Strengthen reproducibility.

## src/cardx/__init__.py

Package-level identification with no startup orchestration. Size 0 bytes. SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Import → Namespace.
- Direct dependencies: none. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. NEW_IMPLEMENTATION.
- Evidence and limitations: see supporting evidence where applicable. observed proof limited to admitted scope.
- Research role: Package marker.

## src/cardx/_vendor/__init__.py

Namespace for extracted simulator source. Size 0 bytes. SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Import → Namespace.
- Direct dependencies: none. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. UNKNOWN_PROVENANCE.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Vendor boundary.

## src/cardx/_vendor/crowd_nav/__init__.py

Namespace for vendor policy helpers. Size 0 bytes. SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Import → Namespace.
- Direct dependencies: none. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. UNKNOWN_PROVENANCE.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Vendor boundary.

## src/cardx/_vendor/crowd_nav/policy/__init__.py

Policy package marker without training registration. Size 0 bytes. SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Import → Namespace.
- Direct dependencies: none. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. UNKNOWN_PROVENANCE.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Vendor boundary.

## src/cardx/_vendor/crowd_nav/policy/orca.py

ORCA wraps persistent PyRVOSimulator per human, loads nearby state and computes ActionXY. Robot is excluded by caller in baseline. Size 6108 bytes. SHA-256 `37609aab5e5ebdd0068673187cc78f8a6a0adb853c6f0fa2d8eb22ad9316fcff`.

- Symbols and line anchors: ORCA:7, __init__:8, predict:64.
- Input and output: JointState and config → ActionXY.
- Direct dependencies: cardx._vendor.crowd_nav.policy.policy, cardx._vendor.crowd_sim.envs.utils.action, numpy, rvo2. Direct consumers: src/cardx/_vendor/crowd_nav/policy/policy_factory.py, src/cardx/_vendor/crowd_sim/envs/crowd_sim.py.
- Runtime and origin: active H10 path. COPIED_AND_ADAPTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Human behavior extension point.

## src/cardx/_vendor/crowd_nav/policy/policy.py

Base vendor policy and destination helper. Size 889 bytes. SHA-256 `ed6386685c29b2a8089cf41f7a53fc323cb0a8f39af38851bceeac0cd02d28c7`.

- Symbols and line anchors: Policy:5, __init__:6, predict:22, reach_destination:30.
- Input and output: Config and agent state → Policy interface.
- Direct dependencies: abc, numpy. Direct consumers: src/cardx/_vendor/crowd_nav/policy/orca.py, src/cardx/_vendor/crowd_nav/policy/social_force.py, src/cardx/_vendor/crowd_nav/policy/srnn.py.
- Runtime and origin: active H10 path. COPIED_UNCHANGED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Alternative agent policy boundary.

## src/cardx/_vendor/crowd_nav/policy/policy_factory.py

Policy name mapping to ORCA, SRNN, Social Force and none. Size 459 bytes. SHA-256 `1103a25027bd57b90991b566351d3fe240ceee67c7463db41d48029c92007ab0`.

- Symbols and line anchors: none_policy:2.
- Input and output: Name → Factory.
- Direct dependencies: cardx._vendor.crowd_nav.policy.orca, cardx._vendor.crowd_nav.policy.social_force, cardx._vendor.crowd_nav.policy.srnn. Direct consumers: src/cardx/_vendor/crowd_sim/envs/utils/agent.py.
- Runtime and origin: active H10 path. COPIED_AND_ADAPTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Pedestrian models.

## src/cardx/_vendor/crowd_nav/policy/social_force.py

Alternative goal-attraction and exponential repulsion with Euler velocity and radial clip. Inactive in CLI. Size 2390 bytes. SHA-256 `9dbaaebcdcea7acaed619c84f7b378db9809818c92d3d02d643bd694492c1dac`.

- Symbols and line anchors: SOCIAL_FORCE:5, __init__:6, predict:11.
- Input and output: Joint agent state → ActionXY.
- Direct dependencies: cardx._vendor.crowd_nav.policy.policy, cardx._vendor.crowd_sim.envs.utils.action, numpy. Direct consumers: src/cardx/_vendor/crowd_nav/policy/policy_factory.py.
- Runtime and origin: packaged inactive alternative. COPIED_AND_ADAPTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. outside active H10 path.
- Research role: Alternative simulator condition.

## src/cardx/_vendor/crowd_nav/policy/srnn.py

Base holonomic radial clip and dormant rotational clip. SRNN label is used for action conversion. Size 1742 bytes. SHA-256 `64e352f35694ea07c79a179a41415649d415d4408ceed520ab4e1876778b2d07`.

- Symbols and line anchors: SRNN:7, selfAttn_merge_SRNN:47, __init__:8, clip_action:17, __init__:48.
- Input and output: Command and v_pref → ActionXY or ActionRot.
- Direct dependencies: cardx._vendor.crowd_nav.policy.policy, cardx._vendor.crowd_sim.envs.utils.action, numpy. Direct consumers: src/cardx/_vendor/crowd_nav/policy/policy_factory.py.
- Runtime and origin: active H10 path. COPIED_AND_ADAPTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Motion contract.

## src/cardx/_vendor/crowd_sim/__init__.py

Package marker, local classes are used directly. Size 0 bytes. SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Import → Namespace.
- Direct dependencies: none. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. UNKNOWN_PROVENANCE.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Vendor boundary.

## src/cardx/_vendor/crowd_sim/envs/__init__.py

Namespace, extracted simulator can be imported directly. Size 0 bytes. SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Import → Namespace.
- Direct dependencies: none. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. UNKNOWN_PROVENANCE.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Vendor boundary.

## src/cardx/_vendor/crowd_sim/envs/crowd_sim.py

Base simulator config, sensors, goal changes, human actions and legacy branches. Parent methods construct per-human neighborhoods. Size 33814 bytes. SHA-256 `d9b1d12ddfece11c95f5e388b6237b98ad6257b20229b5a148e7f13840db0f63`.

- Symbols and line anchors: CrowdSim:18, __init__:23, configure:87, set_robot:184, generate_random_human_position:188, generate_circle_crossing_human:199, update_last_human_states:239, get_true_human_states:272, generate_robot_humans:283, smooth_action:311, reset:357, update_human_goals_randomly:411, update_human_goal:449, calc_offset_angle:484, detect_visible:509, get_num_human_in_fov:554, last_human_states_obj:572, calc_reward:584, generate_ob:659, get_human_actions:676, step:701, render:746, calcFOVLineEndPoint:759.
- Input and output: Config and agent states → Human actions and state bookkeeping.
- Direct dependencies: cardx._vendor.crowd_nav.policy.orca, cardx._vendor.crowd_sim.envs.utils.action, cardx._vendor.crowd_sim.envs.utils.human, cardx._vendor.crowd_sim.envs.utils.info, cardx._vendor.crowd_sim.envs.utils.robot, cardx._vendor.crowd_sim.envs.utils.state, copy, gym, logging, matplotlib, matplotlib.lines, matplotlib.pyplot, numpy, numpy.linalg, random, rvo2. Direct consumers: src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py.
- Runtime and origin: active H10 path. COPIED_AND_ADAPTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Base simulator.

## src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py

Active reset/seed/step/Native reward. Contains legacy variable-count, unicycle, future-danger and render branches outside training path. Size 30446 bytes. SHA-256 `5a5e8abd3600a1f199051fb3d55a54f9b119b3b250d7d6afe1b7133492a460b7`.

- Symbols and line anchors: CrowdSimVarNum:13, __init__:18, configure:31, set_robot:37, generate_robot_humans:64, generate_circle_crossing_human:116, calc_human_future_traj:152, generate_ob:233, update_human_pos_goal:284, reset:303, step:366, calc_reward:465, render:564, calcFOVLineEndPoint:577.
- Input and output: Phase, state and command → Reward, observation, outcome.
- Direct dependencies: cardx._vendor.crowd_sim.envs.crowd_sim, cardx._vendor.crowd_sim.envs.utils.action, cardx._vendor.crowd_sim.envs.utils.human, cardx._vendor.crowd_sim.envs.utils.info, cardx._vendor.crowd_sim.envs.utils.state, copy, gym, matplotlib, matplotlib.lines, matplotlib.pyplot, numpy, numpy.linalg. Direct consumers: src/cardx/crowdnav.py.
- Runtime and origin: active H10 path. COPIED_AND_ADAPTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Transition kernel and benchmark.

## src/cardx/_vendor/crowd_sim/envs/utils/__init__.py

Simulator utility namespace. Size 0 bytes. SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Import → Namespace.
- Direct dependencies: none. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. UNKNOWN_PROVENANCE.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Vendor boundary.

## src/cardx/_vendor/crowd_sim/envs/utils/action.py

Namedtuple action ABI for holonomic and rotational paths. Size 132 bytes. SHA-256 `643a2ebf410f503e8d667baa154d12254eaa9efcbbb45cd1ab265fb31887ed5b`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Velocity components → ActionXY / ActionRot.
- Direct dependencies: collections. Direct consumers: src/cardx/_vendor/crowd_nav/policy/orca.py, src/cardx/_vendor/crowd_nav/policy/social_force.py, src/cardx/_vendor/crowd_nav/policy/srnn.py, src/cardx/_vendor/crowd_sim/envs/crowd_sim.py, src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py, src/cardx/_vendor/crowd_sim/envs/utils/agent.py.
- Runtime and origin: active H10 path. COPIED_UNCHANGED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Kinematics ABI.

## src/cardx/_vendor/crowd_sim/envs/utils/agent.py

Agent traits, randomized speed/radius, world-frame integration and reach test. Size 6621 bytes. SHA-256 `36ff5ed2881ded29753711d381eed7162e6191f20200e3bd51b757d5ef3208c5`.

- Symbols and line anchors: Agent:10, __init__:11, print_info:39, sample_random_attributes:44, set:52, set_list:67, get_observable_state:78, get_observable_state_list:81, get_observable_state_list_noV:84, get_next_observable_state:87, get_full_state:100, get_full_state_list:103, get_full_state_list_noV:106, get_position:110, set_position:113, get_goal_position:117, get_velocity:120, set_velocity:124, act:130, check_validity:137, compute_position:143, step:170, one_step_lookahead:185, reached_destination:194.
- Input and output: State, action, dt → Updated agent and observable state.
- Direct dependencies: abc, cardx._vendor.crowd_nav.policy.policy_factory, cardx._vendor.crowd_sim.envs.utils.action, cardx._vendor.crowd_sim.envs.utils.state, logging, numpy, numpy.linalg. Direct consumers: src/cardx/_vendor/crowd_sim/envs/utils/human.py, src/cardx/_vendor/crowd_sim/envs/utils/robot.py.
- Runtime and origin: active H10 path. COPIED_AND_ADAPTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Motion and control comparisons.

## src/cardx/_vendor/crowd_sim/envs/utils/human.py

Human adapter converts neighbor states to JointState and calls selected policy. Size 1184 bytes. SHA-256 `871077def892b305918881ab543476bbff30e9caf5c893e09f9ce53c4b4ee61d`.

- Symbols and line anchors: Human:5, __init__:7, act:14, act_joint_state:26.
- Input and output: Neighbor states → ActionXY / action.
- Direct dependencies: cardx._vendor.crowd_sim.envs.utils.agent, cardx._vendor.crowd_sim.envs.utils.state. Direct consumers: src/cardx/_vendor/crowd_sim/envs/crowd_sim.py, src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py.
- Runtime and origin: active H10 path. COPIED_AND_ADAPTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Behavior variation.

## src/cardx/_vendor/crowd_sim/envs/utils/info.py

Simulator outcome tagged classes with text. Size 702 bytes. SHA-256 `ed0363b00921aa9f9e3439da074e52ea5905d21c6b2976c2bb3e969bc25d6209`.

- Symbols and line anchors: Timeout:1, ReachGoal:9, Danger:17, Collision:25, OutRoad:32, Nothing:39, __init__:2, __str__:5, __init__:10, __str__:13, __init__:18, __str__:21, __init__:26, __str__:29, __init__:33, __str__:36, __init__:40, __str__:43.
- Input and output: Outcome or distance → Info object.
- Direct dependencies: none. Direct consumers: src/cardx/_vendor/crowd_sim/envs/crowd_sim.py, src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py.
- Runtime and origin: active H10 path. COPIED_UNCHANGED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Outcome versioning.

## src/cardx/_vendor/crowd_sim/envs/utils/robot.py

Robot agent calls policies via JointState in alternate non-SAC modes. Size 626 bytes. SHA-256 `73d78682bcfea52517719ac7617d5d3b454077551f30d5e146dfd53e3baf698c`.

- Symbols and line anchors: Robot:5, __init__:6, act:10, actWithJointState:19.
- Input and output: Neighbor states → Action from vendor policy.
- Direct dependencies: cardx._vendor.crowd_sim.envs.utils.agent, cardx._vendor.crowd_sim.envs.utils.state. Direct consumers: src/cardx/_vendor/crowd_sim/envs/crowd_sim.py.
- Runtime and origin: active H10 path. COPIED_AND_ADAPTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Control alternatives.

## src/cardx/_vendor/crowd_sim/envs/utils/state.py

Namedtuple full/observable state and joint container for policies. Size 1584 bytes. SHA-256 `c16f977102b9fa6a0e5230a50f67da631295f18b5b5e7f46449aced958e25eca`.

- Symbols and line anchors: JointState:10, __init__:13, to_flatten_list:32.
- Input and output: Scalar world data → JointState / row.
- Direct dependencies: collections, numpy. Direct consumers: src/cardx/_vendor/crowd_sim/envs/crowd_sim.py, src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py, src/cardx/_vendor/crowd_sim/envs/utils/agent.py, src/cardx/_vendor/crowd_sim/envs/utils/human.py, src/cardx/_vendor/crowd_sim/envs/utils/robot.py.
- Runtime and origin: active H10 path. COPIED_UNCHANGED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: State ABI.

## src/cardx/checkpoint.py

CPU pilot adapter, prefix reconstruction, fingerprints, RNG snapshots, per-step SB3 integration and isolated evaluation guard. Size 12954 bytes. SHA-256 `b0c00b991ceab62477ebefe8f51e379199c3d9a40901ab4709e6f8ef0b855911`.

- Symbols and line anchors: fingerprint:37, rng_state:68, restore_rng:75, resolve_identity:81, simulator_fingerprint:98, PilotEnvironment:110, components:138, advance:153, save_checkpoint:174, restore_checkpoint:223, isolated_evaluation:282, replay_fingerprint:298, add:41, __init__:113, reset:121, step:130.
- Input and output: Model, identity, directory → Model, replay, state and verified cursor context.
- Direct dependencies: cardx.environment, cardx.files, cardx.scenarios, copy, gzip, hashlib, importlib.metadata, io, json, numpy, pathlib, pickle, random, rvo2, stable_baselines3, stable_baselines3.common.monitor, stable_baselines3.common.vec_env, sys, time, torch, uuid. Direct consumers: src/cardx/evaluation.py, src/cardx/recording.py, src/cardx/run.py, tests/reference_parity.py, tests/test_foundation.py, tests/test_transition_archive.py.
- Runtime and origin: active H10 path. COPIED_AND_ADAPTED.
- Evidence and limitations: test_recording_preserves_training_and_checkpoint_continuation. observed proof limited to admitted scope.
- Research role: Exact resume contract and learner boundary.

## src/cardx/cli.py

Dispatches train and validate and emits JSON. Size 1160 bytes. SHA-256 `9d620ed1fc0766b4df02a351e03a0da442894d1b967b857b375d410d9fb25cfb`.

- Symbols and line anchors: main:9.
- Input and output: Command line → Receipts on stdout.
- Direct dependencies: argparse, cardx.run, json, pathlib. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: active H10 path. NEW_IMPLEMENTATION.
- Evidence and limitations: actual CLI (independent subprocess). see purpose and origins.
- Research role: User entry point.

## src/cardx/config.py

Frozen run config, integer, positivity, wrap and reservation checks. Size 1567 bytes. SHA-256 `79ae7077284938491cb5a646fae01d5fc3288397e2179d5a01d9257154e4a07c`.

- Symbols and line anchors: Config:9, __post_init__:19, load:36.
- Input and output: JSON → Validated Config.
- Direct dependencies: cardx.scenarios, dataclasses, json. Direct consumers: src/cardx/run.py, tests/test_foundation.py.
- Runtime and origin: build/install or import namespace. NEW_IMPLEMENTATION.
- Evidence and limitations: test_scenario_budget_and_disjoint_reservations. see purpose and origins.
- Research role: Experiment design.

## src/cardx/crowdnav.py

Assembles a headless legacy config, maps outcome flags and derives feedback features. Size 9689 bytes. SHA-256 `238c161dbec12db002f4bc7de63f5c215881f192d9b6177b2ab62fee1b4d88a9`.

- Symbols and line anchors: _ns:36, build_config:40, _episode_flags:144, extract_feedback_state_from_obs:167, CrowdNavEnv:188, make_crowdnav_env:258, __init__:193, sim:209, seed:212, reset:218, step:223, close:254.
- Input and output: Config and command → Legacy four-tuple.
- Direct dependencies: cardx._vendor.crowd_sim.envs.crowd_sim_var_num, cardx.observation, gym, math, numpy, types, typing. Direct consumers: src/cardx/environment.py.
- Runtime and origin: active H10 path. PARTIALLY_EXTRACTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Simulation ABI.

## src/cardx/environment.py

Adapts Gym to Gymnasium, sets H10 and supports replacing scalar reward; validation keeps circle Native. Size 2323 bytes. SHA-256 `ad184afaff50b9558713e05e2d4d155611d9f33a1b5270232b725e07f08deb04`.

- Symbols and line anchors: step_circle_gt:9, SACEnvironment:26, __init__:27, reset:38, step:48, close:59.
- Input and output: Phase, seed, reward callable, action → Five-tuple.
- Direct dependencies: cardx.crowdnav, cardx.reward, gymnasium, numpy. Direct consumers: src/cardx/checkpoint.py.
- Runtime and origin: active H10 path. PARTIALLY_EXTRACTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Reward/environment boundary.

## src/cardx/evaluation.py

Deterministic native rollout, initial hashes and task/safety metrics. Size 3332 bytes. SHA-256 `7ea5b7c6b0f484c8b435363c9076cb83a2d478d7e8924f252a032c776104f976`.

- Symbols and line anchors: evaluate:7, run:9.
- Input and output: Model and validation reservation → Episode rows and timing.
- Direct dependencies: cardx.checkpoint, cardx.scenarios, hashlib, numpy. Direct consumers: src/cardx/run.py, tests/reference_parity.py.
- Runtime and origin: active H10 path. REIMPLEMENTED.
- Evidence and limitations: test_native_entry_points_resume_and_validate; reference parity. observed proof limited to admitted scope.
- Research role: Independent evaluation.

## src/cardx/files.py

Atomic binary/text publication and streaming SHA-256. Size 1217 bytes. SHA-256 `472c00a3f1d7ef763c01d432e3dc55f9d321663ea3ffbbe6e315bb078dd837a0`.

- Symbols and line anchors: atomic_output:16, atomic_write_bytes:31, atomic_write_text:36, file_sha256:40.
- Input and output: Bytes/text or path → Published file/digest.
- Direct dependencies: __future__, contextlib, hashlib, os, pathlib, tempfile, typing. Direct consumers: src/cardx/checkpoint.py, src/cardx/recording.py, src/cardx/run.py, src/cardx/transitions.py.
- Runtime and origin: active H10 path. PARTIALLY_EXTRACTED.
- Evidence and limitations: see supporting evidence where applicable. observed proof limited to admitted scope.
- Research role: Evidence integrity.

## src/cardx/observation.py

116-field float32 ABI from surface-sorted relative humans and global robot state. Size 4381 bytes. SHA-256 `293c101eab5fd390867009214a9a752ad317a87c4b6490c57154f8ba4220ae76`.

- Symbols and line anchors: _human_in_robot_fov:15, _detected_human_num:43, _human_features:69, flatten_observation:106, dist_at:91.
- Input and output: Simulator → Fixed-width array.
- Direct dependencies: __future__, math, numpy, typing. Direct consumers: src/cardx/crowdnav.py.
- Runtime and origin: active H10 path. COPIED_UNCHANGED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Candidate reward ABI.

## src/cardx/recording.py

Environment observer, transition and checkpoint publication link. Size 2757 bytes. SHA-256 `91ef425d7e33d5b4d9ee17874f32c110a373da6961f5995e7a0178abc9aa83bc`.

- Symbols and line anchors: TrainingObserver:7, publish_checkpoint:38, checkpoint_link:53, __init__:10, reset:14, step:17.
- Input and output: Live transition and model → Archive rows and verified link.
- Direct dependencies: cardx.checkpoint, cardx.files, cardx.safety, cardx.transitions. Direct consumers: src/cardx/run.py, tests/test_transition_archive.py.
- Runtime and origin: active H10 path. PARTIALLY_EXTRACTED.
- Evidence and limitations: test_recording_preserves_training_and_checkpoint_continuation. observed proof limited to admitted scope.
- Research role: Recorder integration.

## src/cardx/reward.py

AST validates numeric programs, compiles finite scoped outputs. Size 9208 bytes. SHA-256 `e031e5ae56f2c1d979618bd25ac07a40475486ad73d333e98be4a63e3d0e0480`.

- Symbols and line anchors: _invalid:25, _path:29, _NumericBody:40, _set_component:151, compile_numeric_reward:157, RewardEvaluationError:195, _scalar_reward:199, generic_visit:41, visit_Name:46, visit_Constant:51, visit_BinOp:60, visit_Dict:70, visit_Subscript:76, visit_Attribute:90, visit_Call:95, visit_Assign:105, visit_AugAssign:126, visit_Import:133, visit_Return:138, evaluate:188, valid_index:79.
- Input and output: Reward text and observations → Callable and scalar.
- Direct dependencies: ast, collections.abc, numpy, typing. Direct consumers: src/cardx/environment.py, src/cardx/run.py, src/cardx/transitions.py, tests/reference_parity.py, tests/test_foundation.py, tests/test_transition_archive.py.
- Runtime and origin: active H10 path. PARTIALLY_EXTRACTED.
- Evidence and limitations: test_finite_reward_contract; test_episode_boundaries_and_numeric_relabeling. observed proof limited to admitted scope.
- Research role: Reward synthesis validation boundary.

## src/cardx/run.py

Orchestrates training, restore, validation, hashes, deterministic settings and receipt publication. Size 6766 bytes. SHA-256 `62b2058b8da58b0d32636f5773e56e4e0813677682cff78cf179bac39f7f6bd4`.

- Symbols and line anchors: deterministic_cpu:22, _reward_and_identity:35, _settings:46, _receipt:53, train:64, _advance_run:96, validate:127, _validate:135.
- Input and output: Config, horizon, reward, run directory → Checkpoints and receipts.
- Direct dependencies: cardx.checkpoint, cardx.config, cardx.evaluation, cardx.files, cardx.recording, cardx.reward, cardx.scenarios, cardx.transitions, contextlib, dataclasses, hashlib, stable_baselines3, time, torch, uuid. Direct consumers: src/cardx/cli.py, tests/test_foundation.py.
- Runtime and origin: active H10 path. NEW_IMPLEMENTATION.
- Evidence and limitations: test_native_entry_points_resume_and_validate; actual CLI. observed proof limited to admitted scope.
- Research role: Budget and execution.

## src/cardx/safety.py

Defines collision semantics version and post-step signed clearance. Size 297 bytes. SHA-256 `5485480e9d6e721c877804ca1dfd51f3c72077ced9aeb681d21152dd36d410d6`.

- Symbols and line anchors: clearance:8.
- Input and output: Simulator → Distance.
- Direct dependencies: math. Direct consumers: src/cardx/recording.py, src/cardx/transitions.py.
- Runtime and origin: active H10 path. PARTIALLY_EXTRACTED.
- Evidence and limitations: indirect H10 smoke/parity where exercised. observed proof limited to admitted scope.
- Research role: Metrics versioning.

## src/cardx/scenarios.py

Effective seed intervals, overlap checks and hashed physical identities. Size 3589 bytes. SHA-256 `03aea962393972c146db6f2692ea06cbc0d915d23e5ad441782b19f3aaef724e`.

- Symbols and line anchors: canonical_digest:14, state_digest:20, Reservation:26, check_isolation:58, intervals:34.
- Input and output: Reservations and optional digests → Intervals or exception.
- Direct dependencies: dataclasses, hashlib, itertools, json. Direct consumers: src/cardx/checkpoint.py, src/cardx/config.py, src/cardx/evaluation.py, src/cardx/run.py, src/cardx/transitions.py.
- Runtime and origin: active H10 path. PARTIALLY_EXTRACTED.
- Evidence and limitations: test_scenario_budget_and_disjoint_reservations. observed proof limited to admitted scope.
- Research role: Partitioning and CRN.

## src/cardx/transitions.py

NPZ column schema, single writer, hash verification, rollback lineage and offline relabeling CLI. Size 9386 bytes. SHA-256 `5a035cfeb535250d3a69a3f9dcabcbe13f9e960c00832b1b41519acdd18270cf`.

- Symbols and line anchors: read_json:44, write_json:48, load_manifest:52, shard_head:73, verified_bytes:77, iter_shards:84, writer_lock:106, TransitionRecorder:120, open_recorder:170, relabel_shards:209, main:222, __init__:123, step:135, append:138, flush:147.
- Input and output: Recorded rows, cursor, reward source → Verified archive and numeric reward arrays.
- Direct dependencies: argparse, cardx.files, cardx.reward, cardx.safety, cardx.scenarios, contextlib, fcntl, hashlib, io, json, msvcrt, numpy, os, pathlib, re, time. Direct consumers: src/cardx/recording.py, src/cardx/run.py, tests/test_foundation.py, tests/test_transition_archive.py.
- Runtime and origin: active H10 path. COPIED_AND_ADAPTED.
- Evidence and limitations: all four tests in test_transition_archive.py. observed proof limited to admitted scope.
- Research role: Shared data source planning.

## tests/reference_parity.py

Opt-in subprocess comparison on train/val cases. Reference path defaults to absent and must be supplied. Size 4931 bytes. SHA-256 `3a7c9bad48d4bd86fd8eaad2467384a2a0e380025b89893ee57c26ff8f199aac`.

- Symbols and line anchors: probe:16, main:79, snapshot:59.
- Input and output: Explicit original checkout + installed imports → Per-route hashes, states and match receipt.
- Direct dependencies: argparse, card_plus.dataset.numeric_reward, cardx.checkpoint, cardx.evaluation, cardx.reward, hashlib, json, numpy, os, pathlib, research.gate1_v3.phase_0_6.pilot_checkpoint, stable_baselines3, subprocess, sys, torch. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: test only. NEW_IMPLEMENTATION.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Repeat migration verification.

## tests/test_foundation.py

Budget/wrap, scalar finite contract, Native train/resume/validation isolation and resource receipts. Size 1875 bytes. SHA-256 `3be452a2c3ee0f18e2259b75bbc06673e7753baa4e8b7b45d2034a9cfb2495b1`.

- Symbols and line anchors: test_scenario_budget_and_disjoint_reservations:13, test_finite_reward_contract:20, test_native_entry_points_resume_and_validate:26.
- Input and output: Pytest tmp_path → Three collected tests.
- Direct dependencies: cardx.checkpoint, cardx.config, cardx.reward, cardx.run, cardx.transitions, json, numpy, pytest. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: test only. NEW_IMPLEMENTATION.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Smoke regression.

## tests/test_transition_archive.py

Recorder recovery, corruption, reward parity and mid-episode continuation with short CPU learner. Size 7666 bytes. SHA-256 `12fa19f3b567c70d2205d2e8ee42dc60e3234a4b2a5c0cb43cc803f36b88e354`.

- Symbols and line anchors: sample:14, test_interrupt_and_resume_keep_a_single_active_lineage:20, test_corrupt_shard_is_rejected_on_read_and_resume:44, test_episode_boundaries_and_numeric_relabeling:59, test_recording_preserves_training_and_checkpoint_continuation:75, make_env:89, make_model:94, bind:98, snapshot:105.
- Input and output: Pytest tmp_path → Seven total suite tests, four here.
- Direct dependencies: cardx.checkpoint, cardx.recording, cardx.reward, cardx.transitions, numpy, pytest, stable_baselines3, torch. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: test only. COPIED_AND_ADAPTED.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Lineage and replay regression.

## vendor/python-rvo2/LICENSE

Apache 2.0 licence from upstream vendor snapshot. Size 11560 bytes. SHA-256 `3ddf9be5c28fe27dad143a5dc76eea25222ad1dd68934a047064e56ed2fa40c5`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Distribution → Attribution.
- Direct dependencies: none. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: engineering documentation. EXTERNAL_DEPENDENCY.
- Evidence and limitations: see supporting evidence where applicable. see purpose and origins.
- Research role: Preserve vendor licence.

## vendor/python-rvo2/MANIFEST.in

Includes vendored license, headers, source and pyx in sdist. Size 55 bytes. SHA-256 `befeb5dd8b8bbe8eba891e4523cb9e48e45a3fca132600e716e077a97fbdd6fc`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Source tree → sdist file list.
- Direct dependencies: setuptools. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Native build portability.

## vendor/python-rvo2/pyproject.toml

PEP 517 build isolation, Cython 0.29.36 and setuptools. Size 114 bytes. SHA-256 `a6e2e48f912a213f7c640a52f0a07a673559b6c2ce13cc7785404a0b912d1a44`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Local C++ sources → Build environment.
- Direct dependencies: pip; Cython; setuptools. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Native build pin.

## vendor/python-rvo2/setup.py

rvo2 extension build sources and local pyrvo2 version. Size 342 bytes. SHA-256 `86fc857d57cc91901c2aa578d96060a4d4eb5839334238b06291c0a55ec6d5c8`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: pyx, cpp and headers → Compiled extension.
- Direct dependencies: Cython.Build, setuptools. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: RVO2 build entry point.

## vendor/python-rvo2/src/Agent.cpp

Neighbor insertion, velocity-obstacle half-planes, linear programs and update. Size 19498 bytes. SHA-256 `35787d29e1e089bb97f735e270b38d81e832ac28a808fafa4069ede2d15ae8d7`.

- Symbols and line anchors: void Agent::computeNeighbors():41, void Agent::computeNewVelocity():56, const float leg1 = std::sqrt(distSq1 - radiusSq);:150, const float leg2 = std::sqrt(distSq2 - radiusSq);:166, const float leg1 = std::sqrt(distSq1 - radiusSq);:173, const float leg2 = std::sqrt(distSq2 - radiusSq);:182, const float distSqCutoff = ((t < 0.0f || t > 1.0f || obstacle1 == obstacle2) ? std::numeric_li:249, const float distSqLeft = ((tLeft < 0.0f) ? std::numeric_limits<float>::infinity() : absSq(velo:250, const float distSqRight = ((tRight < 0.0f) ? std::numeric_limits<float>::infinity() : absSq(ve:251, const float wLength = std::sqrt(wLengthSq);:311, const float leg = std::sqrt(distSq - combinedRadiusSq);:319, void Agent::insertAgentNeighbor(const Agent *agent, float &rangeSq):360, void Agent::insertObstacleNeighbor(const Obstacle *obstacle, float rangeSq):386, void Agent::update():406, const float sqrtDiscriminant = std::sqrt(discriminant);:422, if (std::fabs(denominator) <= RVO_EPSILON) {:430, tRight = std::min(tRight, t);:444, tLeft = std::max(tLeft, t);:448, if (std::fabs(determinant) <= RVO_EPSILON) {:532.
- Input and output: Agent state/neighbors → New velocity/position.
- Direct dependencies: Agent.h, KdTree.h, Obstacle.h. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Core ORCA math.

## vendor/python-rvo2/src/Agent.h

Agent interface, neighbor vectors and velocity limits. Size 5416 bytes. SHA-256 `15ad4e0be1089f52c0ca333e33af9e68326914822de33a1866c98f73c5dcdba0`.

- Symbols and line anchors: class Agent {:48.
- Input and output: C++ definitions → Class ABI.
- Direct dependencies: Definitions.h, RVOSimulator.h. Direct consumers: vendor/python-rvo2/src/Agent.cpp, vendor/python-rvo2/src/KdTree.cpp, vendor/python-rvo2/src/RVOSimulator.cpp.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Native internal API.

## vendor/python-rvo2/src/Definitions.h

Shared low-level native helpers, constants and declarations. Size 3210 bytes. SHA-256 `5e7a6d4352faf8e29d0e80c2fd59cb7b1bf87e62d7b5a58f3f7f99925b2cf4ee`.

- Symbols and line anchors: class Agent;:55, class Obstacle;:56, class RVOSimulator;:57.
- Input and output: Geometry primitives → C++ utilities.
- Direct dependencies: Vector2.h, algorithm, cmath, cstddef, limits, vector. Direct consumers: vendor/python-rvo2/src/Agent.h, vendor/python-rvo2/src/KdTree.h, vendor/python-rvo2/src/Obstacle.h.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Native math support.

## vendor/python-rvo2/src/KdTree.cpp

Agent/obstacle tree, spatial splitting, neighbor/visibility queries. Size 12930 bytes. SHA-256 `8792b4e94087a6200f9931147eaa7fd3725d8631c7921add20e057e11fb6372a`.

- Symbols and line anchors: void KdTree::buildAgentTree():47, void KdTree::buildAgentTreeRecursive(size_t begin, size_t end, size_t node):62, void KdTree::buildObstacleTree():113, if (std::make_pair(std::max(leftSize, rightSize), std::min(leftSize, rightSize)) >= std::make_:169, if (std::make_pair(std::max(leftSize, rightSize), std::min(leftSize, rightSize)) < std::make_p:174, void KdTree::computeAgentNeighbors(Agent *agent, float &rangeSq) const:247, void KdTree::computeObstacleNeighbors(Agent *agent, float rangeSq) const:252, void KdTree::deleteObstacleTree(ObstacleTreeNode *node):257, void KdTree::queryAgentTreeRecursive(Agent *agent, float &rangeSq, size_t node) const:266, const float distSqLeft = sqr(std::max(0.0f, agentTree_[agentTree_[node].left].minX - agent->po:274, const float distSqRight = sqr(std::max(0.0f, agentTree_[agentTree_[node].right].minX - agent->:276, void KdTree::queryObstacleTreeRecursive(Agent *agent, float rangeSq, const ObstacleTreeNode *n:300, bool KdTree::queryVisibility(const Vector2 &q1, const Vector2 &q2, float radius) const:331, bool KdTree::queryVisibilityRecursive(const Vector2 &q1, const Vector2 &q2, float radius, cons:336.
- Input and output: Agent and obstacle positions → Neighbor search results.
- Direct dependencies: Agent.h, KdTree.h, Obstacle.h, RVOSimulator.h. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: ORCA scaling.

## vendor/python-rvo2/src/KdTree.h

Tree node definitions and private traversal methods. Size 5456 bytes. SHA-256 `ecaba85cb94a8c1e93da73f9df4cbc60dc1d4d1ca72829c7860cad69af109541`.

- Symbols and line anchors: class KdTree {:48, class AgentTreeNode {:53, class ObstacleTreeNode {:99.
- Input and output: C++ definitions → Class ABI.
- Direct dependencies: Definitions.h. Direct consumers: vendor/python-rvo2/src/Agent.cpp, vendor/python-rvo2/src/KdTree.cpp, vendor/python-rvo2/src/RVOSimulator.cpp.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Native internal API.

## vendor/python-rvo2/src/Obstacle.cpp

Obstacle node construction and destruction. Size 1241 bytes. SHA-256 `cc4a2bf0116f2099c7a9c1f1916571a946966366564c332ec45632ce386abe03`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: Obstacle lifetime → Native obstacle node.
- Direct dependencies: Obstacle.h, RVOSimulator.h. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: packaged inactive alternative. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. outside active H10 path.
- Research role: Dormant in H10.

## vendor/python-rvo2/src/Obstacle.h

Linked polygon obstacle state and convexity data. Size 1694 bytes. SHA-256 `e2f5abc26c5152560c25305c62de53181585959e2be10d6c4e139bd6ed9ddbd5`.

- Symbols and line anchors: class Obstacle {:47.
- Input and output: Vertices → Obstacle ABI.
- Direct dependencies: Definitions.h. Direct consumers: vendor/python-rvo2/src/Agent.cpp, vendor/python-rvo2/src/KdTree.cpp, vendor/python-rvo2/src/Obstacle.cpp, vendor/python-rvo2/src/RVOSimulator.cpp.
- Runtime and origin: packaged inactive alternative. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. outside active H10 path.
- Research role: Dormant in H10.

## vendor/python-rvo2/src/RVO.h

Public umbrella for simulator and vector math. Size 21875 bytes. SHA-256 `f8e56b435b5e4c6ac302c4c6903bde825417f71396fa52394bd62eb8f0e8257d`.

- Symbols and line anchors: data, declarations or package metadata.
- Input and output: C++ include → Public declarations.
- Direct dependencies: RVO.h, RVOSimulator.h, Vector2.h. Direct consumers: vendor/python-rvo2/src/RVO.h.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Native extension ABI.

## vendor/python-rvo2/src/RVOSimulator.cpp

Owns agents/obstacles, native neighbor/velocity step and exposed queries. Size 9883 bytes. SHA-256 `44392768bdfa5c7f78734170e02e80221182007c3d0e963c52d66ba8614a51dd`.

- Symbols and line anchors: size_t RVOSimulator::addAgent(const Vector2 &position):80, size_t RVOSimulator::addAgent(const Vector2 &position, float neighborDist, size_t maxNeighbors:104, size_t RVOSimulator::addObstacle(const std::vector<Vector2> &vertices):124, void RVOSimulator::doStep():163, size_t RVOSimulator::getAgentAgentNeighbor(size_t agentNo, size_t neighborNo) const:185, size_t RVOSimulator::getAgentMaxNeighbors(size_t agentNo) const:190, float RVOSimulator::getAgentMaxSpeed(size_t agentNo) const:195, float RVOSimulator::getAgentNeighborDist(size_t agentNo) const:200, size_t RVOSimulator::getAgentNumAgentNeighbors(size_t agentNo) const:205, size_t RVOSimulator::getAgentNumObstacleNeighbors(size_t agentNo) const:210, size_t RVOSimulator::getAgentNumORCALines(size_t agentNo) const:215, size_t RVOSimulator::getAgentObstacleNeighbor(size_t agentNo, size_t neighborNo) const:220, const Line &RVOSimulator::getAgentORCALine(size_t agentNo, size_t lineNo) const:225, const Vector2 &RVOSimulator::getAgentPosition(size_t agentNo) const:230, const Vector2 &RVOSimulator::getAgentPrefVelocity(size_t agentNo) const:235, float RVOSimulator::getAgentRadius(size_t agentNo) const:240, float RVOSimulator::getAgentTimeHorizon(size_t agentNo) const:245, float RVOSimulator::getAgentTimeHorizonObst(size_t agentNo) const:250, const Vector2 &RVOSimulator::getAgentVelocity(size_t agentNo) const:255, float RVOSimulator::getGlobalTime() const:260, size_t RVOSimulator::getNumAgents() const:265, size_t RVOSimulator::getNumObstacleVertices() const:270, const Vector2 &RVOSimulator::getObstacleVertex(size_t vertexNo) const:275, size_t RVOSimulator::getNextObstacleVertexNo(size_t vertexNo) const:280, size_t RVOSimulator::getPrevObstacleVertexNo(size_t vertexNo) const:285, float RVOSimulator::getTimeStep() const:290, void RVOSimulator::processObstacles():295, bool RVOSimulator::queryVisibility(const Vector2 &point1, const Vector2 &point2, float radius):300, void RVOSimulator::setAgentDefaults(float neighborDist, size_t maxNeighbors, float timeHorizon:305, void RVOSimulator::setAgentMaxNeighbors(size_t agentNo, size_t maxNeighbors):320, void RVOSimulator::setAgentMaxSpeed(size_t agentNo, float maxSpeed):325, void RVOSimulator::setAgentNeighborDist(size_t agentNo, float neighborDist):330, void RVOSimulator::setAgentPosition(size_t agentNo, const Vector2 &position):335, void RVOSimulator::setAgentPrefVelocity(size_t agentNo, const Vector2 &prefVelocity):340, void RVOSimulator::setAgentRadius(size_t agentNo, float radius):345, void RVOSimulator::setAgentTimeHorizon(size_t agentNo, float timeHorizon):350, void RVOSimulator::setAgentTimeHorizonObst(size_t agentNo, float timeHorizonObst):355, void RVOSimulator::setAgentVelocity(size_t agentNo, const Vector2 &velocity):360, void RVOSimulator::setTimeStep(float timeStep):365.
- Input and output: Controls, positions and options → Advanced states.
- Direct dependencies: Agent.h, KdTree.h, Obstacle.h, RVOSimulator.h, omp.h. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: ORCA runtime.

## vendor/python-rvo2/src/RVOSimulator.h

Simulator API and parameter contracts for Cython calls. Size 26518 bytes. SHA-256 `cf6d2e4ce845f8f48ada429dac3371931ba8cb027769e72dc061490dabd05494`.

- Symbols and line anchors: const size_t RVO_ERROR = std::numeric_limits<size_t>::max();:54, class Line {:59, class Agent;:72, class KdTree;:73, class Obstacle;:74, class RVOSimulator {:81.
- Input and output: C++ declarations → API ABI.
- Direct dependencies: Vector2.h, cstddef, limits, vector. Direct consumers: vendor/python-rvo2/src/Agent.h, vendor/python-rvo2/src/KdTree.cpp, vendor/python-rvo2/src/Obstacle.cpp, vendor/python-rvo2/src/RVO.h, vendor/python-rvo2/src/RVOSimulator.cpp, vendor/python-rvo2/src/rvo2.pyx.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Compiler and ABI pinning.

## vendor/python-rvo2/src/Vector2.h

2D vectors, norms, dot/determinant and arithmetic. Size 11415 bytes. SHA-256 `40cbc058eccddbf8fc7c8153679dc6e08db5541b49dbe33c2e7c094af254ebd7`.

- Symbols and line anchors: class Vector2 {:48, return std::sqrt(vector * vector);:287.
- Input and output: Coordinates and vectors → Geometry.
- Direct dependencies: cmath, ostream. Direct consumers: vendor/python-rvo2/src/Definitions.h, vendor/python-rvo2/src/RVO.h, vendor/python-rvo2/src/RVOSimulator.h, vendor/python-rvo2/src/rvo2.pyx.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Native numerical behavior.

## vendor/python-rvo2/src/rvo2.pyx

Cython bridge creates native simulator, converts Python tuples and calls C++ methods. Size 11132 bytes. SHA-256 `6e45981f0e6a517aa3328e82f6bc0aa7353281d2c87e5c36c0689641c920c2f3`.

- Symbols and line anchors: cdef cppclass Vector2::7, cdef cppclass Line::19, cdef cppclass RVOSimulator::25, cdef class PyRVOSimulator::78, def __cinit__(self, float timeStep, float neighborDist, size_t maxNeighbors,:81, def __dealloc__(self)::90, def addAgent(self, tuple pos, neighborDist=None,:93, def addObstacle(self, list vertices)::117, def doStep(self)::128, def getAgentAgentNeighbor(self, size_t agent_no, size_t neighbor_no)::132, def getAgentMaxNeighbors(self, size_t agent_no)::134, def getAgentMaxSpeed(self, size_t agent_no)::136, def getAgentNeighborDist(self, size_t agent_no)::138, def getAgentNumAgentNeighbors(self, size_t agent_no)::140, def getAgentNumObstacleNeighbors(self, size_t agent_no)::142, def getAgentNumORCALines(self, size_t agent_no)::144, def getAgentObstacleNeighbor(self, size_t agent_no, size_t obstacle_no)::146, def getAgentORCALine(self, size_t agent_no, size_t line_no)::148, def getAgentPosition(self, size_t agent_no)::151, def getAgentPrefVelocity(self, size_t agent_no)::154, def getAgentRadius(self, size_t agent_no)::157, def getAgentTimeHorizon(self, size_t agent_no)::159, def getAgentTimeHorizonObst(self, size_t agent_no)::161, def getAgentVelocity(self, size_t agent_no)::163, def getGlobalTime(self)::166, def getNumAgents(self)::168, def getNumObstacleVertices(self)::170, def getObstacleVertex(self, size_t vertex_no)::172, def getNextObstacleVertexNo(self, size_t vertex_no)::175, def getPrevObstacleVertexNo(self, size_t vertex_no)::177, def getTimeStep(self)::179, def processObstacles(self)::182, def queryVisibility(self, tuple point1, tuple point2, float radius=0.0)::186, def setAgentDefaults(self, float neighbor_dist, size_t max_neighbors, float time_horizon,:196, def setAgentMaxNeighbors(self, size_t agent_no, size_t max_neighbors)::203, def setAgentMaxSpeed(self, size_t agent_no, float max_speed)::205, def setAgentNeighborDist(self, size_t agent_no, float neighbor_dist)::207, def setAgentNeighborDist(self, size_t agent_no, float neighbor_dist)::209, def setAgentPosition(self, size_t agent_no, tuple position)::211, def setAgentPrefVelocity(self, size_t agent_no, tuple velocity)::214.
- Input and output: Python tuples, parameters → Native handles and velocities.
- Direct dependencies: RVOSimulator.h, Vector2.h. Direct consumers: entry point, build, data or indirect dependency.
- Runtime and origin: build/install or import namespace. EXTERNAL_DEPENDENCY.
- Evidence and limitations: indirect H10 smoke/parity where exercised. see purpose and origins.
- Research role: Native Python boundary.
