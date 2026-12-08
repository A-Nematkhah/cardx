# Learner replay buffer specification

Storage is in-memory NumPy until a checkpoint. Default writes replace the oldest row at capacity. Replay restore is through load_replay_buffer from trusted gzip pickle. Recorder NPZ storage is an independent representation. At save time the serialized buffer covers the allocated arrays. Compression can be very high while arrays are mostly zero. The effective TD mask is dones×(1−timeouts).

## تفصیل مستند در گزارش مبنا

### ۱۲. Replay Buffer یادگیرنده

`ReplayBuffer` حلقوی SB3 مشاهده و successor با شکل `(1000000,1,116)`، فرمان مقیاس‌شده `(1000000,1,2)` و سه ستون reward، done و timeout را به‌صورت float32 ذخیره می‌کند. با Box متقارن، مقیاس فرمان همان بازهٔ ورودی است. سرعت فیزیکی پس از برش داخل buffer ذخیره نمی‌شود. نمونه‌گیری تا `pos` یا از کل ظرفیت پرشده با جایگذاری است. داده‌ها شناسهٔ اپیزود یا بذر ندارند. `timeouts` ماسک done را برای یادگیری اصلاح می‌کند. دو آرایهٔ مشاهده از یکدیگر جدا هستند. ظرفیت کامل ۹۴۸٬۰۰۰٬۰۰۰ بایت آرایه، نزدیک ۹۰۴ MiB، دارد. اندازهٔ آرایه با RSS فرایند و اندازهٔ فشردهٔ ذخیره برابر نیست. [مشاهدهٔ runtime](evidence/runtime_config.json) · [SB3 نصب‌شده](evidence/framework_index.json)
