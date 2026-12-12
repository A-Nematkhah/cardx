# گزارش علمی کامل H1 Block 2 — بازتولید جفت‌شده Shared Experience در برابر SAC مستقل

<div dir="rtl" lang="fa">

**زمان تولید گزارش:** <code dir="ltr">2026-12-12T20:37:00+03:30</code> (Asia/Tehran)  
**وضعیت بلوک:** COMPLETE  
**پذیرش اکتشافی مشاهده‌شده:** <code dir="ltr">GO_EXPLORATORY_PROMISING_REPLICATION</code>  
**مرز توقف الزامی:** <code dir="ltr">WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY</code>  
**شناسه بلوک:** <code dir="ltr">h1-matched-block-v2</code>  
**مرجع کوتاه قبلی (ناقص):** <code dir="ltr">handover/phase_h1_execution_v2/H1_BLOCK2_REPORT_FA.md</code>  
**بسته شواهد:** <code dir="ltr">handover/phase_h1_execution_v2/CARDX_H1_Block2_Scientific_Review.zip</code>

این سند گزارش علمی کامل Block 2 است و جایگزین خلاصهٔ کوتاه قبلی برای بازبینی علمی می‌شود. هیچ آموزش جدید، Reward C، transfer، Phase 4 یا Block 3 در تولید این گزارش اجرا نشده است.

---

## ۰. خلاصهٔ اجرایی حکم

Block 2 با ترتیب **Treatment → Control**، donor منجمد یکسان، پاداش Reward B، افق علمی ۳۰۰٬۰۰۰ و سقف فیزیکی دوگانهٔ ۳۰۲٬۰۰۰ (۳۰۰k علمی + ۲k waste بازیابی) کامل شد. Treatment هدف کیفیت را در ۵۰k برای نخستین‌بار و در ۱۰۰k با تأیید متوالی رساند؛ Control در ۲۰۰k نخستین‌بار و در ۲۵۰k با تأیید متوالی. الگوی برتری زمانی Treatment نسبت به Control نسبت به Block 1 **بازتولید جهت‌دار** شد (Treatment: همان ۵۰k/۱۰۰k؛ Control حتی زودتر از Block 1 به هدف رسید: ۲۰۰k به‌جای فقط ۳۰۰k). هر دو بازو در ۳۰۰k معیار را حفظ کردند. بودجهٔ فیزیکی Block 2 بدون waste غیرمجاز ماند (`wasted_train=0`). H1 علمی قطعی و صرفه‌جویی محاسباتی تأییدشده همچنان <code dir="ltr">NOT_VERIFIED</code> هستند؛ دو بلوک با donor ثابت اکتشافی‌اند و تعمیم سطح donor ادعا نمی‌شود.

---

## ۱. هدف و پروتکل Block 2

### ۱.۱ هدف علمی

مقایسهٔ جفت‌شدهٔ **Shared Experience (Treatment، نسبت اشتراک ۰٫۵)** در برابر **SAC مستقل (Control، نسبت اشتراک ۰٫۰)** روی همان پاداش گیرنده، همان پنل توسعه، و بذرهای تازهٔ غیرهم‌پوشان با Block 1، برای بررسی اینکه آیا یافتهٔ اکتشافی Block 1 (رسیدن زودتر Treatment به هدف کیفیت بدون فدا کردن ناوبری/ایمنی) **بازتولید** می‌شود.

هدف کیفیت منجمد (هر مرز ارزیابی، ۲۰ اپیزود توسعه):

| معیار | آستانه |
| --- | ---: |
| حداقل موفقیت پاک | ۹ از ۲۰ |
| حداکثر اپیزود ناایمن | ۳ از ۲۰ |

### ۱.۲ قرارداد منجمد (`H1_BLOCK2_PROTOCOL_FREEZE.json`)

