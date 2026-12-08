# SAC network architecture

FlattenExtractor reads the float32 vector directly. There are separate actor and critic feature extractors with zero trainable parameters, no attention, recurrence, embeddings or value head. Both target critics are initialized by copying critic weights. Parameter counts were introspected from the restored model and are reported in evidence/runtime_config.json. The two actor heads are linear on the second ReLU layer.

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
