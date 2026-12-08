# Readiness for future architecture

Engineering difficulty and scientific risks are recorded per capability in CAPABILITY_MATRIX.csv. The current evidence supports designing interfaces and collecting benchmark requirements. Integration decisions depend on the Native qualification and experimental design gates in the final chapter.

## تفصیل مستند در گزارش مبنا

### ۲۳. قابلیت‌های فعلی

بسته شامل simulator Native H10، SAC، Replay Buffer، runner CPU، کامپایلر numeric reward و خواندن دوبارهٔ داده، recorder، checkpoint، evaluator توسعه، رزرو بذر و رسید هزینه است. Replay، recorder و checkpoint برای نمونهٔ تک‌محیطی همان پاداش تست شده‌اند. نسخهٔ پاداش در identity ثبت می‌شود و مسیر CRN گسترده، اجرای GPU و پنل نهایی واجد شواهد این ممیزی نیستند. [ماتریس قابلیت](CAPABILITY_MATRIX.csv)

### ۲۴. قابلیت‌های غایب

تابع عددی و جزءهای اختیاری مبنایی محدود برای modular reward هستند. حافظهٔ اجزا، تولید و بررسی معنایی LLM، حذف موارد تکراری بر پایهٔ رفتار، shared replay یادگیرنده، سیاست‌های موازی، انتقال actor/critic بین rewardها، تخصیص fidelity و seed، پیش‌بینی منحنی، تخمین عدم‌قطعیت، گزینش ایمن نامزد، refinement بر مبنای شکست، بهینه‌سازی بیزی و کشف انتهابه‌انتها مسیر اجرایی ندارند. LaRes، ORSO، EvoNav، MLREF و SD-KRE اجزای فعال این معماری نیستند. برچسب EvoNav در config بیانگر خاستگاه پارامتر محیط است. [نقاط اتصال](FUTURE_ARCHITECTURE_READINESS.md)

### ۲۶. نقاط اتصال آینده

برای طراحی، `reward.py` مرز تابع پاداش، `transitions.py` مرز دادهٔ factual، `evaluation.py` مرز معیار و `run.py` محل قرارداد بودجه است. طراحی shared replay باید سیاست جمع‌کننده، بازپخش و یکسانی transition kernel و semantics پایان را مشخص کند. انتقال وزن باید به‌طور جداگانه از انتقال optimizer و Q تحت reward جدید آزموده شود. انتخاب ایمن نامزد مستلزم طرح آماری، نسخهٔ صریح scenario و کنترل دسترسی به بخش نهایی است. در این ممیزی نقطهٔ اتصال‌ها مستند شدند. [نقشهٔ روش](METHOD_TO_CODE_MAP.csv) · [ماتریس آمادگی](CAPABILITY_MATRIX.csv)