| مورد | مقدار |
| --- | --- |
| ترتیب اجرا | **Treatment سپس Control** (برعکس Block 1) |
| بذر شبکه | ۷۲۰۰۱ |
| بذر یادگیرنده | ۷۲۰۰۲ |
| عضو آموزش | <code dir="ltr">h1-matched-outer-v2</code> |
| بذر محیط آموزش (تأییدشده) | ۴٬۱۰۰٬۰۰۰ |
| پنل توسعه | <code dir="ltr">rq2-fresh-dev</code> |
| پاداش گیرنده (Reward B) | <code dir="ltr">fixed_task_v0__progress_clip025_clearance025_v0</code> |
| SHA پاداش B | <code dir="ltr">24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3</code> |
| digest بانک donor (منجمد) | <code dir="ltr">9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f</code> |
| افق علمی committed | ۳۰۰٬۰۰۰ |
| اجازهٔ waste بازیابی | ۲٬۰۰۰ |
| سقف فیزیکی train | ۳۰۲٬۰۰۰ |
| سقف development / reconstruction | ۲۴٬۰۰۰ / ۲٬۰۰۰ |
| دستگاه | CPU |
| LLM پولی / held-out نهایی | ممنوع / بدون دسترسی |

### ۱.۳ سقف دوگانه (dual ceilings)

پس از Block 1 که Treatment با مازاد غیرمجاز ۶۱۷ تعامل فیزیکی ثبت شد، Block 2 صریحاً دو سقف جدا دارد:

1. **سقف علمی committed:** ۳۰۰٬۰۰۰ — افق یادگیری و مرزهای ارزیابی.
2. **سقف فیزیکی:** ۳۰۲٬۰۰۰ = ۳۰۰k + حداکثر ۲k waste بازیابی — فقط برای پوشش وقفه/بازیابی؛ waste به‌عنوان reconstruction برچسب نمی‌خورد و reconcile رو به پایین ممنوع است.

مسیر تولید حسابداری قبل از اجرا با <code dir="ltr">tests/test_h1_block2_production_accounting.py</code> و <code dir="ltr">tests/test_accounting_integrity.py</code> تأیید شد (`ACCOUNTING_PRODUCTION_PATH_VERIFICATION.json`: PASS).

### ۱.۴ مجوزها و اثرانگشت تطبیق اولیه

| بازو | مسیر مجوز | SHA-256 |
| --- | --- | --- |
| Treatment | <code dir="ltr">AUTHORIZATION_TREATMENT.json</code> | <code dir="ltr">009d4681923cbf68ac5f5857f32778f9ddbf0fd1d77db0ae5ab2466f5092b082</code> |
| Control | <code dir="ltr">AUTHORIZATION_CONTROL.json</code> | <code dir="ltr">fc23a19b36cda1d5136c91ae12bbf9e28f94450640f55cf7c7fb3e276a49fae0</code> |

اثرانگشت پارامترهای شبکهٔ اولیه Treatment و Control یکسان است (`MATCHED_INIT_FINGERPRINT.json`: <code dir="ltr">8614f167…591cb65</code>)؛ بذرهای شبکه/یادگیرنده ۷۲۰۰۱/۷۲۰۰۲.

### ۱.۵ آنچه حفظ شد و اجرا نشد

- Block 1 و بستهٔ بستن بازبینی مستقل حفظ شدند (`phase_h1_execution_v1`، `phase_h1_review_closure`).
- بلوک شکست‌خوردهٔ v0 حفظ شد (`phase_h1_execution`).
- Block 1 دوباره اجرا نشد.
- مازاد ۶۱۷ Block 1 مجوز پس‌نگر نگرفت و در حسابداری تاریخی حفظ است.

---

## ۲. تاریخچهٔ اجرا، وقفه، ازسرگیری و تسویه

### ۲.۱ خط زمانی (Asia/Tehran)

| زمان | رویداد |
| --- | --- |
| 2026-12-12T00:44:27+03:30 | انجماد پروتکل؛ راه‌اندازی ناظر detached (PID ۲۲۷۸۸)؛ ترتیب Treatment→Control |
| 2026-12-12T00:44:58+03:30 | شروع Treatment (`attempt-treatment-0001`) |
| ≈2026-12-12T02:44:58+03:30 | اتمام Treatment (mtime فایل <code dir="ltr">result.json</code> زنده) — wall ≈ ۷۱۹۴٫۵ s |
| پس از Treatment | شروع Control روی همان تلاش مجاز (`attempt-control`) |
| تا cursor=۲۴۰٬۰۰۰ | Control به مرزهای ۵۰k…۲۰۰k رسید؛ سپس ناظر/کارگر مرد |
| 2026-12-12T20:05:09+03:30 | تسویهٔ قطعهٔ قطع‌شده: train/dev committed = ۲۴۰٬۰۰۰ / ۱۰٬۸۲۳؛ باقیمانده برای اتمام افق علمی |
| 2026-12-12T20:05:10+03:30 | پاک‌سازی قفل مالک کهنه (PID بازیافتی unrelated `conhost.exe`) |
| 2026-12-12T20:05:41+03:30 | راه‌اندازی مجدد ناظر با skip Treatment و resume Control از ۲۴۰k |
| 2026-12-12T20:06:11+03:30 | شروع قطعهٔ دوم Control (`attempt-control-0002`، ۶۰k باقیمانده) |
| 2026-12-12T20:27:13+03:30 | اتمام Control در ۳۰۰k؛ بسته‌بندی Review zip؛ مرز توقف علمی |

