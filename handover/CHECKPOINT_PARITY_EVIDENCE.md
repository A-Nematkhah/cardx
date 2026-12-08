# Checkpoint and learner parity evidence

The 45-step same-environment parity test uses seed 6,200,000, small replay (128), batch 8, learning starts at 4 and episodes bounded at 9. It compares fingerprints per step and float32 replay rewards after offline relabeling. At step 14 it publishes a mid-episode checkpoint and records six uncommitted extra rows before restoring. The historical reference harness used seed 33 for its custom learner comparison. The actual CLI smoke independently uses built-in SAC defaults, steps 64 and 128, and a fresh validation process.

## تفصیل مستند در گزارش مبنا

### ۱۵. ادامه از checkpoint

| بخش | داده و کاربرد |
|---|---|
| `model.zip` | پارامتر actor، Q و Q هدف، optimizer actor و critic، log-α و optimizer دما، شمارنده‌ها و آخرین مشاهدهٔ SB3 |
| `replay.pkl.gz` | pickle فشرده‌شدهٔ replay همراه cursor، اندازه و داده‌های حالت |
| `state.pkl` | Python/NumPy/Torch CPU RNG، RNG محیط‌ها و فضاها، آخرین monitor/vector، seed و case، prefix فرمان و اثرانگشت simulator |
| `checkpoint.json` و `checkpoint_link.json` | schema، identity، افق و شمارنده‌ها، هش سه فایل و اتصال به cursor آرشیو |

در restore مدل و buffer بار می‌شوند. محیط از همان case reset می‌شود، فرمان‌های جاری تا مرز از نو اعمال می‌شوند و مشاهدهٔ آخر و digest کنترل می‌شوند. وضعیت کامل C++ جداگانه ذخیره نشده است. سپس RNG بازیابی می‌شود. RNG CUDA ذخیره نمی‌شود. اجرای پایه تک‌محیطی، تک‌گامی، CPU، بدون action noise یا gSDE یا VecNormalize است. `model.zip` به‌تنهایی برای inference سازگار قابل بارگذاری است. اجراهای هم‌پیکربندی و هم‌پاداش قابلیت ادامهٔ دقیق در مرز آزموده‌شده دارند. سناریوی تست ۴۵ گام، قطع در گام ۱۴ وسط اپیزود، ۶ گام superseded، و بازگشت برابری مدل، entropy، replay، RNG، مشاهده و fingerprint را بررسی می‌کند. ادامه تحت پاداش تغییرکرده از مسیر CLI رد می‌شود. خواندن pickle تنها برای artifact با منشأ مورد اعتماد است. [checkpoint.py:68–107، 138–279](source/src/cardx/checkpoint.py#L68) · [آزمون تداوم](source/tests/test_transition_archive.py#L75)

### ۲۰. آزمون‌ها و شواهد

| مشاهده | نتیجه و حدود |
|---|---|
| pytest تاریخی نصب تمیز | ۷ قبول در ۱۲٫۰۶۸ ثانیه، صفر failure/error/skip. JUnit حفظ شده است |
| pytest این ممیزی، temp بلند | ۵ قبول و ۲ شکست با WinError 3 هنگام ساخت مسیر staging |
| pytest این ممیزی، مسیر کوتاه | ۷ قبول در ۱۴٫۱۳ ثانیه، صفر شکست/skip و ۲ هشدار تبدیل Box به float32 |
| CLI امروز با محیط نصب‌شده | ۱۲۸ گام فعال، ۲۸ update، ارزیابی ۱۹۷ گام با timeout. digest آغاز و نتیجه با سابقه یکسان |
| تطبیق تاریخی با CARD++ | چهار مسیر train/val (دو Native و دو عددی)، ۴۵ snapshot learner عددی و دو case اعتبارسنجی |
| تطبیق فعلی منبع | هش مقصد و blobهای مرجع، AST Native، step/reset/ORCA. این مقایسه به کد pinned تکیه دارد |
| بازاجرای فعلی probe در CARD-X | هش هر چهار مسیر و digest مجموعهٔ ۴۵ وضعیت با رسید تاریخی برابر بود. دو case توسعه اجرا شد. رسید قدیمی فقط برابری آن دو case را ثبت کرده و ردیف‌های آن‌ها را نگه نداشته است. [خروجی probe](evidence/current_parity_probe.json) |
| بررسی فایل‌های checkpoint | هش سه payload در هر یک از چهار checkpoint تاریخی و تازه با manifest سازگار بود. [رسید](evidence/checkpoint_file_integrity.json) |

آزمون‌های واحد رزرو و finite، و آزمون‌های یکپارچهٔ CLI داخلی، منشعب‌شدن آرشیو، فساد shard، reward relabeling و parity ادامه، موارد شمارش‌شده‌اند. `tests/reference_parity.py` ابزار اجرای اختیاری خارج از جمع‌آوری pytest است. پوشش خط اندازه‌گیری نشد. تست دارایی‌های فیزیکی دنیای واقعی، GPU، crash سخت، عبور کامل از یک میلیون گام، دوام در layoutهای دیگر و تضمین عدم تداخل پنل نهایی خارج از شواهد موجودند. [ثبت آزمون‌ها](TEST_REPORT.md) · [نقشهٔ تست](TEST_COVERAGE_MAP.csv) · [شواهد](VERIFICATION_EVIDENCE_REGISTER.csv)
