# گزارش علمی H1 v1 — Shared Experience در برابر SAC مستقل

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">2026-12-11T22:11:11.424262+03:30</code>  
**مرز توقف:** <code dir="ltr">WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY</code>  
**بلوک:** <code dir="ltr">h1-matched-block-v1</code>

بلوک شکست‌خورده قبلی در <code dir="ltr">handover/phase_h1_execution/</code> حفظ شده است.

## هدف کیفیت منجمد
حداقل ۹ از ۲۰ موفقیت پاک و حداکثر ۳ از ۲۰ ناایمن.

## نتایج هدف
- Control: <code dir="ltr">{"min_clean": 9, "max_unsafe": 3, "first_observed_checkpoint": 300000, "next_checkpoint_also_meets": null, "earliest_confirmed_consecutive_checkpoint": null, "criteria_satisfied_at_300k": true, "status": "FIRST_AT_300K_PERSISTENCE_UNKNOWN"}</code>
- Treatment: <code dir="ltr">{"min_clean": 9, "max_unsafe": 3, "first_observed_checkpoint": 50000, "next_checkpoint_also_meets": true, "earliest_confirmed_consecutive_checkpoint": 100000, "criteria_satisfied_at_300k": true, "status": "REACHED"}</code>

## تصمیم‌ها
- کارایی نمونه: **GO_EXPLORATORY**
- کارایی محاسباتی: **GO_EXPLORATORY_FEWER_FRESH_STEPS**
- حفظ کیفیت ناوبری: **PRESERVED_OR_BETTER**
- حفظ ایمنی: **PRESERVED_OR_BETTER**
- شواهد اکتشافی کلی H1: **GO_EXPLORATORY_PROMISING**

## محدودیت‌ها
- یک بلوک جفت‌شده اکتشافی است؛ تعمیم آماری ادعا نمی‌شود.
- H1 علمی و صرفه‌جویی محاسباتی برای ادعای قطعی NOT_VERIFIED می‌مانند مگر در چارچوب همین شواهد اکتشافی.
- <code dir="ltr">RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED</code> حفظ شده است.

</div>
