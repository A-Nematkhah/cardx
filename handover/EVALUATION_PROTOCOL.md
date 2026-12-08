# Independent development evaluation protocol

Run from the installed source with cardx validate --out <trusted-run>. Configures case reservation in run.json. One episode per requested case, fresh from the training simulator. Report per-case return and metrics and mean success/collision, with no uncertainty interval from CLI. Evaluation of the report's smoke checkpoint was repeated from the existing wheel and matched the recorded historical validation outcome and initial hashes.

## تفصیل مستند در گزارش مبنا

### ۱۶. روش ارزیابی

`cardx.cli validate --out <run>` checkpoint متصل را باز می‌کند و از محیط تازهٔ `val` با reward بومی، `predict(deterministic=True)` و بذر جدا استفاده می‌کند. برای محاسبهٔ خطر، wrapper موقتاً فاز step را به `train` می‌برد تا circle Native برقرار بماند. reset همچنان در `val` است. RNGهای سراسری و mode شبکه بازیابی می‌شوند. fingerprint محیط آموزشی پیش و پس مقایسه می‌شود. مسیر evaluator هیچ فراخوانی train یا optimizer ندارد. اندازهٔ دستهٔ smoke برابر ۱ است و برای مجموعهٔ مستقل ارزیابی تحقیقاتی شمار کافی ندارد.

بذر مؤثر `offset_phase+case+seed` و offsetهای train/val/test به‌ترتیب ۲۰۰۰، صفر و ۱۰۰۰ هستند. اندازهٔ رزرو val صد و test پانصد است. برای smoke، بازهٔ محافظه‌کار train برابر ۲۰۰۱…۲۱۲۹ و val برابر ۹۸۰۰۱۷ است. preflight هم‌پوشانی بین نقش‌ها و wrap را رد می‌کند. امضای observation و حالت فیزیکی در eval ثبت می‌شود. `check_isolation` به‌صورت اختیاری هم‌پوشانی هش‌ها را نیز چک می‌کند و `Config` تنها رزرو seed را عبور می‌دهد. نقش‌های development/calibration/final در API نام‌گذاری شده‌اند و پنل اجرایی یا قبول نتیجه با آن‌ها در CLI تعریف نشده است. [config.py:19–33](source/src/cardx/config.py#L19) · [evaluation.py:7–61](source/src/cardx/evaluation.py#L7) · [ثبت پارتیشن](SCENARIO_PARTITION_REGISTER.csv)

### ۱۷. ایمنی و معنای سنجه‌ها

برخورد simulator از هم‌پوشانی دیسک‌ها پیش از حرکت به دست می‌آید. `geometric_overlap_steps` و `minimum_clearance_m` فاصله را بعد از گام می‌سنجند. آزمون برخورد پیوسته درون گام وجود ندارد و تقدم timeout می‌تواند برخورد همان لحظه را بپوشاند. موفقیت یعنی `ReachGoal`، پیشرفت نرمال `(d0−df)/max(d0,1e−9)`، و راندمان مسیر در اپیزود موفق `d0/sum(||Δp||)` است. زمان ناوبری تنها برای موفقیت، و زمان ناراحتی از تعداد گام‌های clearance کمتر از ۰٫۲۵ ضرب‌در dt به دست می‌آید. CLI نرخ موفقیت و برخورد را با میانگین indicator گزارش می‌کند. مسیر reward، سنجهٔ ارزیابی، شرط آماری و محدودکنندهٔ عمل نقش‌های جدا دارند. تنها قید فعال فرمان، حد سرعت سینماتیکی است. shield، قید آماری برخورد، حداقل نرخ موفقیت و تضمین ایمنی در CLI پیاده نشده‌اند. [safety.py:3–10](source/src/cardx/safety.py#L3) · [evaluation.py:21–55](source/src/cardx/evaluation.py#L21) · [تعریف سنجه‌ها](METRIC_DEFINITIONS.csv)
