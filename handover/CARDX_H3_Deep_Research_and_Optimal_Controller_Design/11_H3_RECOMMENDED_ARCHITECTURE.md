# Recommended architecture

Keep one policy plug-in above H2. Start with D in rule-only mode. H3 proposes one typed action with a reason. The execution owner separately admits, dispatches and settles it. H1 handles already bound donor facts. No learned scheduler, external service, new replay or SAC lifecycle.

~~~mermaid
flowchart TD
  R[Researcher approval and frozen config] --> M[Resource owner and immutable seal]
  L[Journal and committed receipts] --> M
  L --> V[Prefix only view]
  M -->|read only action envelopes| V
  V --> P[H3 pure rule]
  P -->|intent and revision| M
  M -->|admitted grant| E[H2 serial execution]
  E --> H[H1 replay and recipient labels]
  E --> C[Existing checkpoint and evaluation]
  H --> L
  C --> L
  M -->|single lock token| Q[Independent verification owner]
  Q --> X[Terminal report]
  L --> A[Post closure auditor]
~~~

The verifier discloses no intermediate outcomes. The auditor can see an independently authorized oracle after closure only. A supervisor owns the journal, immutable inputs and capability to run a worker. D receives serialized, frozen values without filesystem paths to future data, handles, Python callbacks to the archive, credentials or mutable budget objects. For process isolation use a restricted reader or job boundary before any live launch. A Python frozen dataclass alone is insufficient authority separation.

## Why this is the preferred design

A 20-scene batch is cheap relative to training in the available receipts. Yet a cheap batch resolving an irrelevant statistic is waste. Local sensitivity asks whether one reassignment of a recorded outcome could change the current finalist. It is a deterministic stress test, not a posterior probability. Restrict its use to common decision ages and H. A second matched training age addresses instability at a different fidelity. No elimination at 50k. The additional protected block has a visible price that must beat 450k and 500k fixed alternatives. At K=3, protecting the third means all three reach 100k.

## Conservative fallback F0

Before launch choose the fixed schedule if model-dependent pricing is unavailable or D has failed prospective tests. Train each to 100k with 20 fresh development episodes at each 50k boundary. Take the first eligible at 100k under 13, finish only that one with the same base looks and H gate. If no eligible candidate, abstain. Verify once. Ceiling ten blocks. No variable extra looks, seed, forecast or pair. This is uniform early treatment with a fixed cut. If even that cut lacks scientific support, restrict to offline comparisons or abstain from a reward-level claim. Authorization failure or corrupt evidence must stop, never trigger a new fallback search.

Read 12–16 as normative. Where more ambitious policies conflict with rule-only defaults, the defaults win. No optimization theorem is asserted.