### ۲.۲ جزئیات وقفه و resume دقیق Control

رسید <code dir="ltr">CONTROL_INTERRUPTED_SEGMENT_SETTLEMENT.json</code>:

- وضعیت: <code dir="ltr">INTERRUPTED_SEGMENT_SETTLED</code>
- علت: مرگ ناظر/کارگر؛ فقط هزینهٔ بادوام آرشیو/ارزیابی شارژ شد
- `resume_from_step`: ۲۴۰٬۰۰۰
- wall قطعهٔ اول ثبت‌شده: ۴۸۹۵٫۶۶ s
- checkpoint SHA در تسویه: <code dir="ltr">f0c51738dcc75dcb3ef65e5a318a5cac58859d39155b51081bb1e8bc0a515b0d</code>
- ارزیابی‌های بادوام تا ۲۰۰k حفظ شدند (۰۵۰k…۲۰۰k)

قطعهٔ دوم (`attempt-control-0002`): train ۶۰٬۰۰۰، development ۵۰۶۹، reconstruction ۳۲، wall ≈ ۱۲۳۳٫۳ s، وضعیت `complete`.

Treatment بدون وقفه در یک settlement کامل شد (`attempt-treatment-0001`: updates_completed ۲۹۹۹۰۰، wall ۷۱۹۴٫۵ s، cpu ۷۱۳۸٫۶ s).

### ۲.۳ خروجی‌های نهایی بازوها

| بازو | مسیر زنده | shared_ratio | کیفیت |
| --- | --- | ---: | --- |
| Treatment | <code dir="ltr">runs/h1/matched-v2/attempt-treatment/</code> | ۰٫۵ | <code dir="ltr">REACHED</code> |
| Control | <code dir="ltr">runs/h1/matched-v2/attempt-control/</code> | ۰٫۰ | <code dir="ltr">REACHED</code> |

کپی شواهد داخل بسته: <code dir="ltr">handover/phase_h1_execution_v2/runs/{treatment,control}/</code>.

---

## ۳. منحنی‌های کیفیت Control در برابر Treatment

منبع: <code dir="ltr">H1_BLOCK2_LEARNING_CURVES.csv</code> و `result.json` هر بازو. پنل: ۲۰ اپیزود در هر مرز ۵۰k…۳۰۰k.

### ۳.۱ جدول Control (Block 2)

| گام | پاک | ناایمن | نرخ موفقیت | پیشرفت هدف | هدف H1 |
| ---: | ---: | ---: | ---: | ---: | --- |
| ۵۰٬۰۰۰ | ۱ | ۵ | ۰٫۰۵ | ۰٫۴۳۳ | خیر |
| ۱۰۰٬۰۰۰ | ۷ | ۳ | ۰٫۳۵ | ۰٫۶۸۵ | خیر |
| ۱۵۰٬۰۰۰ | ۱۰ | ۴ | ۰٫۵۰ | ۰٫۶۸۴ | خیر (ناایمن>۳) |
| ۲۰۰٬۰۰۰ | ۹ | ۳ | ۰٫۴۵ | ۰٫۷۲۰ | **بله** (نخستین) |
| ۲۵۰٬۰۰۰ | ۱۱ | ۲ | ۰٫۵۵ | ۰٫۸۴۴ | **بله** (تأیید متوالی) |
| ۳۰۰٬۰۰۰ | ۱۱ | ۳ | ۰٫۵۵ | ۰٫۸۰۱ | **بله** |

### ۳.۲ جدول Treatment (Block 2)

