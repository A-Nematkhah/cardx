# گزارش ممیزی مبنای CARD-X

## ۱. خلاصهٔ اجرایی

**CARD-X یک مبنای اجرایی Native برای CrowdNav H10 دارد. مبنای علمی مبتنی بر آموزش بلندمدت هنوز احراز نشده است.** در اجرای مستقل این ممیزی، CLI روی CPU از گام ۶۴ تا ۱۲۸ ادامه یافت و ۲۸ به‌روزرسانی SAC انجام داد. هر ۱۲۸ گذار فعال بازیابی شد. تنها اپیزود اعتبارسنجی در ۱۹۷ گام با اتمام زمان پایان یافت. این آزمایش برای سنجش کیفیت ناوبری، نرخ برخورد جمعیت یا کاهش هزینه نمونهٔ کافی ندارد. ۷ آزمون در ۱۴٫۱۳ ثانیه قبول شدند. طراحی معماری پژوهشی **GO** و شروع پیاده‌سازی یکپارچهٔ آن **CONDITIONAL GO** است. مبنای علمی فعلاً **NO-GO** است. [اجرای CLI](evidence/cli_smoke.json) · [آزمون‌ها](evidence/tests/short-path.log)

## ۲. هدف و دامنهٔ پژوهش

هدف پژوهش سنجش اثر پاداش طراحی‌شده با LLM و کاهش هزینهٔ کشف پاداش در یادگیری تقویتی ناوبری است. ممیزی حاضر واحد مقایسه را مشخص می‌کند: محیط، فرایند نمونه‌گیری، Native، یادگیرنده، ثبت داده و ارزیابی. ستون «اندازه‌گیری» در این گزارش به خروجی ابزار، «سابقه» به سند یا artifact قبلی، «برآورد» به فرض صریح و «پیشنهاد» به طرح آزمایش آینده اشاره دارد. اجرای دود روی بخش توسعه انجام شد و دادهٔ پنل نهایی خارج از دامنه بود.

## ۳. هویت و شرایط اجرا

| مشخصه | مقدار |
|---|---|
| نام و شناسهٔ قطعی | CARD-X Foundation Baseline v0.1 / `cardx-foundation-v0.1@1c2720e9223eee67978da26f694685cb5384badf` |
| مسیر میزبان و آغاز ممیزی | `D:\Thesis\Implementation\cardx` · ۲۰۲۶-۱۲-۰۸، ۱۰:۴۸:۵۸ تهران |
| شاخه و وضعیت اولیه | `main` · درخت Git تمیز و بدون patch |
| commit تأسیس | `0325259f8660699d53f087656f67202b5f674f97` |
| مرجع استخراج CARD++ | مخزن محلی `card-v1.0`، commit `3dc38509a2ffd752aa7d9ed98cc9193a4825c697` |
| مبنای تاریخی CARD++ | `7738503cb4f8b2e01c2afb4fc446a00bb8cedf2b` · مرجع سابقه |
| simulator | `CrowdSimVarNum` از درخت Git با شناسهٔ `8fbc009662786abc60869e3c34ae6b6c64c386df` · نسخهٔ مستقل simulator در بسته تعریف نشده است |
| میزبان | Windows NT build 26300، Intel Core i7-11800H با ۱۶ پردازندهٔ منطقی، ‎۱۶٬۸۵۰٬۰۷۱٬۵۵۲ بایت RAM قابل استفاده، RTX 3050 Laptop با ۴۰۹۶ MiB و درایور 610.78 |
| اجرا | Python 3.10.11، SB3 2.9.0، Torch 2.11.0+cpu، NumPy 1.26.4، Gym 0.15.7، Gymnasium 1.3.0، pyrvo2 0.0.0 |
| محیط مجازی | `.venv-clean` بدون system site packages، `.venv` دارای system site packages. اجرای ممیزی از محیط اول استفاده کرد |

مدل CPU از رجیستری خوانده شد و با مدل i7-11700H ذکرشده در درخواست تفاوت دارد. فهرست کامل نسخه‌ها، مشخصهٔ افزونهٔ باینری و وضعیت نصب در رسید محیط آمده است. نصب از Python 3.10 و ابزار MSVC استفاده می‌کند و پیش از نصب پروژه باید wheel محلی RVO2 با Cython 0.29.36 ساخته شود. فایل `requirements-win-py310.txt` constraints است و backend و هش تمام wheelها را قفل نمی‌کند. wheel نصب‌شده برای ۳۴ فایل Python با checkout مطابق بود. تکرار محدود روی همین ساخت اثبات شد و بازتولید بین ماشین‌ها و کامپایلرها باز است. [محیط](evidence/environment.json) · [نصب](source/README.md) · [Git](git/BASELINE.txt)

## ۴. ساختار مخزن

`src/cardx` لایهٔ اجرایی، `src/cardx/_vendor` simulator و سیاست‌های استخراج‌شده، `vendor/python-rvo2` کد C++ و رابط Cython، `configs` ورودی smoke، `tests` آزمون‌ها و ابزار مقایسهٔ اختیاری و `docs` اسناد و شواهد تاریخی را دارد. در ZIP درخت منبع در `source/` با مسیرهای اصلی خویش حفظ شده است. راهنمای فایل‌ها مسئولیت و وابستگی‌های هر فایل و فهرست CSV اثرانگشت‌ها را ثبت می‌کند. کد تولیدشدهٔ Cython، محیط‌های مجازی، نتایج موقت و باینری‌ها ورودی تألیف منبع نیستند. [فهرست](FILE_INVENTORY.csv) · [درخت](DIRECTORY_TREE.txt) · [راهنما](SOURCE_FILE_GUIDE.md)

