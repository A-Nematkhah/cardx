# Checkpoint state and continuation modes

Modes: model-only inference via SB3 is available, approximate continued training can be built with SB3 APIs, and CARD-X implements same-reward exact continuation under verified conditions. A mid-episode boundary works through deterministic prefix replay. CUDA and changed-reward restore are excluded by the current contract. Loss of the linked cursor, incompatible hashes, pickle trust, corrupted archives and Windows path limit are separate failure modes.

## تفصیل مستند در گزارش مبنا

### ۱۵. ادامه از checkpoint

| بخش | داده و کاربرد |
|---|---|
| `model.zip` | پارامتر actor، Q و Q هدف، optimizer actor و critic، log-α و optimizer دما، شمارنده‌ها و آخرین مشاهدهٔ SB3 |
| `replay.pkl.gz` | pickle فشرده‌شدهٔ replay همراه cursor، اندازه و داده‌های حالت |
| `state.pkl` | Python/NumPy/Torch CPU RNG، RNG محیط‌ها و فضاها، آخرین monitor/vector، seed و case، prefix فرمان و اثرانگشت simulator |
| `checkpoint.json` و `checkpoint_link.json` | schema، identity، افق و شمارنده‌ها، هش سه فایل و اتصال به cursor آرشیو |

در restore مدل و buffer بار می‌شوند. محیط از همان case reset می‌شود، فرمان‌های جاری تا مرز از نو اعمال می‌شوند و مشاهدهٔ آخر و digest کنترل می‌شوند. وضعیت کامل C++ جداگانه ذخیره نشده است. سپس RNG بازیابی می‌شود. RNG CUDA ذخیره نمی‌شود. اجرای پایه تک‌محیطی، تک‌گامی، CPU، بدون action noise یا gSDE یا VecNormalize است. `model.zip` به‌تنهایی برای inference سازگار قابل بارگذاری است. اجراهای هم‌پیکربندی و هم‌پاداش قابلیت ادامهٔ دقیق در مرز آزموده‌شده دارند. سناریوی تست ۴۵ گام، قطع در گام ۱۴ وسط اپیزود، ۶ گام superseded، و بازگشت برابری مدل، entropy، replay، RNG، مشاهده و fingerprint را بررسی می‌کند. ادامه تحت پاداش تغییرکرده از مسیر CLI رد می‌شود. خواندن pickle تنها برای artifact با منشأ مورد اعتماد است. [checkpoint.py:68–107، 138–279](source/src/cardx/checkpoint.py#L68) · [آزمون تداوم](source/tests/test_transition_archive.py#L75)
