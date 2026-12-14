# بستن بازبینی مستقل H1 — Block 1

<div dir="rtl" lang="fa">

**زمان تولید:** بستهٔ `handover/phase_h1_review_closure/`  
**پذیرش علمی مشاهده‌شده:** <code dir="ltr">GO_EXPLORATORY_PROMISING</code>  
**مرز توقف این کار:** <code dir="ltr">WAIT_AT_H1_BLOCK2_EXECUTION_AUTHORIZATION</code>

Shared Experience به‌عنوان مؤلفهٔ کاندید CARD-X حفظ می‌شود. بلوک تکمیل‌شدهٔ H1 دوباره اجرا نشد.

## ۱. تأیید مستقل (محدوده)

بازبین مستقل برای <code dir="ltr">CARDX_H1_Scientific_Review.zip</code> تأیید کرد:

- یکپارچگی CRC زیپ
- هر ۱۸ هش فهرست‌شده در مانیفست
- تطبیق ۲۴۰ رکورد اپیزود با ۱۲ رسید ارزیابی JSON
- بازمحاسبهٔ پرچم‌های موفقیت پاک و رویداد ناایمن
- تطبیق بذر سناریو و هش حالت/مشاهدهٔ اولیه
- تطبیق اثرانگشت شبکهٔ اولیه و پیکربندی SAC گزارش‌شده

بسته ۴۴ فایل داشت ولی مانیفست فقط ۱۸ فایل را پوشش می‌داد. تأیید مستقل برای سورس حذف‌شده، آرشیو کامل transition، یا باینری مدل ادعا نمی‌شود.

## ۲. پذیرش علمی در برابر انطباق بودجه

| موضوع | وضعیت |
| --- | --- |
| نتایج یادگیری سیاست (منحنی‌ها / هدف کیفیت) | پذیرفته به‌عنوان <code dir="ltr">GO_EXPLORATORY_PROMISING</code> |
| انطباق بودجه فیزیکی Treatment | <code dir="ltr">NONCOMPLIANT_UNAUTHORIZED_EXCESS_617</code> |
| مجوز پس‌نگر برای مازاد ۶۱۷ | **صادر نشد** |

افق علمی committed: ۳۰۰٬۰۰۰. حداقل مصرف فیزیکی train شناخته‌شده: **۳۰۰٬۶۱۷**. مازاد غیرمجاز: **۶۱۷**. مجموع به‌روزرسانی گرادیان ثبت‌شده: **۳۰۰٬۵۱۷**. بازسازی فیزیکی: ۴۶. ارزیابی: ۹٬۲۳۶.

اصلاح حسابداری فقط append-only است؛ رسیدهای تاریخی بازنویسی نشدند. train هدررفته به‌عنوان reconstruction برچسب نخورد.

## ۳. هدف کیفیت و مقایسه‌ها

هدف منجمد: حداقل ۹/۲۰ پاک و حداکثر ۳/۲۰ ناایمن.

| بازو | اولین عبور | تأیید متوالی | در ۳۰۰k |
| --- | --- | --- | --- |
| Control | فقط ۳۰۰k (۱۴/۳) | **ادعا نمی‌شود** | بله |
| Treatment | ۵۰k (۱۱/۲) | ۱۰۰k (۱۶/۱) | بله (۱۸/۲) |

عملکرد بودجهٔ ثابت در <code dir="ltr">FIXED_BUDGET_COMPARISON.csv</code> (شواهد Block 1) حفظ شده است. تعمیم آماری از یک بلوک جفت‌شده ادعا نمی‌شود. نسبت اشتراک ۵۰٪ به‌معنای صرفه‌جویی ۵۰٪ محاسباتی نیست. صرفه‌جویی محاسباتی تأییدشده: <code dir="ltr">NOT_VERIFIED</code>.

## ۴. هزینه تا کیفیت

<code dir="ltr">COST_TO_QUALITY.csv</code> قبلی فقط جمع کل اجرا را داشت. نسخهٔ اصلاح‌شده:

- <code dir="ltr">CHECKPOINT_COST_PROFILE.csv</code>
- <code dir="ltr">COST_TO_QUALITY_CORRECTED.csv</code>

برای Treatment، ۶۱۷ تعامل هدررفته **قبل از مرز ۵۰k** در حداقل فیزیکی منظور شده است. wall تجمعی در مرزها بازسازی‌شده از رسیدهاست (نه تقسیم تناسبی زمان نهایی بر گام‌ها). CPU تجمعی در مرزها: <code dir="ltr">NOT_AVAILABLE</code>. محدودیت زمان‌بندی بازسازی‌شدهٔ تلاش اول حفظ شده است.

## ۵. Block 2 (فقط آماده‌سازی)

پیشنهاد پروتکل و مجوز در:

- <code dir="ltr">H1_BLOCK2_PROTOCOL_PROPOSAL.md</code>
- <code dir="ltr">H1_BLOCK2_AUTHORIZATION_PROPOSAL.json</code>

ترتیب پیشنهادی اجرا: **Treatment سپس Control** (برعکس Block 1). بذرهای تازه: شبکه ۷۲۰۰۱، یادگیرنده ۷۲۰۰۲، محیط ۳۸۰۰۰۰۰. donor همان digest منجمد. اجرای Block 2 در این جلسه شروع نشد. اختیاری: سقف جداگانهٔ <code dir="ltr">recovery_waste_allowance=2000</code> فقط با مجوز صریح کاربر.

## ۶. جلوگیری از تکرار نقص حسابداری

ماژول <code dir="ltr">src/cardx/accounting_integrity.py</code> و آزمون <code dir="ltr">tests/test_accounting_integrity.py</code>: waste فیزیکی باید charged بماند و reconcile رو به پایین ممنوع است. برای Block 2 ثبت هزینه در هر مرز علمی الزامی پیشنهاد شده است.

## ۷. غیرمجاز در این کار

بدون تعامل شبیه‌ساز جدید، بدون RL/ارزیابی/donor جدید، بدون LLM پولی، بدون Reward C، بدون transfer، بدون Phase 4.

</div>