| گام | پاک | ناایمن | نرخ موفقیت | پیشرفت هدف | هدف H1 |
| ---: | ---: | ---: | ---: | ---: | --- |
| ۵۰٬۰۰۰ | ۱۷ | ۲ | ۰٫۸۵ | ۰٫۹۲۳ | **بله** (نخستین) |
| ۱۰۰٬۰۰۰ | ۱۹ | ۰ | ۰٫۹۵ | ۰٫۹۷۵ | **بله** (تأیید متوالی) |
| ۱۵۰٬۰۰۰ | ۱۹ | ۰ | ۰٫۹۵ | ۰٫۹۷۱ | بله |
| ۲۰۰٬۰۰۰ | ۱۹ | ۱ | ۰٫۹۵ | ۰٫۹۳۸ | بله |
| ۲۵۰٬۰۰۰ | ۲۰ | ۰ | ۱٫۰۰ | ۰٫۹۷۲ | بله |
| ۳۰۰٬۰۰۰ | ۲۰ | ۰ | ۱٫۰۰ | ۰٫۹۷۸ | بله |

### ۳.۳ نخستین حصول و تأیید متوالی

| بازو | نخستین مشاهده | تأیید متوالی | در ۳۰۰k | وضعیت |
| --- | ---: | ---: | --- | --- |
| Treatment | ۵۰٬۰۰۰ (۱۷/۲) | ۱۰۰٬۰۰۰ (۱۹/۰) | بله (۲۰/۰) | <code dir="ltr">REACHED</code> |
| Control | ۲۰۰٬۰۰۰ (۹/۳) | ۲۵۰٬۰۰۰ (۱۱/۲) | بله (۱۱/۳) | <code dir="ltr">REACHED</code> |

فاصلهٔ نمونه تا نخستین حصول هدف: Treatment ۵۰k در برابر Control ۲۰۰k → **چهار برابر تأخیر Control** در این بلوک. Treatment از ۵۰k به بعد هرگز زیر آستانه نرفت؛ Control فقط از ۲۰۰k به بعد پایدار ماند.

### ۳.۴ ناوبری و ایمنی (خلاصهٔ مقایسه‌ای)

در تمام مرزهای هم‌زمان، Treatment از نظر موفقیت پاک و پیشرفت هدف بالاتر یا برابر بود و اپیزود ناایمن معمولاً کمتر یا برابر Control بود. در ۳۰۰k: Treatment ۲۰/۰ در برابر Control ۱۱/۳. حفظ کیفیت ناوبری و ایمنی در چارچوب اکتشافی این بلوک برقرار است.

---

## ۴. حسابداری منابع

### ۴.۱ جمع فیزیکی نهایی هر بازو

منبع: <code dir="ltr">H1_BLOCK2_PHYSICAL_ACCOUNTING.json</code> و `physical_accounting.json` بازوها.

| کمیت | Treatment | Control |
| --- | ---: | ---: |
| train_probe attempted/committed | ۳۰۰٬۰۰۰ / ۳۰۰٬۰۰۰ | ۳۰۰٬۰۰۰ / ۳۰۰٬۰۰۰ |
| development | ۸٬۸۲۹ | ۱۵٬۸۹۲ |
| reconstruction | ۰ | ۳۲ |
| wasted_train | **۰** | **۰** |
| افق علمی / سقف فیزیکی / اجازه waste | ۳۰۰k / ۳۰۲k / ۲k | ۳۰۰k / ۳۰۲k / ۲k |
| wall کل (settle) | ۷۱۹۴٫۵۲ s | ۶۱۲۹٫۰۰ s |
| انطباق سقف دوگانه | بله | بله |

Control به‌خاطر دو قطعه و ارزیابی‌های بیشتر تا رسیدن دیرتر به کیفیت، development بالاتری دارد. reconstruction=۳۲ فقط در قطعهٔ ازسرگیری Control ثبت شده است.

### ۴.۲ هزینه تا کیفیت (اندازه‌گیری‌شده در مرزها)

منبع: <code dir="ltr">H1_BLOCK2_COST_TO_QUALITY.csv</code> — زمان‌ها از `checkpoint_cost_profile` **اندازه‌گیری** شده‌اند (نه بازسازی mtime).

