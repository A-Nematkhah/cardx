# Safety measurements and controls

Active thresholds: speed norm 1 m/s, goal radius 0.3 m, simulator pre-step collision for c<0, post-step overlap for c<0, discomfort for c<0.25 m, timeout gate at pre-step 49 s. All are implementation-level controls/definitions. No current performance-acceptance threshold or risk bound appears in CLI. A past result, a metric and a shield should be treated as different evidence.

## تفصیل مستند در گزارش مبنا

### ۱۷. ایمنی و معنای سنجه‌ها

برخورد simulator از هم‌پوشانی دیسک‌ها پیش از حرکت به دست می‌آید. `geometric_overlap_steps` و `minimum_clearance_m` فاصله را بعد از گام می‌سنجند. آزمون برخورد پیوسته درون گام وجود ندارد و تقدم timeout می‌تواند برخورد همان لحظه را بپوشاند. موفقیت یعنی `ReachGoal`، پیشرفت نرمال `(d0−df)/max(d0,1e−9)`، و راندمان مسیر در اپیزود موفق `d0/sum(||Δp||)` است. زمان ناوبری تنها برای موفقیت، و زمان ناراحتی از تعداد گام‌های clearance کمتر از ۰٫۲۵ ضرب‌در dt به دست می‌آید. CLI نرخ موفقیت و برخورد را با میانگین indicator گزارش می‌کند. مسیر reward، سنجهٔ ارزیابی، شرط آماری و محدودکنندهٔ عمل نقش‌های جدا دارند. تنها قید فعال فرمان، حد سرعت سینماتیکی است. shield، قید آماری برخورد، حداقل نرخ موفقیت و تضمین ایمنی در CLI پیاده نشده‌اند. [safety.py:3–10](source/src/cardx/safety.py#L3) · [evaluation.py:21–55](source/src/cardx/evaluation.py#L21) · [تعریف سنجه‌ها](METRIC_DEFINITIONS.csv)
