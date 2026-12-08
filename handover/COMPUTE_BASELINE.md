# Compute baseline

CPU time divided by wall time is mean logical cores busy for the measured process. Host utilization was not sampled. For the first/second invocations, the averages are approximately 0.91 and 0.96 cores. The difference between full eval and rollout includes restore and other work. The probe did not perform a warm steady-state training benchmark. Use the raw receipts and resource table for uncertainty and unit definitions.

## تفصیل مستند در گزارش مبنا

### ۱۸. حسابداری منابع

به هر train یا validate موفق یک رسید شامل `perf_counter`، زمان CPU process، شمار گام و برای train اختلاف `_n_updates` تعلق می‌گیرد. این شمارنده یک iteration الگوریتم است و سه فراخوانی optimizer (دما، منتقد، actor) آن را تشکیل می‌دهند. validation علاوه بر زمان کل، زمان rollout را می‌دهد. زمان launch Python از رسید درون فرایند بیرون است. هر فراخوانی یک رسید جدا دارد. بازسازی episode prefix در شمار رسمی train وارد نمی‌شود اما زمان آن در رسید هست. رسید شامل peak RSS، GPU utilization، قیمت، انرژی یا شکست‌های بدون receipt نیست. [run.py:53–61، 119–156](source/src/cardx/run.py#L53)

### ۲۱. هزینهٔ محاسباتی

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
