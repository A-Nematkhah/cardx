# گزارش علمی H1 — بلوک ناتمام

<div dir="rtl" lang="fa">

**زمان:** <code dir="ltr">2026-12-11T15:00:00+03:30</code> (تقریبی؛ جزئیات در <code dir="ltr">CONTROL_INTERRUPTION.json</code>)  
**مرز توقف:** <code dir="ltr">WAIT_AT_H1_SCIENTIFIC_REVIEW_BOUNDARY</code>  
**وضعیت بلوک:** <code dir="ltr">INCOMPLETE_CONTROL_INTERRUPTED_NO_CHECKPOINT</code>

## خلاصه

بازوی Control پس از پذیرش و مهر مجوز شروع شد، اما فرایند فرزند با خروج لانچر والد (درخت فرایند ویندوز) **پیش از اولین چک‌پوینت بازیابی ۱۰k** کشته شد. آرشیو انتقال‌ها خالی است؛ فقط رسیدهای صحنهٔ reset دوام دارند. بدون چک‌پوینت معتبر، از سرگیری دقیق مجاز نیست. شروع دوباره از صفر و تلاش دوم ممنوع است. Treatment به‌خاطر ناقص بودن بلوک جفت‌شده **اجرا نشد**.

## هدف کیفیت منجمد (پیش از آموزش)

حداقل ۹/۲۰ موفقیت پاک و حداکثر ۳/۲۰ ناایمن (مجوز کاربر؛ جایگزین صفحهٔ ۵/۴ پیشنهاد قبلی).

## تصمیم‌ها

| موضوع | حکم |
|---|---|
| کارایی نمونه | NOT_EVALUATED (منحنی کامل نیست) |
| کارایی محاسباتی | NOT_EVALUATED |
| حفظ کیفیت ناوبری | NOT_EVALUATED |
| حفظ ایمنی | NOT_EVALUATED |
| شواهد اکتشافی H1 | **NO_GO_INCOMPLETE_ENGINEERING_INTERRUPTION** |
| H1 علمی | NOT_VERIFIED |
| صرفه‌جویی محاسباتی | NOT_VERIFIED |

## حسابداری

- ژورنال بودجه و <code dir="ltr">AuthorizationLedger</code> پاک نشده‌اند.
- رزرو ناشناخته تسویه شد با کران بالای محافظه‌کارانه: ۷۱ reset صحنه × ۲۰۰ = ۱۴٬۲۰۰ train_probe (مصرف دقیق نامشخص؛ <code dir="ltr">EXACT_TRAIN_PROBE_UNKNOWN_UPPER_BOUND_FROM_SCENE_RESETS</code>).
- Treatment مهر شده ولی اجرا نشده؛ سقف آن مصرف علمی نشده است.

## محدودیت اقدام

- تلاش جایگزین Control/Treatment را خودکار شروع نکنید.
- Reward C، انتقال Actor/Critic، Phase 4 شروع نشود.
- برای تکرار H1 مجوز صریح جدید لازم است (با لانچ detached و ناظر جدا از درخت والد).

</div>
