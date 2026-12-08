# Test report and evidence boundaries

Commands: from the root, run `.venv-clean/Scripts/python.exe -I -B -m pytest -vv -p no:cacheprovider --basetemp .t/audit-p tests` for the installed package, or explicitly insert the packaged src/ into sys.path before pytest.main to reproduce the checkout run. The verified short-path invocation used the latter. Temp and TMP were set to the repo's short .t/ directory. Initial failure was preserved in current.log plus JUnit. The historical tests have original timings with host and path identifiers removed.

## تفصیل مستند در گزارش مبنا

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
