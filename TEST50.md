# Jackal Test50 operator notes

Attempt 01 settled before READY with zero transitions, resets or updates. Its consumed grant and files must remain intact. Attempt 02 needs new owner approval. The private Arena supervisor starts the runtime in a new session. For nested groups the gate now checks the recorded runtime leader, launcher ancestry, user, session, socket, partition and loaded gate library. This has been tested with a nested native fixture only.

This local Windows diagnostic is independent of the six-phase G2 campaign. No G2 pin or grant is transferable. It uses the experimental collision-enabled mannequin, DART, one SFM scenario with 15 people, seed 10000, a 16 m route, 0.3 m tolerance, 100 ms actions and a 500-action horizon. The v2 reset catalog uses 0.7 m goals only for short generation exercises. Reset alignment is bounded by ten native ticks including warmup. Evidence must still match the independent starts, controller, contacts and HumanSim timestamps.

Run from a separate PowerShell window on this laptop. Keep the window open. The default command only checks capacity and writes or verifies a request in Documents\ChatGPT\CARDX. It does not grant or dispatch.

~~~powershell
Set-Location D:\Thesis\Implementation\cardx-pipeline
.\Start-Test50.ps1
~~~

The Test50 RAM floor is 3 GiB on Windows and inside WSL. The admission forecast keeps the historical G1 RSS upper estimate and the separate learner reserve. Only a paired resident host delta from the active launch offsets the rollout forecast after READY. The worker log includes a per-process RSS, PSS and USS snapshot at READY. Test50 disables camera and LiDAR in the private robot profile and suppresses the RViz pedestrian marker producer in a per-run private Arena prefix.

Review the request and the measured margins. The reviewed canonical digest is d4c77a51924b7ff270440a7ac89f4707360afa5a2e9cc42ffe10ff2920810bd0. Only the owner should use the following command, after technical blockers clear and acceptance of the separate limits. It asks for the reviewed digest, persists an independent pin, repeats admission and consumes the one-use authorization only on success. A changed identity requires review. Do not remove a claim, overwrite a pin or reuse the root.

~~~powershell
.\Start-Test50.ps1 -Run
~~~

Limits are 50,000 SAC steps plus up to 5,000 separately charged resets, 49,900 updates, 10,800 seconds from issue, no provider, evaluation or held-out panel. The time limit requires more than 4.63 training steps/s including overhead. This rate has not been demonstrated. The first 100 actions use seeded uniform exploration. The CPU learner uses the existing 1,500-entry engineering replay ring, no donor. A single repeating scenario can overfit.

The dense reward is four times signed distance reduction clipped to ±0.1 m before scaling, minus 0.01 per action, 0.005 times squared normalized turn rate and up to 0.1 for clearance below 0.5 m. Terminal rewards replace shaping. Unsafe takes priority at -20, clean success gives +10 and timeout gives -3.

Progress prints every 100 steps. The ledger, worker log, receipt and checkpoints every 5,000 steps are under D:\CXG\test50-02\train50. After startup, request a graceful stop in a second PowerShell window.

~~~powershell
New-Item -ItemType File -Path D:\CXG\test50-02\STOP
~~~

A graceful stop saves partial progress between actions. A fault can leave only an earlier checkpoint. Inspect receipt status and the journal. No automatic renewal or exact mid-episode resume is supported. A failed handshake may consume the grant. The live chain has not been qualified. Offline tests do not demonstrate learning or physical contacts.
