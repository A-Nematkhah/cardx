# تطبیق شواهد آزمایش‌ها

## Phase 0 و Phase 1

Vanilla Mock تولید، استخراج source، اعتبارسنجی/compile، تعمیر محدود، بازخورد از نتیجه، پالایش و امکان NO_SELECTION را در شواهد پیشین پوشش می‌دهد. آزمون تازهٔ offline تکرار درخواست با پاسخ نامعلوم را با transport مصنوعی رد کرد. بازیابی checkpoint در شواهد قدیمی same-runtime است. ledger، زمان checkpoint را زیرمجموعهٔ آموزش ثبت کرده و سربار خارج از فرایند کامل نیست. اتصال واقعی LLM همچنان NOT_VERIFIED است. Phase 1 بر نصب pin‌شدهٔ SB3، محیط CPU تک‌محیطی، recorder-on/off، checkpoint کامل و frozen policy-only تکیه دارد. به‌جز بررسی snapshotها و subset آزمون‌های synthetic، آزمایش‌های Phase 0/1 دوباره اجرا نشدند. [شواهد Phase 0](../phase_00/evidence/PHASE0_EVIDENCE_CHECKS.json) · [Parity Phase 1](../phase_01/PARITY_REPORT.md)

## Phase 2 Native و کاتالوگ

bundleهای نهایی با checkpoint link، هویت run، جدول SHA و طول آرشیو تطبیق داده شدند. هر دو baseline دقیقاً ۱۰۰٬۰۰۰ گام و ۹۹٬۹۰۰ update دارند. جدول، شمار اپیزود از ۲۰ مورد در هر ردیف است. در این پنل شمار overlap با collision برابر شد.

| گام | Seed 1 موفق/برخورد/timeout | Seed 2 موفق/برخورد/timeout |
|---|---:|---:|
| ۱۰k | ۰ / ۱۱ / ۹ | ۰ / ۱۵ / ۵ |
| ۲۵k | ۳ / ۴ / ۱۳ | ۲ / ۹ / ۹ |
| ۵۰k | ۵ / ۹ / ۶ | ۳ / ۱۰ / ۷ |
| ۱۰۰k | ۸ / ۴ / ۸ | ۶ / ۱۰ / ۴ |

هر ۹ هویت کاتالوگ با SHA متن نرمال‌شده تطبیق داشت و هر ۸ برنامهٔ عددی compile و probe شدند. Native ترتیب timeout، برخورد، رسیدن، discomfort و پتانسیل mutable را دارد. پاداش numeric خروجی Native را در محیط جایگزین می‌کند. حضور Native به‌عنوان دادهٔ factual ثبت‌شده، آن را به یک تابع دریافت‌کنندهٔ flat observation تبدیل نمی‌کند. [محاسبهٔ خام](EXPERIMENT_RECOMPUTATION.json) · [اعتبارسنجی کاتالوگ](PHASE0_AND_CATALOG_RECOMPUTATION.json)

## Phase 3C.1 و تشخیص

برای donor و چهار بازو hash کامل artifactهای checkpoint نهایی و گام‌های آرشیو بررسی شدند. رسید initialization برای Goal A/B و Safety A/B برابر است. هر B در ۲۵k مقدار ۲۴٬۹۰۰ update، ۳٬۱۸۷٬۲۰۰ نمونهٔ own و همین تعداد shared گزارش می‌دهد. نمونه‌دهی ثابت ۵۰٪ و تعداد updateهای مساوی با A نشان می‌دهد دادهٔ donor وارد minibatch مسیر SAC شده است. این رسیدها برای بازیابی وضعیت Shared از مدلِ قدیمی کفایت نمی‌کنند.

| بازو | موفقیت/unsafe در ۱۰k | موفقیت/unsafe در ۲۵k | پیشرفت نرمال میانگین در ۲۵k |
|---|---:|---:|---:|
| Goal A | ۰/۲۰ | ۰/۲۰ | +۰٫۱۳۷ |
| Goal B | ۳/۱۶ | ۰/۲۰ | +۰٫۰۲۵ |
| Safety A | ۰/۴ | ۰/۷ | ‎−۲٫۷۰۳ |
| Safety B | ۰/۲ | ۰/۰ | ‎−۴٫۴۶۴ |

ستون‌های موفقیت/unsafe شمارش مستقل از ۲۰ اپیزود هستند. Safety B در ۲۵k هر ۲۰ بار timeout شد و از هدف دور شد. در آرشیو آموزش Safety B، هر ۲۵٬۰۰۰ گام جابه‌جایی بیش از یک میکرومتر و میانگین جابه‌جایی ۰٫۲۱۹ متر داشت. Goal فرمولی برای فاصله و proxy رسیدن دارد و جریمهٔ صریح برخورد ندارد. Safety فقط از clearance و discomfort استفاده می‌کند و محرک هدف ندارد. این طراحی با رفتارهای مشاهده‌شده سازگار است. علت یگانهٔ شکست از شواهد قابل شناسایی نیست. [گزارش خام محاسبه](EXPERIMENT_RECOMPUTATION.json) · [بررسی تشخیصی](../phase_03c_diagnostic/PHASE_03C_DIAGNOSTIC_REPORT_FA.md)

## RQ‑1، بستهٔ A و RQ‑2

SHA همهٔ shardهای خوانده‌شده در RQ‑1 و بستهٔ A با manifest معتبر شد. نمونهٔ متنی RQ‑1 فقط ۸ مثال دارد. بازحساب واقعی از آرشیو NPZ همهٔ ۲۵۶ گذار را پوشش داد. در بستهٔ A همهٔ ستون‌های factual و reward بین دو مسیر برابرند و hash فایل‌های checkpoint هر دو مسیر معتبر است. در RQ‑2 فعال بودن ۳۰٬۰۰۰ گذار تنها سلامت آرشیو توسعهٔ رفتار آموزشی را می‌رساند. shard سوم بیرون از index و با shard چهارم هم‌هش است و حفظ شده است. هیچ roll-out ارزیابی و هیچ checkpoint learner از آن تلاش وجود ندارد. [RQ‑1](REWARD_AND_REPLAY_VERIFICATION.json) · [بستهٔ A](CONTINUATION_RECOMPUTATION.json) · [RQ‑2](RQ2_RECOMPUTATION.json)
