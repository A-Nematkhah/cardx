# گزارش علمی H1 Block 2 (خلاصهٔ بسته‌بندی)

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">2026-12-12T20:27:13.146924+03:30</code>  
**مرز توقف:** <code dir="ltr">WAIT_AT_H1_BLOCK2_SCIENTIFIC_REVIEW_BOUNDARY</code>  
**بلوک:** <code dir="ltr">h1-matched-block-v2</code>  
**ترتیب اجرا:** Treatment سپس Control

گزارش علمی کامل بازبینی (جایگزین محتوایی این خلاصه برای تصمیم علمی):  
<code dir="ltr">handover/phase_h1_execution_v2/H1_BLOCK2_SCIENTIFIC_REPORT_FA.md</code>

## هدف کیفیت
حداقل ۹ از ۲۰ پاک و حداکثر ۳ از ۲۰ ناایمن.

## نتایج
- Treatment: <code dir="ltr">{"min_clean": 9, "max_unsafe": 3, "first_observed_checkpoint": 50000, "next_checkpoint_also_meets": true, "earliest_confirmed_consecutive_checkpoint": 100000, "criteria_satisfied_at_300k": true, "status": "REACHED"}</code>
- Control: <code dir="ltr">{"min_clean": 9, "max_unsafe": 3, "first_observed_checkpoint": 200000, "next_checkpoint_also_meets": true, "earliest_confirmed_consecutive_checkpoint": 250000, "criteria_satisfied_at_300k": true, "status": "REACHED"}</code>

## حسابداری
سقف علمی ۳۰۰k + اجازه waste حداکثر ۲k (سقف فیزیکی ۳۰۲k). هزینهٔ مرزها اندازه‌گیری شده است (نه بازسازی mtime).

## محدودیت‌ها
- دو بلوک با donor ثابت همچنان اکتشافی است.
- تعمیم در سطح donor ادعا نمی‌شود.
- مازاد غیرمجاز Block 1 (۶۱۷) حفظ و مجوز پس‌نگر ندارد.

</div>
