# Execution walkthrough and failure points

| Stage | Contract and possible failure |
|---|---|
| Argument parsing | CLI subcommand → paths and flags. Missing output or invalid command fails immediately. |
| Resolve | JSON → Config → seed ranges, identity and optional reward. Wrap, overlap, invalid source or resume mismatch fail early. |
| Initialize | Config → CrowdNav and SB3 policy on CPU. Missing RVO2 or incompatible package prevents import. |
| Observe and act | Gym reset → flat float32 → SB3 random sample or actor. Pre/post ABI, clip and speed are versioned by source. |
| Transition | Simulator accepts command, moves state and reports native outcome. Numeric reward must yield finite result. |
| Record and learn | Observer writes row, SB3 stores and optionally updates; corrupt files, bad columns or non-finite math can fail. |
| Checkpoint and resume | Flush → candidate bundle → link. Identity mismatch, short-path requirements, or missing linked state can fail. |
| Evaluate and account | Fresh val rollout and RNG guard → metrics and receipt. Disk/lock errors or missing trusted checkpoint prevent it. |

## تفصیل مستند در گزارش مبنا

### ۱۹. اجرای واقعی از ابتدا تا انتها

دستور audit، `python -I -B -m cardx.cli train --config … --out run --until 64`، نصب wheel را از پوشهٔ کاری جدا بار کرد. CLI config را خواند و بذر، افق و رزرو را کنترل کرد. محیط train بذرپذیر و هویت Native ساخته شدند. SAC مشاهدهٔ تخت را گرفت و تا گام ۱۰۰ فرمان تصادفی یکنواخت و سپس فرمان stochastic از actor تولید کرد. شبیه‌ساز reward و outcome را همراه successor تحویل داد. recorder NPZ نوشت و SB3 successor واقعی و `TimeLimit.truncated` را وارد replay کرد. در مرز ۶۴، recorder flush شد و model/replay/state از مسیر staging با rename و link منتشر شدند. فرمان resume حالت را بازساخت و گام‌های ۱۰۱ تا ۱۲۸ batch برداشت و وزن‌ها را به‌روز کرد. `validate` یک اپیزود Native مستقل و `cardx.transitions` ۱۲۸ ردیف معتبر گزارش کردند. [لاگ ساختاریافته](evidence/cli_smoke.json) · [توالی اجرا](EXECUTION_SEQUENCE.md)

```mermaid
sequenceDiagram
    participant C as CLI
    participant R as runner
    participant S as SB3
    participant E as PilotEnvironment
    participant A as NPZ archive
    participant D as Checkpoint
    C->>R: train(config, until=64)
    R->>S: advance with fixed horizon=128
    loop one step at a time
        S->>E: sample and execute action
        E->>A: record pre/post and terminal flags
        E-->>S: native reward, successor, flags
        S->>S: add to replay, update after warmup
    end
    R->>A: flush cursor
    R->>D: save then publish link
    C->>R: resume, then validate
    R->>D: verify hashes, restore, replay prefix
    R->>E: fresh native validation
    R-->>C: resource receipts and episode rows
```
