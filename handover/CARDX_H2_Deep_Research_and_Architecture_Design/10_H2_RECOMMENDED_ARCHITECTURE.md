# Recommended architecture • one execution engine, two operating modes

**Recommendation.** Build a uniform, resumable serial engine first. Include D as a pure scheduling policy replayable against hidden trajectories. Differential allocation remains disabled in normal operation until independently calibrated. A disjoint, separately authorized validation trial can test it in shadow while all four run fully. No change to v1.2.

~~~mermaid
flowchart TD
  F[Frozen identities, scenario roles, protocol, cap] --> G{Admission and regime evidence}
  G -->|missing authorization| X[Stop before worker]
  G -->|authorized calibration| U[Uniform execution]
  G -->|specific adaptive approval and gate| D[Protected schedule]
  U --> P[Pure next action from visible records]
  D --> P
  P --> J[Durable parent and child reservation]
  J --> W[Single SAC worker, absolute target]
  W --> CK[Verified commit and recording link]
  CK --> EV[Isolated scheduled evaluation]
  EV --> L[Append receipt, reconcile counters and lease]
  L -->|next block| P
  L -->|plan complete| H[Terminal screen and one immutable lock]
  H --> V[Independent development verification or abstain]
  U -.-> R[Sealed trace store]
  R -.-> S[Prefix only replay of B C D and controls]
  S -.-> A[Postdecision audit vs exhaustive oracle]
~~~

The registry stores observations, receipts and immutable identity. A worker accepts one authorized block, can internally recover at 10k boundaries and cannot decide its next reward. A scheduler sees only successful evaluation receipts up to each permitted age, current status, remaining authorized resources and fixed order. The auditor can see full records only after a method has closed. Separate replay runs have separate state and no access to another method's outcomes. Do not expose future file sizes, duration, status, sequence lengths or oracle labels via the policy API.

## Design choices

* 50k is the measurement interval, 150k the minimum before differentiating in D. These separate roles let the first calibration collect 50k and 100k diagnostics without making an early rejection.
* A stage barrier is intentional. Resume overhead is measured, waits for a decision never imply concurrent agents. A future batched worker could coalesce intermediate blocks only if mandatory evaluations, resource checks, ordering and crash semantics are identical.
* A reserved block for third place is simpler than fitting future slopes. It is an experiment with a falsifier. A6 quantifies displacement risk. No dynamic extra seed or additional look may rescue an unattractive result.
* Keep the resumable pair per arm, pending bundles, unique evidence and scored policy receipts through review. No scheduler hard-delete signal. Censored arms still count as missed when external full trajectories show a lost winner.
* Every arm uses isolated own replay. An evidence key includes code, SAC profile, H, K, reward family sampling frame, scenario distribution, evaluation design, replay mode and donor if any. Changes invalidate differential permission. Keep the same interface when a new policy is assessed.

Architecture acceptance is conditional on engine equivalence, complete exposure receipts, default uniform mode and an independent benefit test. If the calibration burden dominates, publish the negative result and retain the engine.