| بازو | رویداد | گام | train فیزیکی | wall (s) | cpu (s) | وضعیت wall/cpu |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Treatment | نخستین | ۵۰k | ۵۰٬۰۰۰ | ۱۰۹۷٫۹۶ | ۱۰۹۱٫۲۲ | measured |
| Treatment | تأیید متوالی | ۱۰۰k | ۱۰۰٬۰۰۰ | ۲۲۸۳٫۲۱ | ۲۲۶۷٫۲۸ | measured |
| Treatment | نهایی | ۳۰۰k | ۳۰۰٬۰۰۰ | ۷۱۹۲٫۱۴ | ۷۱۳۶٫۵۵ | measured |
| Control | نخستین | ۲۰۰k | ۲۰۰٬۰۰۰ | ۳۹۵۵٫۳۰ | ۳۹۲۹٫۴۵ | measured |
| Control | تأیید متوالی | ۲۵۰k | ۲۵۰٬۰۰۰ | ۵۱۲۰٫۲۰ | ۵۱۱۱٫۵۱ | measured |
| Control | نهایی | ۳۰۰k | ۳۰۰٬۰۰۰ | ۶۱۲۶٫۴۰ | ۶۱۰۹٫۶۰ | measured |

در Block 2، برخلاف بستهٔ بستن Block 1 که CPU تجمعی مرزها <code dir="ltr">NOT_AVAILABLE</code> بود، CPU مرزها **موجود و اندازه‌گیری‌شده** است.

### ۴.۳ هزینهٔ شامل donor (یادداشت)

Donor digest منجمد است و در این بلوک دوباره ساخته نشده به‌عنوان هزینهٔ train جدید؛ رسید بانک: count=۳۰۰٬۰۰۰، `build_seconds≈4.12`، spot-relabel محدود. نسبت اشتراک ۰٫۵ **معادل صرفه‌جویی ۵۰٪ محاسباتی نیست**. هزینهٔ قطعات شکست‌خورده/قطع‌شده باید در تحلیل فیزیکی بماند؛ در Control قطعهٔ ۲۴۰k تسویه‌شده بخشی از wall کل است. ادغام wall بازسازی‌شدهٔ Block 1 با wall اندازه‌گیری‌شدهٔ Block 2 بدون قید کیفیت اندازه‌گیری مجاز نیست (`H1_TWO_BLOCK_COMPARISON.md`).

### ۴.۴ اوج حافظه (settle)

| بازو | peak working set (bytes) |
| --- | ---: |
| Treatment | ۲٬۴۳۴٬۵۳۱٬۳۲۸ |
| Control (قطعهٔ کامل‌شدهٔ دوم) | ۲٬۲۳۰٬۱۴۵٬۰۲۴ |
| Control (قطعهٔ قطع‌شده) | null در settle وقفه |

---

## ۵. مقایسه با یافته‌های اکتشافی Block 1

Block 1 (`h1-matched-block-v1`) دوباره اجرا نشد؛ فقط برای زمینه از بستهٔ بستن بازبینی مستقل و منحنی‌های v1 استفاده شد.

### ۵.۱ حصول هدف

| بلوک | بازو | نخستین | تأیید متوالی | در ۳۰۰k |
| --- | --- | ---: | ---: | --- |
| ۱ | Control | فقط ۳۰۰k (۱۴/۳) | **ادعا نمی‌شود** | بله |
| ۱ | Treatment | ۵۰k (۱۱/۲) | ۱۰۰k (۱۶/۱) | بله (۱۸/۲) |
| ۲ | Control | ۲۰۰k (۹/۳) | ۲۵۰k (۱۱/۲) | بله (۱۱/۳) |
| ۲ | Treatment | ۵۰k (۱۷/۲) | ۱۰۰k (۱۹/۰) | بله (۲۰/۰) |

### ۵.۲ حکم بازتولید

| ادعا | حکم |
| --- | --- |
| رسیدن زود Treatment به هدف (≈۵۰k) و تأیید در ۱۰۰k | **YES** — بازتولید دقیق زمان‌بندی |
| تأخیر نسبی Control نسبت به Treatment | **YES** — جهت‌دار (Block2: ۲۰۰k در برابر ۵۰k) |
| Control فقط در افق نهایی به هدف می‌رسد | **PARTIAL** — در Block2 Control زودتر (۲۰۰k) رسید و تأیید متوالی دارد |
| حفظ/بهبود ناوبری و ایمنی Treatment | **YES** — در Block2 حتی قوی‌تر (تا ۲۰/۰) |
| انطباق بودجه فیزیکی Treatment | **بهبود مهندسی** — Block1: `NONCOMPLIANT_UNAUTHORIZED_EXCESS_617`؛ Block2: waste=۰ درون سقف دوگانه |
| تعمیم آماری / سطح donor | **ادعا نمی‌شود** |

