# Candidate state machine and persistence

A lifecycle is scoped to an arm key. Observation flags (risk tier, current empirical feasibility, ambiguous evidence, probe due, reason and slot) are orthogonal. Search phase and lease are separate. No state rewrites the scientific identity.

~~~mermaid
stateDiagram-v2
  [*] --> REGISTERED
  REGISTERED --> ACTIVE: first grant
  ACTIVE --> EVALUATION_PENDING: grid commit
  EVALUATION_PENDING --> EVALUATED: validated receipt
  EVALUATED --> ACTIVE: next grant
  EVALUATED --> PAUSED: barrier deferral
  PAUSED --> ACTIVE: resume grant
  EVALUATED --> COMPLETED: H or close
  PAUSED --> COMPLETED: censored close
  REGISTERED --> COMPLETED: pre-excluded
  COMPLETED --> LOCKED: chosen digest
  LOCKED --> QUALIFIED: check passed
  LOCKED --> ABSTAINED: failed check
  ACTIVE --> RECOVERY: lost worker
  EVALUATION_PENDING --> RECOVERY: ambiguous publication
  RECOVERY --> ACTIVE: verified prefix
  RECOVERY --> EVALUATION_PENDING: settled grid
  RECOVERY --> FAILED: unresolved
~~~

|Transition|Evidence required|Resource and persistence effect|
|---|---|---|
|Register → active|Unique identity, protocol admission, order, lease, reservation, initialization fingerprint|Charge initialization, first warm-up once. No prior state can be silently replaced.|
|Active → active within block|10k recovery boundary, link digest, recorder cursor, update receipt|Meter all physical steps and reserve writes. Internal recovery age can exceed last scored age. It cannot enter a ranking.|
|Active → pending|Full target commit and budget reconciliation|Keep pending model/replay and policy references. Evaluation grant required.|
|Pending → evaluated|Exactly one matching receipt and complete dev panel|Set last scored age, charge evaluation and release child. A duplicate with same hash returns prior result. Conflicting hash fails closed.|
|Evaluated → paused|Logged barrier decision with cohort and order|Pin last valid restore and predecessor, stop live process. No new interactions. Mark rank three probe due only under D.|
|Evaluated/paused → active|Matching promotion or probe token, same identity, verified unexpired permission|New grant for remaining interval and metered restore. Clear due flag transactionally when probe receipt commits.|
|Close → completed|H or authenticated stop reason|Distinguish terminal, dropped by B, pre-excluded, censored by cap and operational stop. Preserve references. Only H can lock under Task A.|
|Completed → locked → outcome|Single winner CAS, hash and fresh panel role|At most one verification budget. Invalid or failed evidence produces abstention.|
|Any open state → recovery or failed|Journal interruption, identity drift, duplicate lease or integrity fault|Fence writer, retain worst-case charges. Unresolved integrity or unsafe operation stops the whole search. No new training in recovery without approved grant.|

A global abort marks nonfailed open arms closed-censored with last verified cursor. No active reservation is released until settled. REGISTERED→LOCKED, PAUSED→EVALUATED without a pending target, use of a 10k recovery point as scientific evidence, reopening a terminal arm, changing seed in place and rolling back spend are invalid. QUALIFIED, ABSTAINED and FAILED are terminal. Severe harm halts the search independent of state. A later study can reference evidence without mutating these records.

## Persistence contract

Proposed future run root contains manifest.json, decisions.jsonl with prior digest and ordinal, registry.json materialized from receipts, a parent budget journal and candidates/<digest>/<replicate>/ with existing run, checkpoint, scene, recorder and evaluation formats. No scheduler state belongs inside the optimizer pickle. Use one writer lock with PID, process creation time, attempt UUID and monotone fence. Heartbeat is diagnostic. Require lock ownership and proof of no live predecessor. A dead supervisor with a live worker does not permit a second worker.

Append intent with expected cursor, next target, visible observation digests, policy version, action reason and reserve ID before launching. Under the same exclusive writer, flush durable records and atomically replace snapshots. On reopen replay events by sequence and checksum. Reconcile parent liability with child journal before publication recovery, validate checkpoint link, recorder and sidecar, then deduplicate evaluation and decision receipts. If evidence spans conflicting commits, quarantine. Recover a published but unindexed checkpoint using existing recovery, never a partial directory. Settlement is keyed by attempt and operation, repeated recovery cannot debit twice. Retain all unique evidence. Recovery at a grid with no evaluation yet can perform the scheduled first evaluation if the journal proves none was attempted.

One worker owns one replay. Dormant learners reside on disk. Keep existing compressed serialization, stream hashes and avoid extra whole-array copies during inspection. Terminate worker and verify process-tree exit before the next allocation. If measured memory cannot fit a restore, block it. Compact occupied-only replay would require capacity, ring wrap, timeout and sample-equivalence tests and is deferred.
