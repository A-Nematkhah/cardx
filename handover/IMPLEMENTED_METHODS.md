# Implemented scientific and engineering methods

The active scientific kernel is a discrete-time 2D multi-agent simulator coupled to maximum-entropy actor-critic. The sampled Bellman update costs approximately O(B×P) for fixed dense network parameter count P, and the archive stores O(T×116) float payload. One-step prefix reconstruction is O(K) simulator steps for K recorded actions in the live episode. The inactive Social Force option applies attraction Kᵢ(v_des−v) and sums A exp((rᵢ+rⱼ−dᵢⱼ)/B) times the unit vector away from each neighbor. It integrates this acceleration over Δt and radially clips the new velocity. Defaults A=2, B=1, Kᵢ=1. The H10 CLI has no Social Force execution or validation. See [policy source](source/src/cardx/_vendor/crowd_nav/policy/social_force.py) and [method map](METHOD_TO_CODE_MAP.csv).

## تفصیل مستند در گزارش مبنا

### ۶. روش‌های علمی و مهندسی حاضر

SAC مدل‌ناپذیر و off-policy با هدف آنتروپی بیشینه، دو Q و دمای تطبیقی در SB3 پیاده شده است. ORCA از موقعیت و سرعت همسایه‌ها نیم‌صفحه‌هایی در فضای سرعت می‌سازد. حل‌گر RVO2 در محدودهٔ سرعت تلاش می‌کند سرعت نزدیک به سرعت ترجیحی را برگزیند. این الگو در رفتار عابران به کار می‌رود. جمع‌آوری مشاهدات همسایه هزینهٔ مرتبهٔ دوم در تعداد عابران دارد و هر عابر یک نمونهٔ RVO2 دارد. هزینهٔ دقیق حل‌گر تابع همسایگی و قیود است. [مقالهٔ SAC](https://arxiv.org/abs/1812.05905) · [منبع ORCA](https://gamma-web.iacs.umd.edu/ORCA/) · [ORCA:64–124](source/src/cardx/_vendor/crowd_nav/policy/orca.py#L64)

مدل ناوبری از دیسک‌های دوبعدی، انتگرال‌گیری گام‌ثابت، کشف هم‌پوشانی گسسته، تصادفی‌سازی بذرپذیر و پاداش پیشرفت و ناراحتی استفاده می‌کند. مرتب‌سازی افراد `O(H log H)` و کمینهٔ فاصله `O(H)` است. نمونه‌گیری replay یکنواخت با جایگذاری و ثبت NPZ ستون‌محور است. ذخیرهٔ RNG و بازپخش فرمان‌ها برای بازسازی شبیه‌ساز و ارزیابی با rollout تازه روش‌های اجرایی همین مبنا هستند. Social Force، سینماتیک unicycle و پیش‌بینی آینده در بخش‌هایی از منبع vendor وجود دارند و CLI این مسیرها را فعال نمی‌کند. نام `srnn` در شبیه‌ساز برای `clip_action` استفاده می‌شود. بازیگر SAC یک MLP است. [observation.py:69–127](source/src/cardx/observation.py#L69) · [خاستگاه CrowdNav](https://arxiv.org/abs/2203.01821) · [اتصال روش به کد](METHOD_TO_CODE_MAP.csv)

### ۱۰. پاداش Native

با `c_t=min_i(||p_t-h_{i,t}||-r_r-r_i)`، `d_t=||p_t-g||` و `P` برابر منفی آخرین فاصلهٔ ذخیره‌شده، ترتیب شاخه‌ها چنین است:

| شرط به ترتیب اولویت | پاداش | اثر و حالت |
|---|---|---|
| `t≥49 s` | `0` | توقف افق. می‌تواند برخورد یا هدف همزمان را در پرچم simulator بپوشاند |
| `c_t<0` | `-20` | جریمهٔ برخورد گسسته و پایان |
| `d_t<0.3 m` | `+10` | پاداش هدف و پایان |
| `c_t<0.25 m` | `10×0.25×(c_t-0.25)` | جریمهٔ نزدیکی پیش از گام. `P` ثابت می‌ماند |
| حالات دیگر | `2×(-d_t-P)` | پیشرفت مثبت و دورشدن منفی. سپس `P←-d_t` |

در reset، `P=-d_0` است. نخستین حرکت امن می‌تواند پاداش صفر بگیرد زیرا پاداش پیش از استفاده از همان فرمان محاسبه می‌شود. توقف پس از پیشرفت قبلی ممکن است هنوز اثر پیشرفت قبلی را حمل کند و پس از خروج از خطر پیشرفت می‌تواند نسبت به آخرین گام امن تجمیع شده باشد. برش، نرمال‌سازی و ضریب مستقیم γ در Native فعال نیست. `γ=.99` در SAC آینده را تنزیل می‌کند و فرم Native برابر شکل‌دهی استاندارد `γΦ(s')−Φ(s)` نیست. در فراخوانی مستقیم کد، هدف ۱۰، حرکت عادی حدود ۰٫۲، پیشرفت ۰٫۵، دورشدن −۰٫۵، توقف ۰، فاصلهٔ ۰٫۱۰ متر −۰٫۳۷۵، برخورد −۲۰ و timeout صفر شد. [پیاده‌سازی Native:465–561](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py#L465) · [نمونه‌های اجرا](NATIVE_REWARD_EXAMPLES.csv)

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
