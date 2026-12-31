# Acceptance record

Current status and commands are in [G2 engineering review](G2_ENGINEERING_REVIEW.md). Physical dispatch is blocked. The original offline review below is preserved for comparison.

| Check | Observed result |
|---|---|
| CARD-X before changes | 34 passed in 45.64 s, offline on d63d1f3 |
| Arena runtime | 235 passed, 1 failed in 33.08 s. Tiago removal fixture needs irobot_create_description. Focused rerun reproduced the same missing package, 31 deselected. |
| HumanSim collision contracts | 10 passed in 1.02 s |
| Task Generator placement and localization | 65 passed in 3.60 s |
| Contract development | First run 28 passed, 1 failed because the near-miss test indexed a second reset frame. Corrected the test, 29 passed. |
| Controller development | Im two generations, Pm one generation, 2 passed. Direct Im CLI run COMPLETE. |
| Final CARD-X source f150715 | 67 passed, 0 failed, 0 skipped in 49.01 s. 12 Gymnasium warnings about infinite Box bounds. Returned arrays have an independent finite check. |
| WSL ROS probe | Python 3.10 → 3.12 → 3.10, CDR roundtrip, 15 IDs, 118 features, 100000000 ns synthetic clock. No ROS graph or physics. |
| G1 shell wrappers | bash -n passed launch_scenario, launch_headless, launch_gui and stop_environment. No launch. |

A passed offline. No fresh physical CrowdNav episode. B passed only on synthetic transactions. Gym checks ran with rendering skipped at 0/1/5/10/15/20, deterministic resets, heading, near miss, contact and swept overlap, simultaneous and earlier harm, timeout, stale data, stale episode, clock drift, failed reset and disconnection. Real reset and safety coverage remain open.

C blocked live. An untrained CPU SAC predicted from fixture observations, stored one finite transition, serialized model and replay, reloaded and reproduced its action. Zero updates. D/E blocked live. Offline controller fixtures used real journal/resume, H4, Thin3 and replay code, simulated updates and scripted outcomes. One-generation Pm charged 262 training and 440 development fixture steps with 14 simulated updates. Two-generation Im charged 268 and 680 with 28 simulated updates. Counts include 256 prefix rows once and 200 post-lock scripted steps. No reconstruction. The second prompt contained the first settled feedback. A tied incumbent survived. STOP after the first stage, resume twice, cross-contract rejection and budget exhaustion passed. The mock checks feedback continuity and does not optimize responses. No policy was evaluated against research seeds. No new API requests or physical interactions.
