# دفتر تصمیم‌های CARD-X

## P00-01 — مبنای مهندسی آفلاین | GO

دامنهٔ حکم، Vanilla v0.2 با Mock، H10، SB3 SAC و CPU، دو نامزد و توسعهٔ محدود است. هویت runtime اجرای رسمی مطابق نصب فعلی است. هر ۲۳ تست قبول شدند. اجرای کامل رسمی، اثبات بازخورد دقیق و بازپخش آفلاین پاداش در ممیزی خواندنی بررسی شدند. تکرار smoke با همان پروتکل در مقایسه با استفاده از شواهد هم‌هویت هزینهٔ اضافی داشت. ریسک خارج از حکم شامل restore بین ماشین‌ها و شکست در میانهٔ انتشار checkpoint است. [گزارش پذیرش](../../handover/phase_00/PHASE_00_REPORT_FA.md)

## P00-02 — LLM واقعی | NOT_VERIFIED

سازگاری client با response fixture، timeout و جلوگیری از ارسال مجدد مبهم تأیید شد. آزمون واقعی به authorization و سقف صریح نیاز دارد. در این مرز، بررسی offline مسیرِ منتخب بود و API مصرف نشد. ریسک باقیمانده شامل متادیتای توکن، رفتار مدل، دسترسی و هزینه است. [مسیر LLM](../../src/cardx/llm.py)

## P00-03 — هزینه و وقفه | CONDITIONAL GO

برای smoke، جمع رسیدها و گام‌های آرشیو سازگارند. توقف کنترل‌شده و بازسازی هم‌پاداش دقیق تأیید شد. آغاز benchmark مرحلهٔ بعد به شمارش تلاش ناقص، اندازه‌گیری RSS و I/O و آزمون hard-crash وابسته است. تغییر checkpoint یا حذف فایل‌های قدیمی در این بررسی برای حفظ قابلیت بازیابی انجام نشد. [ثبت اندازه‌گیری](RESOURCE_LEDGER.jsonl) · [گزارش فنی](../../handover/phase_00/TECHNICAL_VERIFICATION.md)

## P00-04 — مبنای علمی | NO-GO

Smoke ابزار را راستی‌آزمایی کرده است. هیچ سیاست موفقی در چهار اپیزود توسعهٔ دو پاداش دیده نشد. اندازهٔ نمونه هیچ فرضیهٔ ایمنی، بازده هزینه یا کیفیت را تأیید نمی‌کند. کنترل Native در افق و seedهای همسان ضروری است. در این مرحله آستانهٔ قبولی توسعه معادل قید آماری یا ایمنی فعال قرار داده نشد. [طرح جامع، بخش ارزیابی و تصمیم](MASTER_IMPLEMENTATION_PLAN.md)

## P00-05 — مرز فاز | WAITING_FOR_USER_APPROVAL

فاز صفر برای بازبینی تحویل شد. Phase 1 تنها درخواست بعدی است و اجرای آن به مجوز کاربر نیاز دارد. دامنهٔ پیشنهادی، طراحی و پیاده‌سازی زیرساخت مقایسه و آزمون‌های محدود CPU است. Git refs موجود حفظ شده‌اند و بستهٔ content-addressed نقش snapshot را دارد. [دستور بعدی](NEXT_ACTION.md)

## Permanent upstream research library

Use `D:\Thesis\Implementation\cardx_upstream\REPOSITORY_INDEX.csv` to resolve paper identity, source evidence, the reviewed path and
the local commit before citing or adapting code. See the [upstream research
register](UPSTREAM_RESEARCH_REGISTER.md) for phase-specific pointers. The source
audit still needs the actual paths, effective settings, license scope and
deviations for the component being evaluated.


## P01-01 — زیرساخت مهندسی CPU | GO_BOUNDED_CPU_CONTRACT

تطبیق Native و Vanilla، آزمون‌های بودجه و قطع فرایند و parity مسیر فقط‌سیاست در محدودهٔ مصوب تأیید شدند. مدل‌های بلندمدت و قابلیت تحمل خرابی سخت‌افزار خارج از شاهدند. تکیه بر سوابق Phase 0، اجرای دوبارهٔ smoke را حذف کرد. [شواهد](../../handover/phase_01/PHASE_01_VERIFICATION.json)

## P01-02 — آمادگی علمی و LLM | NO-GO / NOT_VERIFIED

Phase 1 رفتار علمی و قرارداد ثبت را ثابت کرد. نتیجهٔ یادگیری Native در افق اصلی، ایمنی آماری یا مزیت هزینه اخذ نشده است. اتصال زندهٔ ارائه‌دهنده همچنان بررسی نشده است.

## P01-03 — مرز پذیرش | WAITING_FOR_USER_APPROVAL

Phase 2 آغاز نشده است. دامنه و سقف Native پیشنهادی، قبل از هر مصرف، به تأیید کاربر نیاز دارد. [بودجهٔ پیشنهادی](../../handover/phase_01/PHASE_02_PROPOSAL.md)
