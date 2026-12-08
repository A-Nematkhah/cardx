# Active dependency graph

```mermaid
flowchart LR
    cli --> run
    run --> config
    run --> checkpoint
    run --> evaluation
    run --> recording
    run --> reward
    checkpoint --> sb3[SB3 / Torch / NumPy]
    checkpoint --> environment
    evaluation --> checkpoint
    recording --> checkpoint
    recording --> transitions
    environment --> Gymnasium
    environment --> crowdnav
    crowdnav --> legacy[Gym / vendored CrowdNav]
    legacy --> rvo2[pyrvo2 native extension]
    crowdnav --> observation
    transitions --> files
    transitions --> scenarios
    transitions -. optional offline .-> reward
```

The static import/include and reverse import index is FILE_INVENTORY.csv. This graph shows selected runtime edges. Alternative policies imported by policy_factory are not part of its active control flow.
