# تطبیق سه نسخهٔ منبع

| مسیر | خط پایه و اصلاح ایزوله | تغییر Cursor پس از توقف | تصمیم ادغام |
|---|---|---|---|
| scripts/run_rq2_300k_scout.py | هویت مؤثر و مقایسهٔ کامل. gate ایزوله صرفاً وضعیت متنی را می‌دید | ساخت هویت در deterministic_cpu، بازیابی ۱۰k و ارزیابی ۵۰k. بررسی resume فقط hash پاداش را ثابت می‌کرد | تنظیمات واقعی و ۱۰k حفظ شد، مقایسهٔ کامل بازگشت، gate به فایل مجوز با SHA پین‌شده در canonical ارتقا یافت. journal مستقل و retention جایگزین progress شکننده شدند |
| src/cardx/files.py | replace تک‌مرحله‌ای، سپس retry محدود سه خطای Windows در ایزوله | retry وسیع‌تر همهٔ PermissionError با ۱۲ تلاش | یک primitive برای replace/rename. شش تلاش (پنج مکث، مجموع اسمی ۱٫۵۵ ثانیه)، سه WinError و ثبت هزینه. خطای پایدار staging را به‌عنوان شاهد نگه می‌دارد |
| recording.py و experience/checkpoint_ext.py | marker نسخهٔ ۱، سپس manifest v2 و پیوند sidecar، cursor و donor | در زمان تطبیق با baseline ممیزی برابر بودند | v2 ادغام و rollback قابل‌تکرار برای بستهٔ Shared بدون marker اضافه شد. bundle خراب و marker ناسازگار fail-closed هستند |
| experience/bank.py | نمای readonly قابل تغییر به‌واسطهٔ مالک خارجی و digest ناقص from_arrays، سپس مالکیت bytes و hash فکت‌ها | قبل از شروع با baseline ممیزی برابر بود | اصلاح ایزوله پس از تطبیق هش انتخاب شد. هویت مبتنی بر manifest بانک تاریخی تغییر نکرد |
| checkpoint.py، run.py، resources.py، scenarios.py، transitions.py | امکانات مشترک baseline برای سوابق و runnerهای مجاز قبلی | تغییرات علمی موجود در worktree حفظ شدند | opt-in مختص scout برای هویت سناریو، حالت RNG و سقف‌های منابع، و بازیابی receipt. روش SAC، رخدادها و پاداش منجمد تغییر نکردند |

نسخهٔ واقعی Cursor در before ذخیره شده است. نسخهٔ ایزوله و baseline اصلی در بستهٔ ممیزی قبلی مرجع‌اند. SOURCE_CHANGE_MANIFEST.json برای هر فایل قبل/بعد، و در پنج فایل اصلی هویت‌های ممیزی را ثبت می‌کند. تغییرات tracked و untracked قبلی باقی مانده‌اند.
