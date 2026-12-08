# Known limitations

Scope: one host, one H10 Native smoke and a 45-step small-model continuation test. Current work did not rerun the original CARD++ training experiments. No final evaluation panel contents, LLM API, expensive training, remote push or production source change occurred.

## تفصیل مستند در گزارش مبنا

### ۲۵. محدودیت‌های علمی و مهندسی

کاهش مشاهده‌پذیری مصنوعی به دلیل دسترسی بلوک مشاهده به همهٔ افراد، فقدان واکنش مستقیم ORCA به ربات، نمونه‌برداری گسسته از برخورد، lag پاداش پیشرفت و تغییر عابر بعد از مشاهدهٔ داخلی بر ادعای انتقال علمی اثر می‌گذارند. هش هویت checkpoint نسخه و digest باینری RVO2 را دارد و build دقیق Torch/CPU و همهٔ DLLها را قفل نمی‌کند. manifest آرشیو در هر flush دوباره نوشته می‌شود و پایگاه دادهٔ مشترک نیست. `--resume` بعد از توقف عمدی میان checkpointها می‌تواند در یک مرز موقت ذخیره کند. crash یا قطع در فاصلهٔ rename checkpoint تا انتشار link ممکن است checkpoint بدون لینک و conflict نام ایجاد کند. چنین خرابی و بازیابی آن در شواهد تست نشده است. مسیر بلند Windows یک محدودیت بازتولیدشده است. [checkpoint.py:174–220](source/src/cardx/checkpoint.py#L174) · [recording.py:38–60](source/src/cardx/recording.py#L38)
