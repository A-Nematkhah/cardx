# Environment and simulator contract

API chain: PilotEnvironment → SACEnvironment → CrowdNavEnv → CrowdSimVarNum (inherits CrowdSim). The old inner Gym returns obs/reward/done/info, the Gymnasium boundary returns obs/reward/terminated/truncated/info. ORCA is active for people, SAC commands for the robot, and no prediction fields are exposed. A zero goal distance makes direction-based inferences undefined in some inactive branches. CLI support is H10 only.

## تفصیل مستند در گزارش مبنا

### ۸. شبیه‌ساز CrowdNav

محیط عمومی `CrowdNavEnv` در تنظیم پایهٔ آداپتور ۲۰ عابر دارد. CLI از `PilotEnvironment` با ۱۰ عابر، بازهٔ تغییر تعداد صفر، حالت `with_random` و ربات holonomic استفاده می‌کند. سازندهٔ پایین‌دست count بین ۱ و ۲۰ را می‌پذیرد. ادعای صحت آزمایشی این گزارش به H10 محدود است. موقعیت آغاز و هدف ربات یکنواخت در مربع `[-6,6]²` با فاصلهٔ حداقل ۸ متر پذیرفته می‌شود. موقعیت عابر روی دایرهٔ `6√2` متر با نویز مستقل `U(0,2)` در هر محور و شرط جدایی از موقعیت و هدف عامل‌های موجود پذیرفته می‌شود. هدف نخست عابر قرینهٔ موقعیت آغاز است. سرعت ترجیحی و شعاع عابر به‌ترتیب `U(0.5,1.5)` متر بر ثانیه و `U(0.3,0.5)` مترند. [crowdnav.py:16–141](source/src/cardx/crowdnav.py#L16) · [CrowdSimVarNum:64–146](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py#L64) · [Agent:44–50](source/src/cardx/_vendor/crowd_sim/envs/utils/agent.py#L44)

برای `robot.visible=False` کنترل‌گر ORCA عابر از موقعیت یا سرعت ربات به‌عنوان همسایه استفاده نمی‌کند. با این حال هر پنج ثانیه، گزینش هدف تصادفی برای عابر واجد شرایط با شانس ۰٫۵، موقعیت و هدف ربات را در آزمون جدایی لحاظ می‌کند. بازتولید عابر holonomic هنگام رسیدن به هدف نیز به همین هندسه وابسته است. پس رفتار اجتناب واکنشی به ربات در ORCA غیرفعال است و تغییر فرمان ربات می‌تواند با مسیر بازنمونه‌گیری وابستگی غیرمستقیم ایجاد کند. [CrowdSim:411–446، 676–699](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim.py#L411) · [CrowdSimVarNum:445–458](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py#L445)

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
