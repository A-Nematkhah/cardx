# Active system architecture

The repository root inside the package is source/. See the executable graph and code anchors. Dependencies, data lineage and failure modes are in ACTIVE_DEPENDENCY_GRAPH.md, DATA_FLOW.md and EXECUTION_SEQUENCE.md.

## تفصیل مستند در گزارش مبنا

### ۵. معماری اجرا

`cardx.cli` فرمان‌ها را به `run.train` و `run.validate` می‌فرستد. یک SAC، یک `DummyVecEnv`، یک `Monitor` و یک `PilotEnvironment` در آموزش وجود دارد. `PilotEnvironment` روی `SACEnvironment` و آداپتور Gym قدیمی قرار دارد. Observer پیش از reset خودکار گذار را تحویل recorder می‌دهد. مسیر NPZ و بافر درون SB3 دو مصرف‌کنندهٔ مستقل از گذارند. [run.py:64–156](source/src/cardx/run.py#L64) · [checkpoint.py:110–171](source/src/cardx/checkpoint.py#L110) · [recording.py:7–49](source/src/cardx/recording.py#L7)

```mermaid
flowchart LR
    CLI["cardx.cli"] --> Run["run.train / run.validate"]
    Run --> SAC["SB3 SAC / MlpPolicy"]
    SAC --> Vec["DummyVecEnv → Monitor"]
    Vec --> Pilot["PilotEnvironment → SACEnvironment"]
    Pilot --> Sim["CrowdNavEnv → CrowdSimVarNum → RVO2"]
    Pilot --> Obs["flat observation"]
    Pilot --> Observer["TrainingObserver → NPZ archive"]
    Vec --> Replay["SB3 ReplayBuffer"]
    Replay --> SAC
    Observer --> Link["checkpoint_link.json"]
    SAC --> Checkpoint["model + replay + runtime state"]
    Checkpoint --> Link
    Run --> Val["fresh validation environment → metrics"]
```
