# Scientific baseline qualification

The runnable experiment today is Native H10, seed 1, CPU SB3 SAC and a 128-step smoke horizon with independently seeded development rollout. The research question of reduction in compute at matched quality is open. Outcomes from CARD++ are contextual, including underlying task and method choices and parity receipts. No long-horizon learning evidence is qualified for this CARD-X commit.

## تفصیل مستند در گزارش مبنا

### ۱. خلاصهٔ اجرایی

**CARD-X یک مبنای اجرایی Native برای CrowdNav H10 دارد. مبنای علمی مبتنی بر آموزش بلندمدت هنوز احراز نشده است.** در اجرای مستقل این ممیزی، CLI روی CPU از گام ۶۴ تا ۱۲۸ ادامه یافت و ۲۸ به‌روزرسانی SAC انجام داد. هر ۱۲۸ گذار فعال بازیابی شد. تنها اپیزود اعتبارسنجی در ۱۹۷ گام با اتمام زمان پایان یافت. این آزمایش برای سنجش کیفیت ناوبری، نرخ برخورد جمعیت یا کاهش هزینه نمونهٔ کافی ندارد. ۷ آزمون در ۱۴٫۱۳ ثانیه قبول شدند. طراحی معماری پژوهشی **GO** و شروع پیاده‌سازی یکپارچهٔ آن **CONDITIONAL GO** است. مبنای علمی فعلاً **NO-GO** است. [اجرای CLI](evidence/cli_smoke.json) · [آزمون‌ها](evidence/tests/short-path.log)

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

### ۲۸. گام‌های بعدی پژوهش

۱. پیش از مقایسه، benchmark Native H10 را با تعریف تقدم timeout/برخورد، budget ثابت، چند seed آموزشی و سناریوهای توسعه با رزرو ثبت‌شده تثبیت کنید. منحنی یادگیری، CPU-second، هزینهٔ save و eval، پوشش سناریو و عدم‌قطعیت را گزارش کنید.

۲. آزمایش بازیابی در وقفهٔ کنترل‌شده و طول مسیرهای رایج Windows را اضافه کنید. حکم cross-machine و سازگاری changed-reward به شاهد مستقل نیاز دارند.

۳. در پژوهش relabeling، ابتدا چند تابع قابل محاسبهٔ offline و testهای توافق online/offline تعیین کنید. قید اطلاعاتی state و کیفیت پوشش دادهٔ off-policy را پیش از اجرای چندنامزدی ثابت کنید.

۴. پیش از ادعای برتری علمی، Native بازآموزی‌شده و کنترل‌های بودجه‌ای را با سناریو و seed جفت، سنجه‌های مستقل و بازه‌های عدم‌قطعیت مقایسه کنید. سابقهٔ CARD++ برای فرضیه و تنظیم pilot قابل استفاده است و وزن‌ها یا نرخ موفقیت تاریخی مستقیماً شاهد عملکرد CARD-X نیستند. [مبنای علمی](SCIENTIFIC_BASELINE.md) · [پرسش‌های باز](OPEN_RESEARCH_QUESTIONS.md)
