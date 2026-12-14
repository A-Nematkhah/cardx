# ادغام اصلاحات پس از ممیزی CARD‑X

اصلاحات در منبع تولید ادغام و روی Windows بررسی شدند. **۸۱ آزمون آفلاین و مصنوعی پاس شد.** مسیر اجرایی بدون مجوز جدید fail-closed است. RQ‑2 و H1 هر دو **NO_GO** باقی ماندند. مرز رسمی پروژه **WAIT_AT_POST_AUDIT_INTEGRATION_REVIEW_BOUNDARY** است.

## نتیجهٔ مهندسی

| حوزه | تصمیم مستقل | شاهد و حد تصمیم |
|---|---|---|
| ادغام تولید | CONDITIONAL_GO | ادغام و اجرای آزمون‌ها روی منبع اصلی انجام شد. تست تولید با شبیه‌ساز NOT_VERIFIED |
| پذیرش مجوز | GO آفلاین | مجوز زمان‌دار و hash-pinned، یکتایی اجرای تازه، resume صریح، خروجی، source/runtime، reward، config، scenario و منابع. ورود واقعی بدون مجوز رد شد |
| هویت runtime | GO آفلاین | ساخت هویت زیر CPU یک‌ترد قطعی و مقایسهٔ کامل producer/resume/evaluator. هویت تاریخی تغییر نکرد |
| انتشار ویندوز | GO روی فایل‌سیستم ویندوز | concurrrent reader واقعی، خطای گذرا و ماندگار، retry exhaustion، process exit و orphan. علت قفل تاریخی UNAVAILABLE |
| بازیابی standalone | CONDITIONAL_GO | آزمون پنجره‌های انتشار و exact identity آفلاین پاس شد. ادامهٔ دقیق با منبع جدید روی SAC واقعی NOT_VERIFIED |
| تطبیق ارزیابی | GO مصنوعی | بازیابی از link بدون index، رسید مستقل، تکرار فیزیکیِ هزینه‌دار و تجمیع دوباره بدون ردیف تکراری |
| retention checkpoint | GO مصنوعی | دو bundle کامل و policy-only مرز علمی معتبر. حذف دوره‌ای ۳۰۰k روی دیسک واقعی NOT_VERIFIED |
| guard منابع | CONDITIONAL_GO | چک سقف نقش‌ها در هر step، probe منابع محدود به cadence، wall تجمعی و ثبت retry. مدت عملیات blocking در workload علمی و رسید Shared child نامعلوم‌اند |
| جداسازی سناریو | CONDITIONAL_GO | آزمون interval، wrap و overlap، قرارداد seed جدا و hash‌های تاریخی تطبیق یافتند. حالت‌های اولیهٔ رزرو تازه هنوز مشاهده نشده‌اند |
| تمامیت Shared v2 | GO مصنوعی | hash فایل‌ها، cursor، ABI، donor، cache و rollback با حفظ لینک قبلی. برابری Shared SAC واقعی NOT_VERIFIED |
| آمادگی RQ‑2 | NO_GO | مجوز تازه صادر نشده و اجرای واقعی روی منبع یکپارچه تأیید نشده است |
| آمادگی H1 | NO_GO | شاهد پیوسته در برابر بازیابی Shared و هزینهٔ کامل لازم است. H1 علمی NOT_VERIFIED |

بودجهٔ قدیمی RQ‑2 و ناکامی اجرایی دست‌نخورده‌اند. ۳۰٬۰۰۰ تعامل، ۲۹٬۸۹۹ update، ۲۸۱ reset و ۵۶۶٫۴۹۲۲۷۱۹ ثانیه wall در رسید تأیید شد. سه shard فعال و یک shard یتیم هم‌هش حفظ شدند. صفر checkpoint منتشرشده یا کاملِ منتشرنشده و صفر ارزیابی وجود دارد. ۲۷۰٬۰۰۰ گام باقی‌ماندهٔ آن تسویه مجوز اجرای تازه نیست. [رسید حفظ شواهد](HISTORICAL_RQ2_PRESERVATION.json)

اختلاف ثبت‌شدهٔ Native میان ۸۶۹ صحنهٔ مشترک و ۲۸۱ صحنهٔ مشترک scout با دو Native، در رزرو پیشنهادی لحاظ شده است. طرح تازه ۳۰۰٬۰۰۰ گام جدید، یک محیط CPU و پنل توسعهٔ مشخص را درخواست می‌کند. سقف ذخیره‌سازی ۸ GiB و floor دیسک ۲۴ GiB پیشنهادی‌اند. معیارهای پاداش، دینامیک، شبکه و هایپرپارامترها و آستانهٔ غربال توسعه حفظ شدند. [طرح اجرای تازه](RQ2_RESTART_PROTOCOL_PROPOSAL.md) · [بودجهٔ ذخیره‌سازی](CHECKPOINT_RETENTION_AND_STORAGE_PLAN.md)

در قطع سخت که تسویه ثبت نشده باشد، اجرای مجدد تا تطبیق هزینه متوقف می‌شود. هیچ آموزش، تعامل شبیه‌ساز، ارزیابی علمی، API، یا دسترسی به دادهٔ sealed انجام نشد. آزمون‌های کوتاه runtime صرفاً در یک درخواست جداگانه پیشنهاد شده‌اند. هیچ commit، merge یا push انجام نشد. [یافته‌های باقیمانده](REMAINING_BLOCKERS.md) · [درخواست کوچک runtime](MINIMUM_RUNTIME_VERIFICATION_REQUEST.json)
