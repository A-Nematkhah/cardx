# One-step state and boundary contract

Native order is action conversion → human commands → pre-integration reward and flag → Euler position/velocity update → increment counters → internal observation → possible goal change, or respawn → flat observation and Gymnasium outcome. Case reset creates a new human list and potential, with early bound nominally 200 steps and native timeout at step 197. A terminal transition still includes an executed action. The archive observes this transition before the auto-reset. The native timing means a post-step overlap can be recorded on a row with sim_collision=false.

## تفصیل مستند در گزارش مبنا

### ۹. قرارداد مشاهده، فرمان و گذار

مشاهدهٔ `float32[116]` دارای لبه‌های نامحدود است. مختصات و سرعت بر اساس محورهای جهانی‌اند. مشاهده نرمال‌سازی، ماسک جداگانه، تاریخچه، پیش‌بینی یا شناسهٔ عابر ندارد.

| اندیس | محتوا و واحد |
|---|---|
| ۰–۱ / ۲–۳ / ۴–۵ / ۶ | موقعیت، سرعت، هدف و شعاع ربات در متر یا متر بر ثانیه |
| ۷–۸ | کمینهٔ فاصلهٔ سطحی و فاصلهٔ نزدیک‌ترین عابر، هر دو همان مقدار |
| ۹–۱۲ | اختلاف موقعیت و سرعت نزدیک‌ترین عابر نسبت به ربات |
| ۱۳–۱۵ | فاصلهٔ سطحی نفر دوم و سوم، سپس تعداد قابل رؤیت |
| ۱۶–۱۱۵ | بیست ردیف پنج‌تایی `dx,dy,dvx,dvy,radius` مرتب بر اساس clearance. ردیف خالی صفر است |

مقدار sentinel فاصلهٔ رتبهٔ غایب ۱۵ متر است. میدان دید پیش‌فرض ۳۶۰ درجه و برد سطحی ۵ متر تنها در شمارش دیده‌شده اعمال می‌شوند. بلوک افراد و فاصله‌ها همهٔ عابران شبیه‌ساز را مشاهده می‌کنند و مشاهدهٔ سنسوری واقع‌گرایانه را مدل نمی‌کنند. فرمان `a∈[-1,1]^2` به `u=v_pref·a` و سپس `v=u·min(1,v_pref/||u||)` تبدیل می‌شود، با بردار صفر برای فرمان صفر. در H10 سرعت ترجیحی ربات ۱ متر بر ثانیه است. پیشروی `p'=p+0.25v` و سرعت جدید `v'=v` است. این طرح محدودیت شتاب یا چرخش فعال ندارد. [observation.py:15–127](source/src/cardx/observation.py#L15) · [crowdnav.py:203–252](source/src/cardx/crowdnav.py#L203) · [SRNN:17–31](source/src/cardx/_vendor/crowd_nav/policy/srnn.py#L17)

در هر گام فرمان ربات و حرکات عابران محاسبه می‌شوند. تابع Native روی حالت پیش از انتگرال‌گیری اجرا می‌شود. حتی گام terminal موقعیت همهٔ عامل‌ها را به‌روزرسانی می‌کند. زمان و شمارنده افزایش می‌یابند، مشاهدهٔ داخلی simulator تولید می‌شود و ممکن است اهداف یا عابران تغییر کنند. مشاهدهٔ تخت پس از بازگشت از simulator از حالت نهایی ساخته می‌شود. `SACEnvironment` انقضا را `truncated` و رسیدن/برخورد را `terminated` اعلام می‌کند. مرز بومی در زمان پیش از گام ۴۹ ثانیه عمل می‌کند، بنابراین timeout معمول ۱۹۷ گام یا ۴۹٫۲۵ ثانیه است. watcher آداپتور حداکثر اسمی ۲۰۰ گام دارد. در SB3 successor واقعی در `terminal_observation` حفظ می‌شود و بعد از reset خودکار مشاهدهٔ تازه برای انتخاب فرمان بعدی می‌رسد. [CrowdSimVarNum:366–561](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py#L366) · [environment.py:38–57](source/src/cardx/environment.py#L38) · [قرارداد گذار](TRANSITION_CONTRACT.md)