## ۵. معماری اجرا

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

## ۶. روش‌های علمی و مهندسی حاضر

SAC مدل‌ناپذیر و off-policy با هدف آنتروپی بیشینه، دو Q و دمای تطبیقی در SB3 پیاده شده است. ORCA از موقعیت و سرعت همسایه‌ها نیم‌صفحه‌هایی در فضای سرعت می‌سازد. حل‌گر RVO2 در محدودهٔ سرعت تلاش می‌کند سرعت نزدیک به سرعت ترجیحی را برگزیند. این الگو در رفتار عابران به کار می‌رود. جمع‌آوری مشاهدات همسایه هزینهٔ مرتبهٔ دوم در تعداد عابران دارد و هر عابر یک نمونهٔ RVO2 دارد. هزینهٔ دقیق حل‌گر تابع همسایگی و قیود است. [مقالهٔ SAC](https://arxiv.org/abs/1812.05905) · [منبع ORCA](https://gamma-web.iacs.umd.edu/ORCA/) · [ORCA:64–124](source/src/cardx/_vendor/crowd_nav/policy/orca.py#L64)

مدل ناوبری از دیسک‌های دوبعدی، انتگرال‌گیری گام‌ثابت، کشف هم‌پوشانی گسسته، تصادفی‌سازی بذرپذیر و پاداش پیشرفت و ناراحتی استفاده می‌کند. مرتب‌سازی افراد `O(H log H)` و کمینهٔ فاصله `O(H)` است. نمونه‌گیری replay یکنواخت با جایگذاری و ثبت NPZ ستون‌محور است. ذخیرهٔ RNG و بازپخش فرمان‌ها برای بازسازی شبیه‌ساز و ارزیابی با rollout تازه روش‌های اجرایی همین مبنا هستند. Social Force، سینماتیک unicycle و پیش‌بینی آینده در بخش‌هایی از منبع vendor وجود دارند و CLI این مسیرها را فعال نمی‌کند. نام `srnn` در شبیه‌ساز برای `clip_action` استفاده می‌شود. بازیگر SAC یک MLP است. [observation.py:69–127](source/src/cardx/observation.py#L69) · [خاستگاه CrowdNav](https://arxiv.org/abs/2203.01821) · [اتصال روش به کد](METHOD_TO_CODE_MAP.csv)

## ۷. منشأ اجزا و تغییر رفتار

مقایسه از blobهای Git مرجع انجام شد. منبع بدون commit از نسخهٔ محلی Python-RVO2 استخراج شده و برای فایل‌های قابل‌مشاهده متن پس از یکسان‌سازی پایان سطر برابر بود. در CrowdNav بدنهٔ AST توابع `reset`، `step` و `calc_reward` و بدنهٔ `ORCA.predict` برابر است. `observation.py` و چند utility بایت‌به‌بایت برابرند. بخش‌هایی از simulator برای importهای محلی و مسیر headless سازگار شدند. آداپتور Native، هستهٔ checkpoint، استنتاج بذر، کامپایلر عددی و آرشیو از CARD++ آمده‌اند. CLI، تنظیمات مستقل، runner، رسیدها، ساخت wheel و تست‌های سطح foundation در این مخزن یکپارچه شده‌اند. ارزیاب از pilot پیشین اقتباس شده و شمارهٔ case و هش‌های آغاز را افزوده است. [مقایسهٔ منبع](evidence/provenance_comparison.json) · [تغییرات](BEHAVIORAL_CHANGES.md)

مهاجرت فقط اجزای لازم H10 را بسته‌بندی کرده است. ساختار فعلی خطوط آزمایش CARD++، PPO، CLIهای gateها، انتخاب‌گر پاداش، مجموعه‌داده‌ها، checkpointهای تاریخی، backends مدل و شبکهٔ attention/prediction را در بر نمی‌گیرد. شواهد موجود انگیزهٔ کامل همهٔ حذف‌ها را ثبت نکرده‌اند. اعلان MIT شبیه‌ساز و Apache 2.0 بومی نگه داشته شد. فهرست Git مرجع مجوز سراسری CARD++ نشان نداد. بسته محلی برای تحویل به مالک منبع آماده است و دامنهٔ حق بازتوزیع عمومی بخش‌های CARD++ در این ممیزی احراز نشده است. [ثبت منشأ](COMPONENT_PROVENANCE.csv) · [اعلان CrowdNav](source/LICENSE-CrowdNav.txt) · [اعلان RVO2](source/vendor/python-rvo2/LICENSE)

## ۸. شبیه‌ساز CrowdNav

محیط عمومی `CrowdNavEnv` در تنظیم پایهٔ آداپتور ۲۰ عابر دارد. CLI از `PilotEnvironment` با ۱۰ عابر، بازهٔ تغییر تعداد صفر، حالت `with_random` و ربات holonomic استفاده می‌کند. سازندهٔ پایین‌دست count بین ۱ و ۲۰ را می‌پذیرد. ادعای صحت آزمایشی این گزارش به H10 محدود است. موقعیت آغاز و هدف ربات یکنواخت در مربع `[-6,6]²` با فاصلهٔ حداقل ۸ متر پذیرفته می‌شود. موقعیت عابر روی دایرهٔ `6√2` متر با نویز مستقل `U(0,2)` در هر محور و شرط جدایی از موقعیت و هدف عامل‌های موجود پذیرفته می‌شود. هدف نخست عابر قرینهٔ موقعیت آغاز است. سرعت ترجیحی و شعاع عابر به‌ترتیب `U(0.5,1.5)` متر بر ثانیه و `U(0.3,0.5)` مترند. [crowdnav.py:16–141](source/src/cardx/crowdnav.py#L16) · [CrowdSimVarNum:64–146](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py#L64) · [Agent:44–50](source/src/cardx/_vendor/crowd_sim/envs/utils/agent.py#L44)

برای `robot.visible=False` کنترل‌گر ORCA عابر از موقعیت یا سرعت ربات به‌عنوان همسایه استفاده نمی‌کند. با این حال هر پنج ثانیه، گزینش هدف تصادفی برای عابر واجد شرایط با شانس ۰٫۵، موقعیت و هدف ربات را در آزمون جدایی لحاظ می‌کند. بازتولید عابر holonomic هنگام رسیدن به هدف نیز به همین هندسه وابسته است. پس رفتار اجتناب واکنشی به ربات در ORCA غیرفعال است و تغییر فرمان ربات می‌تواند با مسیر بازنمونه‌گیری وابستگی غیرمستقیم ایجاد کند. [CrowdSim:411–446، 676–699](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim.py#L411) · [CrowdSimVarNum:445–458](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py#L445)

## ۹. قرارداد مشاهده، فرمان و گذار

مشاهدهٔ `float32[116]` دارای لبه‌های نامحدود است. مختصات و سرعت بر اساس محورهای جهانی‌اند. مشاهده نرمال‌سازی، ماسک جداگانه، تاریخچه، پیش‌بینی یا شناسهٔ عابر ندارد.

| اندیس | محتوا و واحد |
|---|---|
| ۰–۱ / ۲–۳ / ۴–۵ / ۶ | موقعیت، سرعت، هدف و شعاع ربات در متر یا متر بر ثانیه |
| ۷–۸ | کمینهٔ فاصلهٔ سطحی و فاصلهٔ نزدیک‌ترین عابر، هر دو همان مقدار |
| ۹–۱۲ | اختلاف موقعیت و سرعت نزدیک‌ترین عابر نسبت به ربات |
| ۱۳–۱۵ | فاصلهٔ سطحی نفر دوم و سوم، سپس تعداد قابل رؤیت |
| ۱۶–۱۱۵ | بیست ردیف پنج‌تایی `dx,dy,dvx,dvy,radius` مرتب بر اساس clearance. ردیف خالی صفر است |

مقدار sentinel فاصلهٔ رتبهٔ غایب ۱۵ متر است. میدان دید پیش‌فرض ۳۶۰ درجه و برد سطحی ۵ متر تنها در شمارش دیده‌شده اعمال می‌شوند. بلوک افراد و فاصله‌ها همهٔ عابران شبیه‌ساز را مشاهده می‌کنند و مشاهدهٔ سنسوری واقع‌گرایانه را مدل نمی‌کنند. فرمان `a∈[-1,1]^2` به `u=v_pref·a` و سپس `v=u·min(1,v_pref/||u||)` تبدیل می‌شود، با بردار صفر برای فرمان صفر. در H10 سرعت ترجیحی ربات ۱ متر بر ثانیه است. پیشروی `p'=p+0.25v` و سرعت جدید `v'=v` است. این طرح محدودیت شتاب یا چرخش فعال ندارد. [observation.py:15–127](source/src/cardx/observation.py#L15) · [crowdnav.py:203–252](source/src/cardx/crowdnav.py#L203) · [SRNN:17–31](source/src/cardx/_vendor/crowd_nav/policy/srnn.py#L17)

در هر گام فرمان ربات و حرکات عابران محاسبه می‌شوند. تابع Native روی حالت پیش از انتگرال‌گیری اجرا می‌شود. حتی گام terminal موقعیت همهٔ عامل‌ها را به‌روزرسانی می‌کند. زمان و شمارنده افزایش می‌یابند، مشاهدهٔ داخلی simulator تولید می‌شود و ممکن است اهداف یا عابران تغییر کنند. مشاهدهٔ تخت پس از بازگشت از simulator از حالت نهایی ساخته می‌شود. `SACEnvironment` انقضا را `truncated` و رسیدن/برخورد را `terminated` اعلام می‌کند. مرز بومی در زمان پیش از گام ۴۹ ثانیه عمل می‌کند، بنابراین timeout معمول ۱۹۷ گام یا ۴۹٫۲۵ ثانیه است. watcher آداپتور حداکثر اسمی ۲۰۰ گام دارد. در SB3 successor واقعی در `terminal_observation` حفظ می‌شود و بعد از reset خودکار مشاهدهٔ تازه برای انتخاب فرمان بعدی می‌رسد. [CrowdSimVarNum:366–561](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py#L366) · [environment.py:38–57](source/src/cardx/environment.py#L38) · [قرارداد گذار](TRANSITION_CONTRACT.md)

## ۱۰. پاداش Native

با `c_t=min_i(||p_t-h_{i,t}||-r_r-r_i)`، `d_t=||p_t-g||` و `P` برابر منفی آخرین فاصلهٔ ذخیره‌شده، ترتیب شاخه‌ها چنین است:

| شرط به ترتیب اولویت | پاداش | اثر و حالت |
|---|---|---|
| `t≥49 s` | `0` | توقف افق. می‌تواند برخورد یا هدف همزمان را در پرچم simulator بپوشاند |
| `c_t<0` | `-20` | جریمهٔ برخورد گسسته و پایان |
| `d_t<0.3 m` | `+10` | پاداش هدف و پایان |
| `c_t<0.25 m` | `10×0.25×(c_t-0.25)` | جریمهٔ نزدیکی پیش از گام. `P` ثابت می‌ماند |
| حالات دیگر | `2×(-d_t-P)` | پیشرفت مثبت و دورشدن منفی. سپس `P←-d_t` |

در reset، `P=-d_0` است. نخستین حرکت امن می‌تواند پاداش صفر بگیرد زیرا پاداش پیش از استفاده از همان فرمان محاسبه می‌شود. توقف پس از پیشرفت قبلی ممکن است هنوز اثر پیشرفت قبلی را حمل کند و پس از خروج از خطر پیشرفت می‌تواند نسبت به آخرین گام امن تجمیع شده باشد. برش، نرمال‌سازی و ضریب مستقیم γ در Native فعال نیست. `γ=.99` در SAC آینده را تنزیل می‌کند و فرم Native برابر شکل‌دهی استاندارد `γΦ(s')−Φ(s)` نیست. در فراخوانی مستقیم کد، هدف ۱۰، حرکت عادی حدود ۰٫۲، پیشرفت ۰٫۵، دورشدن −۰٫۵، توقف ۰، فاصلهٔ ۰٫۱۰ متر −۰٫۳۷۵، برخورد −۲۰ و timeout صفر شد. [پیاده‌سازی Native:465–561](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py#L465) · [نمونه‌های اجرا](NATIVE_REWARD_EXAMPLES.csv)

## ۱۱. یادگیرنده SAC و معماری شبکه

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

## ۱۲. Replay Buffer یادگیرنده

`ReplayBuffer` حلقوی SB3 مشاهده و successor با شکل `(1000000,1,116)`، فرمان مقیاس‌شده `(1000000,1,2)` و سه ستون reward، done و timeout را به‌صورت float32 ذخیره می‌کند. با Box متقارن، مقیاس فرمان همان بازهٔ ورودی است. سرعت فیزیکی پس از برش داخل buffer ذخیره نمی‌شود. نمونه‌گیری تا `pos` یا از کل ظرفیت پرشده با جایگذاری است. داده‌ها شناسهٔ اپیزود یا بذر ندارند. `timeouts` ماسک done را برای یادگیری اصلاح می‌کند. دو آرایهٔ مشاهده از یکدیگر جدا هستند. ظرفیت کامل ۹۴۸٬۰۰۰٬۰۰۰ بایت آرایه، نزدیک ۹۰۴ MiB، دارد. اندازهٔ آرایه با RSS فرایند و اندازهٔ فشردهٔ ذخیره برابر نیست. [مشاهدهٔ runtime](evidence/runtime_config.json) · [SB3 نصب‌شده](evidence/framework_index.json)

## ۱۳. ثبت انتقال

`TrainingObserver` پس از گام واقعی، پیش از auto-reset، `pre_obs` و `next_obs`، فرمان و سرعت اجراشده، reward بومی و reward یادگیرنده، پرچم‌ها، case، seed و clearance را ثبت می‌کند. `training_step` یک‌مبنا، `episode_step` صفرمبنا و `episode_id` شمارهٔ نخستین گام اپیزود است. فرمت v1 در هر سطر ۱۰۱۴ بایت قبل از فشرده‌سازی دارد. در flush، `np.savez_compressed`، هش فایل و زنجیرهٔ parent با مانیفست اتمی منتشر می‌شوند. قفل یک‌نویسنده، و در resume کنترل cursor و هش شاخهٔ فعال برقرار است. تلاش‌های پس از مرز checkpoint غیرفعال و روی دیسک نگه داشته می‌شوند. سیاست پاک‌سازی خودکار وجود ندارد. [recording.py:7–60](source/src/cardx/recording.py#L7) · [transitions.py:19–207](source/src/cardx/transitions.py#L19) · [نمونهٔ واقعی](SAMPLE_TRANSITIONS.jsonl)

## ۱۴. آمادگی برای reward relabeling

`relabel_shards` اکنون پاداش جایگزین را از `pre_obs, action, next_obs` برای shard فعال محاسبه می‌کند. CLI تعداد اختلاف float32 با `sac_reward` را چاپ می‌کند. خروجی روی buffer یادگیرنده، rolloutها یا قیمت تخمینی اعمال نمی‌شود. محدودکنندهٔ AST یک تابع عددی کوچک با اندیس‌های literal و عملیات مشخص را می‌پذیرد. تمام خروجی‌های total و component باید متناهی باشند. اجرای آنلاین مقدار جزء را بررسی می‌کند اما آن را ذخیره نمی‌کند. [reward.py:9–217](source/src/cardx/reward.py#L9) · [transitions.py:209–235](source/src/cardx/transitions.py#L209)

مشاهدهٔ دو سوی گذار، فرمان، clearance و پرچم‌ها برای خانواده‌هایی از هزینه‌های محلی کافی‌اند. اهداف و شناسهٔ پایدار عابران، ترتیب RNG، حالت ORCA، حالت کامل simulator، مقدار `P` Native، اجزای reward و احتمال فرمان سیاست رفتار در تک‌سطر وجود ندارند. Native کل اپیزود را می‌توان از reward ثبت‌شده خواند. بازحساب دقیق Native از تک‌سطر مستقل، به‌ویژه در مرز هندسی و پس از خطر، قابل اتکا نیست. برای اشتراک replay در آینده به provenance سیاست، قرارداد ثابت dynamics و terminal، نسخهٔ reward، آزمون پوشش و کنترل نرخ sampling نیاز است. دادهٔ رفتار تاریخی از پیامد فرمانی که اجرا نشده است اطلاع نمی‌دهد. [observation.py:69–127](source/src/cardx/observation.py#L69) · [TRANSITION_SCHEMA.json](TRANSITION_SCHEMA.json) · [آمادگی relabeling](REWARD_RELABELING_READINESS.md)

## ۱۵. ادامه از checkpoint

| بخش | داده و کاربرد |
|---|---|
| `model.zip` | پارامتر actor، Q و Q هدف، optimizer actor و critic، log-α و optimizer دما، شمارنده‌ها و آخرین مشاهدهٔ SB3 |
| `replay.pkl.gz` | pickle فشرده‌شدهٔ replay همراه cursor، اندازه و داده‌های حالت |
| `state.pkl` | Python/NumPy/Torch CPU RNG، RNG محیط‌ها و فضاها، آخرین monitor/vector، seed و case، prefix فرمان و اثرانگشت simulator |
| `checkpoint.json` و `checkpoint_link.json` | schema، identity، افق و شمارنده‌ها، هش سه فایل و اتصال به cursor آرشیو |

در restore مدل و buffer بار می‌شوند. محیط از همان case reset می‌شود، فرمان‌های جاری تا مرز از نو اعمال می‌شوند و مشاهدهٔ آخر و digest کنترل می‌شوند. وضعیت کامل C++ جداگانه ذخیره نشده است. سپس RNG بازیابی می‌شود. RNG CUDA ذخیره نمی‌شود. اجرای پایه تک‌محیطی، تک‌گامی، CPU، بدون action noise یا gSDE یا VecNormalize است. `model.zip` به‌تنهایی برای inference سازگار قابل بارگذاری است. اجراهای هم‌پیکربندی و هم‌پاداش قابلیت ادامهٔ دقیق در مرز آزموده‌شده دارند. سناریوی تست ۴۵ گام، قطع در گام ۱۴ وسط اپیزود، ۶ گام superseded، و بازگشت برابری مدل، entropy، replay، RNG، مشاهده و fingerprint را بررسی می‌کند. ادامه تحت پاداش تغییرکرده از مسیر CLI رد می‌شود. خواندن pickle تنها برای artifact با منشأ مورد اعتماد است. [checkpoint.py:68–107، 138–279](source/src/cardx/checkpoint.py#L68) · [آزمون تداوم](source/tests/test_transition_archive.py#L75)

## ۱۶. روش ارزیابی

`cardx.cli validate --out <run>` checkpoint متصل را باز می‌کند و از محیط تازهٔ `val` با reward بومی، `predict(deterministic=True)` و بذر جدا استفاده می‌کند. برای محاسبهٔ خطر، wrapper موقتاً فاز step را به `train` می‌برد تا circle Native برقرار بماند. reset همچنان در `val` است. RNGهای سراسری و mode شبکه بازیابی می‌شوند. fingerprint محیط آموزشی پیش و پس مقایسه می‌شود. مسیر evaluator هیچ فراخوانی train یا optimizer ندارد. اندازهٔ دستهٔ smoke برابر ۱ است و برای مجموعهٔ مستقل ارزیابی تحقیقاتی شمار کافی ندارد.

بذر مؤثر `offset_phase+case+seed` و offsetهای train/val/test به‌ترتیب ۲۰۰۰، صفر و ۱۰۰۰ هستند. اندازهٔ رزرو val صد و test پانصد است. برای smoke، بازهٔ محافظه‌کار train برابر ۲۰۰۱…۲۱۲۹ و val برابر ۹۸۰۰۱۷ است. preflight هم‌پوشانی بین نقش‌ها و wrap را رد می‌کند. امضای observation و حالت فیزیکی در eval ثبت می‌شود. `check_isolation` به‌صورت اختیاری هم‌پوشانی هش‌ها را نیز چک می‌کند و `Config` تنها رزرو seed را عبور می‌دهد. نقش‌های development/calibration/final در API نام‌گذاری شده‌اند و پنل اجرایی یا قبول نتیجه با آن‌ها در CLI تعریف نشده است. [config.py:19–33](source/src/cardx/config.py#L19) · [evaluation.py:7–61](source/src/cardx/evaluation.py#L7) · [ثبت پارتیشن](SCENARIO_PARTITION_REGISTER.csv)

## ۱۷. ایمنی و معنای سنجه‌ها

برخورد simulator از هم‌پوشانی دیسک‌ها پیش از حرکت به دست می‌آید. `geometric_overlap_steps` و `minimum_clearance_m` فاصله را بعد از گام می‌سنجند. آزمون برخورد پیوسته درون گام وجود ندارد و تقدم timeout می‌تواند برخورد همان لحظه را بپوشاند. موفقیت یعنی `ReachGoal`، پیشرفت نرمال `(d0−df)/max(d0,1e−9)`، و راندمان مسیر در اپیزود موفق `d0/sum(||Δp||)` است. زمان ناوبری تنها برای موفقیت، و زمان ناراحتی از تعداد گام‌های clearance کمتر از ۰٫۲۵ ضرب‌در dt به دست می‌آید. CLI نرخ موفقیت و برخورد را با میانگین indicator گزارش می‌کند. مسیر reward، سنجهٔ ارزیابی، شرط آماری و محدودکنندهٔ عمل نقش‌های جدا دارند. تنها قید فعال فرمان، حد سرعت سینماتیکی است. shield، قید آماری برخورد، حداقل نرخ موفقیت و تضمین ایمنی در CLI پیاده نشده‌اند. [safety.py:3–10](source/src/cardx/safety.py#L3) · [evaluation.py:21–55](source/src/cardx/evaluation.py#L21) · [تعریف سنجه‌ها](METRIC_DEFINITIONS.csv)

## ۱۸. حسابداری منابع

به هر train یا validate موفق یک رسید شامل `perf_counter`، زمان CPU process، شمار گام و برای train اختلاف `_n_updates` تعلق می‌گیرد. این شمارنده یک iteration الگوریتم است و سه فراخوانی optimizer (دما، منتقد، actor) آن را تشکیل می‌دهند. validation علاوه بر زمان کل، زمان rollout را می‌دهد. زمان launch Python از رسید درون فرایند بیرون است. هر فراخوانی یک رسید جدا دارد. بازسازی episode prefix در شمار رسمی train وارد نمی‌شود اما زمان آن در رسید هست. رسید شامل peak RSS، GPU utilization، قیمت، انرژی یا شکست‌های بدون receipt نیست. [run.py:53–61، 119–156](source/src/cardx/run.py#L53)

## ۱۹. اجرای واقعی از ابتدا تا انتها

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

## ۲۰. آزمون‌ها و شواهد

| مشاهده | نتیجه و حدود |
|---|---|
| pytest تاریخی نصب تمیز | ۷ قبول در ۱۲٫۰۶۸ ثانیه، صفر failure/error/skip. JUnit حفظ شده است |
| pytest این ممیزی، temp بلند | ۵ قبول و ۲ شکست با WinError 3 هنگام ساخت مسیر staging |
| pytest این ممیزی، مسیر کوتاه | ۷ قبول در ۱۴٫۱۳ ثانیه، صفر شکست/skip و ۲ هشدار تبدیل Box به float32 |
| CLI امروز با محیط نصب‌شده | ۱۲۸ گام فعال، ۲۸ update، ارزیابی ۱۹۷ گام با timeout. digest آغاز و نتیجه با سابقه یکسان |
| تطبیق تاریخی با CARD++ | چهار مسیر train/val (دو Native و دو عددی)، ۴۵ snapshot learner عددی و دو case اعتبارسنجی |
| تطبیق فعلی منبع | هش مقصد و blobهای مرجع، AST Native، step/reset/ORCA. این مقایسه به کد pinned تکیه دارد |
| بازاجرای فعلی probe در CARD-X | هش هر چهار مسیر و digest مجموعهٔ ۴۵ وضعیت با رسید تاریخی برابر بود. دو case توسعه اجرا شد. رسید قدیمی فقط برابری آن دو case را ثبت کرده و ردیف‌های آن‌ها را نگه نداشته است. [خروجی probe](evidence/current_parity_probe.json) |
| بررسی فایل‌های checkpoint | هش سه payload در هر یک از چهار checkpoint تاریخی و تازه با manifest سازگار بود. [رسید](evidence/checkpoint_file_integrity.json) |

آزمون‌های واحد رزرو و finite، و آزمون‌های یکپارچهٔ CLI داخلی، منشعب‌شدن آرشیو، فساد shard، reward relabeling و parity ادامه، موارد شمارش‌شده‌اند. `tests/reference_parity.py` ابزار اجرای اختیاری خارج از جمع‌آوری pytest است. پوشش خط اندازه‌گیری نشد. تست دارایی‌های فیزیکی دنیای واقعی، GPU، crash سخت، عبور کامل از یک میلیون گام، دوام در layoutهای دیگر و تضمین عدم تداخل پنل نهایی خارج از شواهد موجودند. [ثبت آزمون‌ها](TEST_REPORT.md) · [نقشهٔ تست](TEST_COVERAGE_MAP.csv) · [شواهد](VERIFICATION_EVIDENCE_REGISTER.csv)

## ۲۱. هزینهٔ محاسباتی

اندازه‌گیری امروز: ۳٫۵۲ ثانیه برای ۶۴ گام نخست و ۵٫۲۵ ثانیه برای ۶۴ گام همراه ادامه و ۲۸ update. زمان فرایند برای این دو بخش ۳٫۲۰ و ۵٫۰۳ CPU-second بود. rollout اعتبارسنجی ۱۹۷ گام در ۰٫۷۳۵ ثانیه (حدود ۲۶۸ گام بر ثانیه) و کل validation در ۳٫۴۶ ثانیه بود. probe محیط بدون learner و recorder حدود ۳۶۹ گام بر ثانیه شامل reset به دست آورد. ذخیره و بازکردن یک checkpoint ۱۲۸ گام حدود ۱٫۷۰ و ۱٫۲۹ ثانیه طول کشید. اندازهٔ checkpoint تازه حدود ۸٫۵۱ MB، کل اجرای دود ۱۴٫۷۴ MB، و اندازهٔ چهار NPZ حدود ۷۲ KB بود. خواندن/اعتبارسنجی ۱۲۸ سطر ۰٫۰۲۸ ثانیه بود. نرخ نوشتن خالص و سربار جفت‌شدهٔ recorder، peak RAM/VRAM و utilization GPU اندازه‌گیری نشدند. Torch ساخت CPU است. [اندازه‌گیری مستقیم](evidence/direct_measurements.json) · [رسید CLI](evidence/cli_smoke.json)

برآورد سناریویی از دو نرخ سرتاسری کوتاه ۱۲٫۱۸ و ۱۸٫۲۰ گام بر ثانیه حاصل می‌شود. نرخ ۱۸٫۲۰ فقط warmup را دیده و هیچ‌یک به steady state تعمیم معتبر ندارد.

| گام | بازهٔ حسابی حاصل از نرخ‌های smoke |
|---|---|
| ۱٬۰۰۰ | ۰٫۹۲–۱٫۳۷ دقیقه |
| ۱۰٬۰۰۰ | ۹٫۲–۱۳٫۷ دقیقه |
| ۱۰۰٬۰۰۰ | ۱٫۵۳–۲٫۲۸ ساعت |
| ۵۰۰٬۰۰۰ | ۷٫۶۳–۱۱٫۴ ساعت |
| ۱٬۰۰۰٬۰۰۰ | ۱۵٫۳–۲۲٫۸ ساعت |

فرض این حساب ثابت بودن نرخ و کنار گذاشتن تغییر الگوی checkpoint و ارزیابی است. کاربرد آن صرفاً برآورد حساسیت است. بعد از warmup، نسبت update بالا می‌رود و دادهٔ بیشتر فشرده‌سازی و فضای ذخیره را تغییر می‌دهد. چون serialization کل بافر را می‌بیند، cadence دود برای run بلند باید جداگانه سنجیده شود. [مشخصات هزینه](COMPUTE_BASELINE.md) · [جدول اندازه‌گیری](RESOURCE_MEASUREMENTS.csv)

## ۲۲. استقلال مخزن

در مسیر train/validate import مربوط به CARD++ یافت نشد. اجرای جدا با `python -I -B` از پوشهٔ کاری مستقل و نصب wheel، بدون مسیر import مرجع، CLI train/resume/validate و شمارش آرشیو را گذراند. در ۴۴ مسیر source/runtime بررسی‌شده reparse point دیده نشد و metadata نصب، editable نبود. bootstrap پروژه به Git در runtime متکی نیست. آزمون مقایسهٔ `reference_parity.py` عمداً مسیر اصلی را فقط برای اجرای مقایسه می‌گیرد. dependencyهای محلی شامل محیط Python، wheel بومی RVO2، DLLهای runtime و فایل config هستند. سقف طول مسیر ویندوز همین‌جا اثر اجرایی داشت. نصب و parity روی میزبان دیگر به بازسازی و آزمون پشته نیاز دارد. [آزمون استقلال](INDEPENDENCE_AUDIT.md) · [رسید مسیرها](evidence/isolation.json)

## ۲۳. قابلیت‌های فعلی

بسته شامل simulator Native H10، SAC، Replay Buffer، runner CPU، کامپایلر numeric reward و خواندن دوبارهٔ داده، recorder، checkpoint، evaluator توسعه، رزرو بذر و رسید هزینه است. Replay، recorder و checkpoint برای نمونهٔ تک‌محیطی همان پاداش تست شده‌اند. نسخهٔ پاداش در identity ثبت می‌شود و مسیر CRN گسترده، اجرای GPU و پنل نهایی واجد شواهد این ممیزی نیستند. [ماتریس قابلیت](CAPABILITY_MATRIX.csv)

## ۲۴. قابلیت‌های غایب

تابع عددی و جزءهای اختیاری مبنایی محدود برای modular reward هستند. حافظهٔ اجزا، تولید و بررسی معنایی LLM، حذف موارد تکراری بر پایهٔ رفتار، shared replay یادگیرنده، سیاست‌های موازی، انتقال actor/critic بین rewardها، تخصیص fidelity و seed، پیش‌بینی منحنی، تخمین عدم‌قطعیت، گزینش ایمن نامزد، refinement بر مبنای شکست، بهینه‌سازی بیزی و کشف انتهابه‌انتها مسیر اجرایی ندارند. LaRes، ORSO، EvoNav، MLREF و SD-KRE اجزای فعال این معماری نیستند. برچسب EvoNav در config بیانگر خاستگاه پارامتر محیط است. [نقاط اتصال](FUTURE_ARCHITECTURE_READINESS.md)

## ۲۵. محدودیت‌های علمی و مهندسی

کاهش مشاهده‌پذیری مصنوعی به دلیل دسترسی بلوک مشاهده به همهٔ افراد، فقدان واکنش مستقیم ORCA به ربات، نمونه‌برداری گسسته از برخورد، lag پاداش پیشرفت و تغییر عابر بعد از مشاهدهٔ داخلی بر ادعای انتقال علمی اثر می‌گذارند. هش هویت checkpoint نسخه و digest باینری RVO2 را دارد و build دقیق Torch/CPU و همهٔ DLLها را قفل نمی‌کند. manifest آرشیو در هر flush دوباره نوشته می‌شود و پایگاه دادهٔ مشترک نیست. `--resume` بعد از توقف عمدی میان checkpointها می‌تواند در یک مرز موقت ذخیره کند. crash یا قطع در فاصلهٔ rename checkpoint تا انتشار link ممکن است checkpoint بدون لینک و conflict نام ایجاد کند. چنین خرابی و بازیابی آن در شواهد تست نشده است. مسیر بلند Windows یک محدودیت بازتولیدشده است. [checkpoint.py:174–220](source/src/cardx/checkpoint.py#L174) · [recording.py:38–60](source/src/cardx/recording.py#L38)

## ۲۶. نقاط اتصال آینده

برای طراحی، `reward.py` مرز تابع پاداش، `transitions.py` مرز دادهٔ factual، `evaluation.py` مرز معیار و `run.py` محل قرارداد بودجه است. طراحی shared replay باید سیاست جمع‌کننده، بازپخش و یکسانی transition kernel و semantics پایان را مشخص کند. انتقال وزن باید به‌طور جداگانه از انتقال optimizer و Q تحت reward جدید آزموده شود. انتخاب ایمن نامزد مستلزم طرح آماری، نسخهٔ صریح scenario و کنترل دسترسی به بخش نهایی است. در این ممیزی نقطهٔ اتصال‌ها مستند شدند. [نقشهٔ روش](METHOD_TO_CODE_MAP.csv) · [ماتریس آمادگی](CAPABILITY_MATRIX.csv)

## ۲۷. تصمیم پذیرش

| موضوع | حکم | دلیل و شاهد |
|---|---|---|
| Foundation completeness | GO | CLI مستقل و مسیر کامل smoke، ۷ آزمون. دامنه H10 CPU |
| Repository independence | GO | نصب wheel و اجرای ایزوله با منبع مطابق |
| Environment integrity | CONDITIONAL GO | H10 و مسیرها آزموده شدند. برخورد گسسته و واکنش بیرونی محدود است |
| Native reward fidelity | GO | AST مرجع برابر، شواهد parity و فراخوانی‌های مثال. دامنهٔ Native H10 |
| SAC implementation integrity | GO | SB3 نسخه‌دار، ۲۸ update و snapshot آزموده شد. حکم مهندسی مسیر CPU است |
| Transition recording integrity | GO | زنجیره، فساد، boundary، relabeling و ۱۲۸ ردیف بررسی شدند |
| Replay Buffer readiness | CONDITIONAL GO | replay تک‌سیاست تأیید شد. مسیر مشترک و reward تعویضی وجود ندارد |
| Checkpoint continuation | GO | parity همان پاداش روی CPU در مرز آزموده‌شده. تغییر پشته و crash خارج از حکم‌اند |
| Evaluation integrity | CONDITIONAL GO | جداسازی و RNG آزموده شدند. ارزیابی موجود توسعه‌ای و کوچک است |
| Scientific baseline qualification | NO-GO | آموزش Native بلندمدت و تکرار چند seed در CARD-X احراز نشده‌اند |
| New architecture design | GO | interfaceها، دادهٔ ثبت‌شده و ابهام‌ها مشخص‌اند |
| New architecture implementation | CONDITIONAL GO | شروع نسخهٔ یکپارچه مشروط به qualification Native و تثبیت قرارداد داده، هزینه و ارزیابی است |

شاهد اجرایی سه حکم اول در رسید CLI و آزمون است. شاهد Native، checkpoint و replay به‌ترتیب از تطبیق منبع و آزمون checkpoint به دست می‌آید. حکم پژوهشی به اندازهٔ آزمایش و دامنهٔ evidence وابسته است. [ثبت شواهد](VERIFICATION_EVIDENCE_REGISTER.csv)

## ۲۸. گام‌های بعدی پژوهش

۱. پیش از مقایسه، benchmark Native H10 را با تعریف تقدم timeout/برخورد، budget ثابت، چند seed آموزشی و سناریوهای توسعه با رزرو ثبت‌شده تثبیت کنید. منحنی یادگیری، CPU-second، هزینهٔ save و eval، پوشش سناریو و عدم‌قطعیت را گزارش کنید.

۲. آزمایش بازیابی در وقفهٔ کنترل‌شده و طول مسیرهای رایج Windows را اضافه کنید. حکم cross-machine و سازگاری changed-reward به شاهد مستقل نیاز دارند.

۳. در پژوهش relabeling، ابتدا چند تابع قابل محاسبهٔ offline و testهای توافق online/offline تعیین کنید. قید اطلاعاتی state و کیفیت پوشش دادهٔ off-policy را پیش از اجرای چندنامزدی ثابت کنید.

۴. پیش از ادعای برتری علمی، Native بازآموزی‌شده و کنترل‌های بودجه‌ای را با سناریو و seed جفت، سنجه‌های مستقل و بازه‌های عدم‌قطعیت مقایسه کنید. سابقهٔ CARD++ برای فرضیه و تنظیم pilot قابل استفاده است و وزن‌ها یا نرخ موفقیت تاریخی مستقیماً شاهد عملکرد CARD-X نیستند. [مبنای علمی](SCIENTIFIC_BASELINE.md) · [پرسش‌های باز](OPEN_RESEARCH_QUESTIONS.md)
