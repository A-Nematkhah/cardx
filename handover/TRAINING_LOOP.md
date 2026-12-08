# Rollout and gradient loop

Pseudocode:

    resolve identity, then build or restore model and bind observer
    set cumulative horizon once from Config.steps
    for each step up to a publish boundary:
        sample one action and transact one simulator step
        append recorder observation before vector auto-reset
        store SB3 successor and timeout mask
        if total steps > learning_starts:
            sample 256 uniformly with replacement
            update log-alpha, critics, actor and target critics
    flush the recorder, save and hash checkpoint, publish pointer

## تفصیل مستند در گزارش مبنا

### ۱۱. یادگیرنده SAC و معماری شبکه

CLI با `SAC("MlpPolicy", env, seed=config.seed, device="cpu")` می‌سازد. فایل JSON سقف و نقاط checkpoint، seed، تعداد threads، shard و eval را می‌دهد. برای اجرای جدید `--config` اجباری است. `--until` فقط مرز توقف را در افق ثابت عوض می‌کند و `--reward-file` تنها reward اولیه را انتخاب می‌کند. ادامه از `run.json` و شناسهٔ قبلی استفاده می‌کند. پیش‌فرض‌های حذف‌شده از فراخوانی Python از SB3 2.9.0 می‌آیند. هر بازسازی checkpoint علاوه بر config، source و باینری RVO2 را تطبیق می‌دهد. [run.py:35–118](source/src/cardx/run.py#L35) · [جدول همهٔ تنظیمات](SAC_HYPERPARAMETERS.json)

| بخش | مقدار عملیاتی |
|---|---|
| Actor | `116→256→256→(μ[2],logσ[2])`، ReLU و FlattenExtractor، ۹۶٬۷۷۲ پارامتر |
| Critic | دو شبکهٔ مستقل `118→256→256→1`، ReLU، مجموع ۱۹۳٬۰۲۶ پارامتر و دو Q هدف با همین اندازه |
| توزیع | Gaussian قطری با بازپارامتردهی، tanh و تصحیح Jacobian. `logσ∈[-20,2]`. eval از `tanh(μ)` استفاده می‌کند |
| آموزش | Adam با LR ثابت ۰٫۰۰۰۳، β=(۰٫۹،۰٫۹۹۹)، ε=۱e−۸، وزن‌کاهی صفر. α خودکار از ۱، آنتروپی هدف −۲ |
| هزینهٔ نمونه‌گیری | ظرفیت ۱٬۰۰۰٬۰۰۰، batch=256، ۱۰۰ گام گرم‌کردن، یک گرادیان در هر گام پس از آن |
| بوت‌استرپ و هدف | `γ=.99`، `τ=.005`، یک گام، به‌روزرسانی هدف هر گرادیان |

با `a'=tanh(μθ(s')+σθ(s')⊙ε)` و `m=done(1-timeout)`، هدف `y=r+(1-m)γ[min_j Q̄_j(s',a')−α logπ(a'|s')]` است. زیان منتقد `0.5 Σ_j E[(Q_j(s,a)−y)^2]`، زیان Actor برابر `E[αlogπ(aθ|s)−min_j Q_j(s,aθ)]` و زیان دما `−E[logα·stopgrad(logπ+H_target)]` است. هدف‌ها با `Q̄←(1−τ)Q̄+τQ` به‌روز می‌شوند. پارامتر جاری α قبل از آپدیت دما برای همان batch محاسبه می‌شود. SB3 در این نسخه log-α را بهینه می‌کند و Q هدف را مستقیم به‌کار می‌برد. [SB3 نصب‌شده، sac.py:162–289](evidence/framework_index.json) · [مرجع علمی](https://arxiv.org/abs/1812.05905)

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
