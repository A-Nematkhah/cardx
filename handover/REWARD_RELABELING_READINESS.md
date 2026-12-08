# Reward relabeling readiness

Per-transition input parity is already verified for the test program. This authorizes research on alternative scoring of factual trajectories. A shared learner buffer would need an API for separating immutable transition IDs from reward versions, consistent timeout treatment, behavior-policy attribution, distribution coverage diagnostics and controlled replay ratios. Starting from a critic trained on another reward changes the value target. Shared transitions alone cannot estimate reactions to commands never executed.

## تفصیل مستند در گزارش مبنا

### ۱۴. آمادگی برای reward relabeling

`relabel_shards` اکنون پاداش جایگزین را از `pre_obs, action, next_obs` برای shard فعال محاسبه می‌کند. CLI تعداد اختلاف float32 با `sac_reward` را چاپ می‌کند. خروجی روی buffer یادگیرنده، rolloutها یا قیمت تخمینی اعمال نمی‌شود. محدودکنندهٔ AST یک تابع عددی کوچک با اندیس‌های literal و عملیات مشخص را می‌پذیرد. تمام خروجی‌های total و component باید متناهی باشند. اجرای آنلاین مقدار جزء را بررسی می‌کند اما آن را ذخیره نمی‌کند. [reward.py:9–217](source/src/cardx/reward.py#L9) · [transitions.py:209–235](source/src/cardx/transitions.py#L209)

مشاهدهٔ دو سوی گذار، فرمان، clearance و پرچم‌ها برای خانواده‌هایی از هزینه‌های محلی کافی‌اند. اهداف و شناسهٔ پایدار عابران، ترتیب RNG، حالت ORCA، حالت کامل simulator، مقدار `P` Native، اجزای reward و احتمال فرمان سیاست رفتار در تک‌سطر وجود ندارند. Native کل اپیزود را می‌توان از reward ثبت‌شده خواند. بازحساب دقیق Native از تک‌سطر مستقل، به‌ویژه در مرز هندسی و پس از خطر، قابل اتکا نیست. برای اشتراک replay در آینده به provenance سیاست، قرارداد ثابت dynamics و terminal، نسخهٔ reward، آزمون پوشش و کنترل نرخ sampling نیاز است. دادهٔ رفتار تاریخی از پیامد فرمانی که اجرا نشده است اطلاع نمی‌دهد. [observation.py:69–127](source/src/cardx/observation.py#L69) · [TRANSITION_SCHEMA.json](TRANSITION_SCHEMA.json) · [آمادگی relabeling](REWARD_RELABELING_READINESS.md)
