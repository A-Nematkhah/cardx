# Transition recorder specification

The archive manifest records software/reward/scenario identity, ordered shards and active flags. Read verifies hash+schema and consecutive steps. On interruption, resumption verifies active bytes and deactivates the tail beyond the committed cursor. Compression is in-memory before atomic file replacement. A run can retain inactive attempts and orphan files. The archive contains numeric data only and rejects pickled arrays.

## تفصیل مستند در گزارش مبنا

### ۱۳. ثبت انتقال

`TrainingObserver` پس از گام واقعی، پیش از auto-reset، `pre_obs` و `next_obs`، فرمان و سرعت اجراشده، reward بومی و reward یادگیرنده، پرچم‌ها، case، seed و clearance را ثبت می‌کند. `training_step` یک‌مبنا، `episode_step` صفرمبنا و `episode_id` شمارهٔ نخستین گام اپیزود است. فرمت v1 در هر سطر ۱۰۱۴ بایت قبل از فشرده‌سازی دارد. در flush، `np.savez_compressed`، هش فایل و زنجیرهٔ parent با مانیفست اتمی منتشر می‌شوند. قفل یک‌نویسنده، و در resume کنترل cursor و هش شاخهٔ فعال برقرار است. تلاش‌های پس از مرز checkpoint غیرفعال و روی دیسک نگه داشته می‌شوند. سیاست پاک‌سازی خودکار وجود ندارد. [recording.py:7–60](source/src/cardx/recording.py#L7) · [transitions.py:19–207](source/src/cardx/transitions.py#L19) · [نمونهٔ واقعی](SAMPLE_TRANSITIONS.jsonl)