نتیجهٔ بازتولید کلی: <code dir="ltr">YES_DIRECTIONAL_PARTIAL_ON_CONTROL_TIMING</code> با حفظ هستهٔ یافتهٔ Block 1 (برتری کارایی نمونهٔ Treatment).

### ۵.۳ تفاوت کیفیت اندازه‌گیری زمان

زمان مرزهای Block 1 در بستهٔ closure **بازسازی‌شده** است؛ زمان مرزهای Block 2 **اندازه‌گیری‌شده با profiler** است. برای تصمیم نمونه (گام train تا کیفیت) این تمایز حیاتی نیست؛ برای ادعاهای wall/CPU بین‌بلوکی باید جداگانه نقل شود.

---

## ۶. تصمیم‌های صریح و آنچه NOT_VERIFIED می‌ماند

### ۶.۱ کدهای تصمیم Block 2

| محور | کد |
| --- | --- |
| کارایی نمونه | <code dir="ltr">GO_EXPLORATORY</code> |
| کارایی محاسباتی (گام تازهٔ کمتر تا کیفیت) | <code dir="ltr">GO_EXPLORATORY_FEWER_FRESH_STEPS</code> |
| حفظ کیفیت ناوبری | <code dir="ltr">PRESERVED_OR_BETTER</code> |
| حفظ ایمنی | <code dir="ltr">PRESERVED_OR_BETTER</code> |
| بازتولید نسبت به Block 1 | <code dir="ltr">YES_DIRECTIONAL_PARTIAL_ON_CONTROL_TIMING</code> |
| شواهد اکتشافی کلی دو بلوک | <code dir="ltr">GO_EXPLORATORY_PROMISING_REPLICATION</code> |
| انطباق بودجه فیزیکی Block 2 | <code dir="ltr">COMPLIANT_DUAL_CEILING_ZERO_WASTE</code> |
| H1 علمی قطعی | <code dir="ltr">NOT_VERIFIED_TWO_BLOCK_EXPLORATORY</code> |
| صرفه‌جویی محاسباتی تأییدشده | <code dir="ltr">NOT_VERIFIED</code> |
| تعمیم donor / چند-donor | <code dir="ltr">NOT_VERIFIED</code> |
| Reward C / transfer / Phase 4 | <code dir="ltr">NOT_AUTHORIZED</code> |

### ۶.۲ تفسیر محدود

- دو بلوک جفت‌شده با **یک** donor منجمد هنوز اکتشافی است؛ n کوچک و عدم نمونه‌گیری donor مانع ادعای علمی قطعی H1 است.
- wall کل Treatment > Control است؛ برتری ادعا‌شده بر پایهٔ **گام train تا کیفیت** و کیفیت نهایی است، نه wall کل افق ۳۰۰k.
- Shared ratio ۰٫۵ را نمی‌توان صرفه‌جویی ۵۰٪ خواند.
- مازاد ۶۱۷ Block 1 همچنان غیرمجاز و بدون مجوز پس‌نگر است.
- هزینهٔ فیزیکی کامل تاریخی Shared/child در برخی مسیرهای قدیمی پروژه همچنان در blockers سراسری <code dir="ltr">NOT_VERIFIED</code> مانده؛ این گزارش فقط حسابداری اندازه‌گیری‌شدهٔ Block 2 را تأیید می‌کند.

### ۶.۳ هم‌ترازی با وضعیت زنده

`PROJECT_STATE.json`: `phase_status` / `next_action` = <code dir="ltr">WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY</code>؛ `acceptance.scientific_h1_block2` = <code dir="ltr">COMPLETED_AWAITING_REVIEW</code>؛ تصمیم‌های داخل `active_h1_execution.decisions` با جداول بالا سازگارند (`overall: SEE_REPORT` → این سند).

---

## ۷. بستهٔ شواهد، مسیرها و مانیفست SHA-256

### ۷.۱ مسیرهای اصلی

