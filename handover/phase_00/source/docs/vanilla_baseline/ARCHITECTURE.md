# Architecture

```mermaid
flowchart LR
    A["Fixed experiment configuration"] --> B["Generation or refinement prompt"]
    B --> C["Mock or authorized Chat Completions"]
    C --> D["Extract and execute numeric probes"]
    D -->|invalid| E["Bounded repair"]
    E --> C
    D -->|valid| F["Fresh SAC per seed"]
    F --> G["Independent Native development evaluation"]
    G --> H["Recorded metrics and feedback"]
    H --> B
    G --> I["Deterministic development selection"]
    I --> J["Separate operator confirmation"]
```

`cardx.discovery` orchestrates the run. `cardx.llm` implements Chat Completions and the deterministic fixture. `cardx.generation` extracts one code fence and uses the existing numeric compiler. `cardx.discovery_config` defines the budget, measured feedback and selection rule. `cardx.discovery_artifacts` persists request reservations and verifies evidence. Training and independent evaluation use `cardx.run`, `cardx.checkpoint`, `cardx.transitions` and `cardx.evaluation`.

Each candidate and training seed starts with a new SAC instance and replay. Only the previous accepted reward source and recorded development feedback enter the next prompt. The final panel is an independent operator input to `cardx.final_eval` after selection and is stored outside the discovery run.
