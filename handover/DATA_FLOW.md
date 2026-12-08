# Data flow and publications

```mermaid
flowchart TD
    C[config + optional reward text] --> I[identity and train scenario]
    I --> E[CrowdNav trajectories]
    E --> O[flat pre and post observation plus outcomes]
    O --> A[NPZ typed shards]
    O --> B[SB3 ring replay]
    B --> L[actor, critics, entropy update]
    A --> K[active cursor]
    L --> J[checkpoint model, replay and state]
    K --> P[checkpoint link]
    J --> P
    P --> V[deterministic val episode]
    V --> R[per-case metrics and resource receipt]
    A --> F[optional offline numeric relabel]
```

Train publishes run.json, transitions/manifest.json, numbered shards, a staged checkpoint directory with a checkpoint.json manifest, then checkpoint_link.json and a receipt. Validate reads a trusted link and writes only its resource receipt. A digest failure can prevent opening the data; publication can leave staging parts or an unlinked checkpoint after an interruption.
