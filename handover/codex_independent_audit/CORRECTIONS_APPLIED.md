# اصلاحات اعمال‌شده در نسخهٔ ایزوله

| اصلاح | محل | شاهد قبل و بعد |
|---|---|---|
| الزام نشان رسمی AUTHORIZED پیش از side effect و ساخت هویت زیر deterministic_cpu | isolated/scripts/run_rq2_300k_scout.py | آزمون قبلاً preflight را بدون مجوز می‌دید و runtime مقدار ۸ داشت. پس از اصلاح، بدون مجوز به preflight نمی‌رسد و snapshot هویت با ۱ ترد قطعی گرفته می‌شود |
| اعتبارسنجی و پیوند manifest نسخهٔ ۲ Shared | isolated/src/cardx/experience/checkpoint_ext.py و recording.py | جابه‌جایی کامل marker/sidecar قبلاً قابل قبول بود. آزمون تازه آن و تغییر payload را رد می‌کند، لینک قبلی را حفظ و پس از بازیابی بستهٔ صحیح link را یک بار promote می‌کند |
| ثبات مالکیت دادهٔ بانک و هویت دادهٔ from_arrays برای رخدادهای مؤثر | isolated/src/cardx/experience/bank.py | تغییر owner خارجی قبلاً array را عوض می‌کرد و تغییر native_collision همان digest را داشت. نسخهٔ ایزوله storage مبتنی بر bytes و digest شامل ستون‌های factual مکمل دارد |
| retry محدود Windows پس از WinError 5/32/33 در جایگزینی atomic | isolated/src/cardx/files.py | failure مصنوعی در نسخهٔ آغاز، با retry رفع شد. خطای پایدار دوباره صعود می‌کند و manifest قدیمی حفظ می‌شود. مسیر retry موازی Cursor ثبت شده است |

diff بسته به نسخهٔ آغاز ممیزی است و نباید یک‌جا روی runner پسا‌توقف اعمال شود. قرارداد ABS فایل‌ها، هویت قدیمی بانک‌های synthetic، marker v1 در مسیر Shared قدیمی و تفاوت نویسندهٔ موازی از موارد بررسی ادغام هستند. تغییرات بانک آرشیوی هویت ثبت‌شدهٔ digest manifest را حفظ می‌کنند. ثابت‌های پاداش، دینامیک، hyperparameterهای SAC و فایل نتیجهٔ تاریخی دست‌نخورده‌اند.
