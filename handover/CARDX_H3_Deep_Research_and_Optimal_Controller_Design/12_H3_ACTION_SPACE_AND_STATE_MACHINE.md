# Observation schema and legal actions

Immutable search header = (search ID, task, generation, reward and lineage digests, permutation, SAC/runtime/task hashes, scenario reservation digest, H, regime, donor digest, cost version, authorization digest, protocol digest). A physical learner key is (search, candidate, seed bundle, regime). No aliasing independent replicas onto the same H2 candidate root.

At revision b serialize only values observable at or before b.

|Record|Mandatory fields|
|---|---|
|Arm|key, ordinal, reward ID/hash and composer, training seed streams, current committed t and updates, lifecycle and reason, checkpoint and policy digests, replay IDs, donor ratio, resume eligibility, outstanding probe and completion obligations|
|Look|arm, t, policy, checkpoint and panel hashes, batch ordinal, scenario identities, raw native success/collision, geometric overlap count, Y/U/O, duration, steps, receipt digest, complete flag, descriptive uncertainty, effective n|
|History|ordered older look references and costs, seed summaries and group IDs, no pooled changing-policy counts, current tier, pivotal flag, forecast source/support, unknown or bounded exclusion risk|
|Search|active key, revision, authorized remaining vector net of attempted and outstanding, protected verification envelope, completion paths, per-action quotes and maxima, stop/lock status, consumed batch IDs, failure counters, action log head|

Physical state is distinct from an intent. Only a verified commit can advance age. A decision invalidates upon any change in revision, reservation or identity.

|Intent|Admission and outcome|Price and failure|
|---|---|---|
|TRAIN(i,j,Δ)|Current owner or fresh admitted arm. Exact next target t+50k≤H. H requires the unique finalist token. Journal before dispatch. Commit a verified checkpoint. New policy starts with n=0.|Physical train, updates, replay, disk, time, possible restore. Failure retains charge, no phantom age.|
|EVALUATE(i,j,n)|Bind current immutable policy and checkpoint, unseen authorized batch (20), no learning. Base before discretionary work. Append exactly one complete receipt.|Charge actual steps up to 200n, model load, CPU and wall. A failed/partial batch is unusable, no resampling.|
|ADD_SEED(i)|Research mode only, fresh seed manifest and root at age zero, independent model, optimizer, RNG, own replay, training scenes. Bind same frozen donor. Commit funding for the prescribed path at admission. Then dispatch TRAIN and EVALUATE separately.|Initialization plus full funded trajectory, no double counts. Unavailable in operational mode. A resume is never a seed.|
|PAUSE(i)|Only active owner with published link, no open work. Record reason, due status, release lease. Frozen evaluations may use a paused arm's exact digest.|Meter flush, bookkeeping and time. No duplicate checkpoint credit. Failed publication blocks release to a new worker.|
|RESUME(i)|Paused arm with due admitted continuation. Check all bindings, reconstruct only under budget and acquire exclusive ownership. Actual model load may occur in TRAIN.|Meter restore, reconstruction and time once. Any mismatch stops the search.|
|LOCK(i)|Terminal screen passed. Atomically consume one verification token bound to (i,j,t,policy,checkpoint,task,regime,scenario digest) and prevent further search. This differs from awarding the earlier training slot.|Charge bookkeeping and authorize the one verification job from its own reserve. Verification failure, interruption or rejection ends unqualified.|
|ABSTAIN|Terminal reason, no release. Preserve active evidence and incomplete markers. Always allow safe shutdown.|Reserve essential shutdown costs at entry. No further discretionary grants.|

~~~mermaid
stateDiagram-v2
  [*] --> Registered
  Registered --> Active: first funded TRAIN
  Active --> Published: durable commit
  Published --> Observed: base receipt
  Observed --> Observed: one extra batch
  Observed --> Paused: switch
  Paused --> Active: due RESUME
  Observed --> Active: next grant
  Observed --> Excluded: no funded path
  Paused --> Excluded: slot spent
  Observed --> Locked: terminal choice
  Locked --> Verified: one pass
  Locked --> Unqualified: fail or incomplete
  Verified --> [*]
  Unqualified --> [*]
  Excluded --> [*]
~~~

Any global hard error or harm review interrupts all arms, preserves evidence and terminates. No PAUSE/RESUME cycles without a priced next job. A paused candidate with no legal path to the decision age is effectively excluded regardless of retained files. Log time, rank, competing path, remaining budget, reason and uncertainty at that instant. Post-closure oracle may label actual omission. Without one it remains unknown.
