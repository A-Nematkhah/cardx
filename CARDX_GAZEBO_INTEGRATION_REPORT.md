# CARD-X × Arena engineering review

Current status and commands are in [G2 engineering review](G2_ENGINEERING_REVIEW.md). Physical dispatch is blocked. The original offline review below is preserved for comparison.

**NO_GO_CARDX_GAZEBO_INTEGRATION**. The offline path runs. Physical execution remains closed. See [acceptance](GAZEBO_ACCEPTANCE_TEST_REPORT.md), [architecture](CARDX_BACKEND_DEPENDENCY_MAP.md), [contract](GAZEBO_ENVIRONMENT_CONTRACT.md), [timing](GAZEBO_PERFORMANCE_BENCHMARK.md), [recovery](GAZEBO_RECOVERY_CONTRACT.md), [runbook](CARDX_GAZEBO_RUNBOOK.md) and [open work](REMAINING_ISSUES.md).

## Freeze

* Local branch integration/arena-gazebo from clean main d63d1f36a09e7796b8fdcf49462671b8412c7256. Tested implementation f150715db7c655d138700fdbc6ef169ccf11c191. Windows Python 3.10.11, Gymnasium 1.3.0. The historical checkout supplied only the existing interpreter with bytecode writes disabled.
* WSL2 Ubuntu-24.04, release 24.04.5, Python 3.12.3, ROS Jazzy, gz sim 8.16.0 after sourcing G1. Arena 5.0 per source README, arena_bringup package version 0.0.0. Workspace ~/arena_ws, 15 G1 overlay package directories. Verified ROS package discovery for arena_runtime, task_generator, HumanSim, ROS-GZ and message packages. No rebuild.
* Arena jazzy 69dae8d4071871e5f9d612f727cff21672fb36ac, arena_robots 3124ef8641b4be8f52483105e8b80ae481fc81af, HumanSim df6abd0d817c3af17173ba287ebeef07eb6e0828, arena_gz_plugins a236209daaf2e4102b11b8a0071e0668fbdccfe8. Existing edits preserved. SHA256 of sim.launch.py is 0b9b559e0cc1895e48073c8fdd9f4400bdbc912b35e7249be4caa56f106baf95 and HumanSim utils/benchmark.py is 6fd0fbd44f8119170afdda1870f53a118d18e5037f376716b6f9d286b6567f1a.
* G1 scripts/launch_scenario.sh SHA256 af72255f515f095a99ae9d01619cd1f60c3d1f791b97acf3ebe5dc13c5d18f04 explicitly forces sim:=gazebo and sim.physics:=gazebo. scripts/setup_environment.sh SHA256 afbddf0dfe30a269143b14d72757e018866d0462d05d0371c1130f2cc373194f. Prior diagnostics/gazebo-clock-PWaSX4/gazebo.log contains DART output. No running native physics was verified in this session. Require fresh process mappings, world physics, contacts and clock evidence before acceptance. A renderer alone is insufficient.

## Implemented boundary

The standard CLI creates a separate offline manifest. Fixed mock proposals use the real H4 schema, analytic veto, feedback projection and Thin3 decision logic. Jackal overrides the environment description before prompt sizing. Scripted observations pass through Gym, the same modular functions, Im/Pm RAW replay, development summaries, selection, independent scripted checks and the A7 journal. The fixture uses the existing scheduling template and H10 seed arithmetic only as offline scaffolding. Its replay and prompts carry a distinct fixture digest. No H10 donor or checkpoint is read. Simulated updates only increment counters. The independent SAC test covers inference and serialization only.

Python ABIs differ. The bounded stdin/stdout probe uses WSL's existing ROS types for CDR serialization. It creates no ROS node. A live producer must still supply trustworthy controller, physics, clock and contact records. See the runbook for the non-executable authorization request. No changes to production schedules, host configuration, Arena, grants or research evidence were made.

Scientific claims require a separate protocol. After all live gates, compare fresh independent Jackal SAC with fixed task and handwritten rewards on paired engineering scenarios, then preregister replicated matched-budget discovery comparisons. Keep final scientific seeds sealed.
