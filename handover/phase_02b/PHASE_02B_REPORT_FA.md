# گزارش Phase 2B — آماده‌سازی آفلاین کاتالوگ پاداش

<div dir="rtl" lang="fa">

## ۱. خلاصه اجرایی

این بسته فقط **کاتالوگ آفلاین پاداش Phase 2B** را آماده می‌کند. هیچ آموزش RL، هیچ probe شبیه‌ساز، و هیچ تغییری در ماژول‌های اجرایی <code dir="ltr">src/cardx</code> انجام نشده است. مجوز زنده مطابق <code dir="ltr">PROJECT_STATE.json</code>: <code dir="ltr">phase_2b_offline_catalog=AUTHORIZED</code>؛ آموزش پنل 2B همچنان غیرمجاز است.

**اندازه کاتالوگ:** ۹ ورودی.  
**تصمیم Native:** به‌عنوان <code dir="ltr">REFERENCE_NOT_NUMERIC</code> نگه داشته شد و به رابط عددی <code dir="ltr">compute_dense_reward</code> تحمیل نشد.

## ۲. محدوده و ممنوعیت‌ها

| مجاز در این کار | انجام‌نشده / ممنوع |
| --- | --- |
| بازرسی قرارداد پاداش CARD-X و نمونه‌های handover | آموزش SAC / RL |
| بازرسی فقط‌خواندنی CARD++ | گام‌زدن محیط CrowdNav برای probe |
| تدوین CSV/JSON/گزارش و stubهای کنترل عددی | تغییر <code dir="ltr">src/cardx/*</code> |
| اعتبارسنجی AST آفلاین با کامپایلر عددی موجود | relabel واقعی آرشیو transition |

## ۳. قرارداد پاداش CARD-X

کامپایلر عددی در <code dir="ltr">src/cardx/reward.py</code> تابعی واحد به نام <code dir="ltr">compute_dense_reward(self, action, obs)</code> یا بدون <code dir="ltr">self</code> می‌پذیرد. زیرمجموعهٔ AST حلقه‌آزاد است؛ عملگرهای مجاز شامل نرم، برش، و توابع محدود NumPy است. <code dir="ltr">self.pre_obs</code> / <code dir="ltr">getattr(self, "pre_obs", None)</code> به مشاهدهٔ قبلی نگاشت می‌شود.

طبق <code dir="ltr">docs/vanilla_baseline/REWARD_VALIDATION.md</code> و <code dir="ltr">generation.validate_source</code>، پروب‌های قراردادی روی آرایه‌های قطعی اجرا می‌شوند و فقط متناهی‌بودن اسکالر (و اجزای اختیاری) را می‌سنجند؛ کیفیت سیاست را اندازه نمی‌گیرند. وضعیت پایان Native و زمان سپری‌شده در این رابط در دسترس نیست.

### ۳.۱ چیدمان مشاهدهٔ تخت (۱۱۶ بعدی)

| اندیس | معنا |
| --- | --- |
| <code dir="ltr">0:2</code> | موقعیت ربات |
| <code dir="ltr">2:4</code> | سرعت ربات |
| <code dir="ltr">4:6</code> | موقعیت هدف |
| <code dir="ltr">6</code> | شعاع ربات |
| <code dir="ltr">7</code> | کمینه فاصلهٔ سطحی |
| <code dir="ltr">8</code> | فاصله تا نزدیک‌ترین انسان |
| <code dir="ltr">9:13</code> | وضعیت نسبی نزدیک‌ترین انسان |
| <code dir="ltr">13</code> / <code dir="ltr">14</code> | فاصله دوم و سوم |
| <code dir="ltr">15</code> | تعداد انسان دیده‌شده |
| <code dir="ltr">16:116</code> | تا ۲۰ رکورد انسان |

منبع: <code dir="ltr">observation.py</code>، <code dir="ltr">crowdnav.extract_feedback_state_from_obs</code>.

### ۳.۲ فیلدهای آرشیو transition مرتبط با relabel

آرشیو Phase 2A شامل <code dir="ltr">pre_obs</code>، <code dir="ltr">action</code>، <code dir="ltr">next_obs</code>، <code dir="ltr">simulator_reward</code> و پرچم‌های ایمنی است. پاداش‌های عددی determinisitc که فقط به <code dir="ltr">pre_obs/next_obs</code> وابسته‌اند از نظر قراردادی برای relabel آینده آماده‌ترند؛ Native به‌خاطر پتانسیل حالت‌مند چنین نیست.

## ۴. پاداش Native

منبع استخراج‌شده: <code dir="ltr">handover/NATIVE_REWARD_SOURCE.py</code> (روش تولید <code dir="ltr">calc_reward</code>). مشخصات ریاضی و اولویت شاخه‌ها در <code dir="ltr">NATIVE_REWARD_SPECIFICATION.md</code> و نمونه‌های عددی در <code dir="ltr">NATIVE_REWARD_EXAMPLES.csv</code> است.

ترتیب شاخه‌ها (خلاصه): timeout → برخورد (−۲۰) → هدف (+۱۰) → ناراحتی خطی نزدیک → پتانسیل پیشروی حالت‌مند با به‌روزرسانی <code dir="ltr">P</code>.

**چرا عددی نشد:** وابستگی به انسان‌ها، ربات، <code dir="ltr">potential</code>، افق زمان، و منطق <code dir="ltr">danger_zone</code>. بازنویسی تقریبی روی obs تخت یک هویت علمی جعلی می‌سازد. بنابراین وضعیت کاتالوگ: <code dir="ltr">REFERENCE_NOT_NUMERIC</code>.

## ۵. بازرسی CARD++ (فقط‌خواندنی)

مسیر تاریخی: <code dir="ltr">D:\Thesis\Implementation\card-v1.0</code>.

- <code dir="ltr">.../h15_fresh_cardpp/reward_registry.json</code>: بدون کاندیدای primary تازه (<code dir="ltr">awaiting_authorized_fresh_generation</code>).
- سه منبع تاریخی LLM از <code dir="ltr">reports/v4_2/products/audit_full/*.reward.py.txt</code> انتخاب شد تا تنوع ساختاری حفظ شود، نه فقط «برنده»ها.
- هیچ ادعای انتقال عملکرد تاریخی به CARD-X مطرح نیست؛ هویت re-cataloged از هویت آزمایش CARD++ جداست.

## ۶. ترکیب کاتالوگ (۹ مورد)

| شناسه | خانواده | نقش |
| --- | --- | --- |
| <code dir="ltr">native_reference</code> | مرجع Native | مرجع غیرعددی |
| <code dir="ltr">ctrl_dense_progress</code> | کنترل پیشرفت متراکم | کنترل انسانی تألیف‌شده |
| <code dir="ltr">ctrl_goal_oriented</code> | کنترل هدف‌محور | کنترل انسانی تألیف‌شده |
| <code dir="ltr">ctrl_safety_oriented</code> | کنترل ایمنی‌محور | کنترل انسانی تألیف‌شده |
| <code dir="ltr">vanilla_mock_iter000</code> | پیشرفت (Mock Vanilla) | مثال قرارداد Phase 0 |
| <code dir="ltr">vanilla_mock_iter001</code> | پیشرفت+ایمنی ملایم | مثال قرارداد Phase 0 |
| <code dir="ltr">hist_llm_r94a8d024</code> | LLM تاریخی CARD++ | مرکب پیشرفت/ایمنی/ترمینال |
| <code dir="ltr">hist_llm_r27011545</code> | LLM تاریخی CARD++ | شاخهٔ زودهنگام + ترم سرعت |
| <code dir="ltr">hist_llm_r60369b51</code> | LLM تاریخی CARD++ | جریمهٔ درجه۲ فاصله |

Stubهای تألیف‌شده در <code dir="ltr">handover/phase_02b/candidates/</code>:

- <code dir="ltr">ctrl_dense_progress.py</code>
- <code dir="ltr">ctrl_goal_oriented.py</code>
- <code dir="ltr">ctrl_safety_oriented.py</code>

جزئیات ستونی در <code dir="ltr">REWARD_CATALOG.csv</code> و نتایج پروب در <code dir="ltr">REWARD_CATALOG_VALIDATION.json</code> آمده است.

## ۷. اعتبارسنجی آفلاین

برای ۸ کاندیدای عددی:

1. کامپایل با <code dir="ltr">compile_numeric_reward</code>
2. پروب‌های متناهی قطعی با <code dir="ltr">validate_source</code> (حالت عادی، نزدیک هدف، نزدیک انسان، همپوشانی، ایستا)

نتیجه: هر ۸ مورد <code dir="ltr">COMPILE_OK_NUMERIC_AST</code> و <code dir="ltr">AST_VALIDATED_FINITE_PROBES</code>.  
Native: شکست مورد انتظار AST با پیام نیاز به یک <code dir="ltr">compute_dense_reward</code> → برچسب <code dir="ltr">REFERENCE_NOT_NUMERIC</code>.

این اعتبارسنجی **صلاحیت علمی یادگیری** یا ایمنی سیاست نیست.

## ۸. سازگاری relabel (پیش‌نگر، بدون اجرا)

| گروه | سازگاری تقریبی |
| --- | --- |
| کنترل‌های goal/safety | از <code dir="ltr">next_obs</code> قابل بازمحاسبه |
| پیشرفت / Vanilla / LLM تاریخی | نیاز به <code dir="ltr">pre_obs</code> |
| Native | غیرقابل relabel از transition تخت ایزوله؛ باید از پاداش ثبت‌شده استفاده شود یا بازسازی اثبات شود |

## ۹. محدودیت‌ها و ریسک‌ها

- پنل هنوز برای آموزش/ارزیابی چندبذری freeze علمی نشده است.
- پراکسی هندسی برخورد/هدف با پرچم‌های Native لزوماً یکی نیست.
- ضرایب کنترل‌های تألیف‌شده و کاندیداهای تاریخی کالیبره نشده‌اند.
- عملکرد گذشته CARD++ منتقل فرض نشده است.
- ترم سرعت در <code dir="ltr">hist_llm_r27011545</code> از موقعیت مطلق هدف استفاده می‌کند (محدودیت شناخته‌شدهٔ منبع تاریخی).
- آموزش 2B و اجرای LaRes/relabel بدون مجوز جداگانه ممنوع است.

## ۱۰. خروجی‌های این بسته

- <code dir="ltr">handover/phase_02b/REWARD_CATALOG.csv</code>
- <code dir="ltr">handover/phase_02b/REWARD_CATALOG_VALIDATION.json</code>
- <code dir="ltr">handover/phase_02b/PHASE_02B_REPORT_FA.md</code> (همین فایل)
- <code dir="ltr">handover/phase_02b/candidates/*.py</code> (سه کنترل عددی)

## ۱۱. تصمیم مهندسی / پژوهشی

- **مهندسی آفلاین کاتالوگ:** GO برای وجود پنل نسخهٔ اولیهٔ متنوع با هش و اعتبارسنجی AST.
- **آموزش / صلاحیت علمی پنل 2B:** هنوز NO-GO / غیرمجاز.
- **Native:** مرجع غیرعددی؛ بدون اجبار به رابط عددی نادقیق.

## ۱۲. اقدام بعدی پیشنهادی (خارج از اجرای این نشست)

پس از مجوز صریح کاربر: انجماد پنل آموزشی کوچک، تعریف بودجهٔ seed، و فقط سپس runner آموزشی—بدون گسترش خاموش قرارداد علمی.

</div>