| نقش | مسیر |
| --- | --- |
| ریشهٔ شواهد Block 2 | <code dir="ltr">D:\Thesis\Implementation\cardx\handover\phase_h1_execution_v2\</code> |
| زیپ بازبینی | <code dir="ltr">...\CARDX_H1_Block2_Scientific_Review.zip</code> |
| مانیفست | <code dir="ltr">...\SHA256_MANIFEST.json</code> (تولید: 2026-12-12T20:27:13+03:30) |
| این گزارش علمی کامل | <code dir="ltr">...\H1_BLOCK2_SCIENTIFIC_REPORT_FA.md</code> |
| Treatment زنده | <code dir="ltr">D:\Thesis\Implementation\cardx\runs\h1\matched-v2\attempt-treatment\result.json</code> |
| Control زنده | <code dir="ltr">D:\Thesis\Implementation\cardx\runs\h1\matched-v2\attempt-control\result.json</code> |
| بستن مستقل Block 1 | <code dir="ltr">D:\Thesis\Implementation\cardx\handover\phase_h1_review_closure\</code> |
| شواهد اجرایی Block 1 | <code dir="ltr">D:\Thesis\Implementation\cardx\handover\phase_h1_execution_v1\</code> |

### ۷.۲ محتوای کلیدی مانیفست (نمونه)

مانیفست برای فایل‌های داخل بسته هش SHA-256 دارد، از جمله:

- گزارش کوتاه، پروتکل، verification، CSV منحنی/هزینه/اپیزود
- `AUTHORIZATION_*.json`، `CHECKPOINT_INDEX.json`
- سورس حسابداری (`source/accounting_integrity.py` و آزمون‌ها)
- `runs/control|treatment/result.json`، ارزیابی‌های ۶ مرز، `physical_accounting.json`، `checkpoint_cost_profile.jsonl`، اثرانگشت init، رسید donor (Treatment)

یادداشت یکپارچگی: این گزارش علمی کامل **پس از** تولید مانیفست ۲۰:۲۷ نوشته شده؛ بنابراین تا بازبسته‌بندی عمدی، hash این فایل داخل `SHA256_MANIFEST.json` / زیپ قبلی نیست. برای بازبینی محتوا، خود Markdown و منابع CSV/JSON مندرج در مانیفست مرجع‌اند. بازنویسی زیپ یا مانیفست در این کار انجام نشد تا شواهد اجرایی دست‌نخورده بمانند.

### ۷.۳ مرجع مقایسه Block 1 (بدون اجرای مجدد)

- <code dir="ltr">handover/phase_h1_review_closure/H1_INDEPENDENT_REVIEW_CLOSURE_FA.md</code>
- <code dir="ltr">handover/phase_h1_review_closure/CORRECTED_PHYSICAL_RESOURCE_ACCOUNTING.json</code>
- منحنی‌ها: <code dir="ltr">phase_h1_execution_v1/{CONTROL,TREATMENT}_LEARNING_CURVES.csv</code>

---

## ۸. مرز توقف و آنچه مجاز / غیرمجاز است

### ۸.۱ مرز توقف

**فقط** <code dir="ltr">WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY</code>.

`NEXT_ACTION.md` و `NEXT_RESEARCH_DECISION.md` هر دو تأکید می‌کنند: از این فایل‌ها Block 3 / Reward C / transfer / Phase 4 را شروع نکنید. `NEXT_RESEARCH_DECISION.md` وضعیت <code dir="ltr">UNAPPROVED</code> دارد.

### ۸.۲ مجاز در این نقطه (پس از پذیرش انسانی گزارش)

- بازبینی علمی مستقل همین بسته و همین گزارش
- تصمیم کاربر برای پذیرش/رد حکم اکتشافی Block 2
- در صورت نیاز: پیشنهاد مجوز جدا برای کار بعدی (بدون خوداجرایی)

### ۸.۳ غیرمجاز بدون مجوز صریح جدید کاربر

- Block 3 یا هر آموزش/ارزیابی شبیه‌ساز جدید
- Reward C
- transfer / Phase 4
- ساخت donor جدید یا تغییر digest منجمد
- LLM پولی / API
- دسترسی held-out نهایی
- بازنویسی رسیدهای تاریخی یا مجوز پس‌نگر برای مازاد ۶۱۷ Block 1
- ادعا کردن H1 علمی قطعی یا صرفه‌جویی محاسباتی تأییدشده صرفاً از این دو بلوک

### ۸.۴ جمع‌بندی یک‌خطی برای تصمیم‌گیر

Block 2 از نظر مهندسی و کیفیت اکتشافی کامل و منطبق بر سقف دوگانه است و یافتهٔ کارایی نمونهٔ Treatment را بازتولید جهت‌دار می‌کند؛ اما پروژه در مرز بازبینی علمی متوقف می‌ماند و هیچ پیشروی پروتکلی خودسرانه مجاز نیست.

</div>
