# گزارش Phase 3C.1 — خلبان اکتشافی Shared Experience

<div dir="rtl" lang="fa">

## حکم

یک بلوک اکتشافی مستقل Shared Experience اجرا شد. **H1 علمی تأیید نشده است** (<code dir="ltr">NOT_VERIFIED</code>). این نتایج صرفاً برای تصمیم دربارهٔ توجیه تحقیق کنترل‌شدهٔ بزرگ‌تر هستند.

## محدوده

- اهداکننده: <code dir="ltr">ctrl_dense_progress</code>، بذر ۴۱۰۰۱، ۲۵٬۰۰۰ گام.
- گیرنده‌ها: <code dir="ltr">ctrl_goal_oriented</code> و <code dir="ltr">ctrl_safety_oriented</code>؛ شرایط A (مستقل) و B (نسبت اشتراک ۰٫۵).
- ارزیابی توسعه: ۲۰ اپیزود در ۱۰k و ۲۵k (جمع ۱۶۰).
- انتقال Actor/Critic و Phase 4 انجام نشد.

## برابری مقداردهی اولیه

- goal A↔B: <code dir="ltr">True</code>
- safety A↔B: <code dir="ltr">True</code>

## مقایسه هم‌گام تازه (خلاصه)

- <code dir="ltr">ctrl_goal_oriented</code> @ 10000: A_SR=0.0 B_SR=0.15; A_unsafe=1.0 B_unsafe=0.8; A_prog=0.23356909621702066 B_prog=0.6017802925324576
- <code dir="ltr">ctrl_goal_oriented</code> @ 25000: A_SR=0.0 B_SR=0.0; A_unsafe=1.0 B_unsafe=1.0; A_prog=0.1374075172980607 B_prog=0.025268172715944382
- <code dir="ltr">ctrl_safety_oriented</code> @ 10000: A_SR=0.0 B_SR=0.0; A_unsafe=0.2 B_unsafe=0.1; A_prog=-3.3083650556992006 B_prog=-2.7952613300389637
- <code dir="ltr">ctrl_safety_oriented</code> @ 25000: A_SR=0.0 B_SR=0.0; A_unsafe=0.35 B_unsafe=0.0; A_prog=-2.7033756978154413 B_prog=-4.4641677313923465

## هزینه

هزینهٔ کامل اهداکننده یک‌بار به سامانهٔ Shared Experience در تحلیل cold-start نسبت داده می‌شود. مقایسهٔ کیفیت سیاست در هزینهٔ تجمعی برابر برای A در این بلوک در دسترس نیست (افق A فقط ۲۵k است). جزئیات: <code dir="ltr">TOTAL_COST_ANALYSIS.md</code>.

## انتقال منفی

برچسب‌های اکتشافی در <code dir="ltr">NEGATIVE_TRANSFER_ANALYSIS.md</code> ثبت شده‌اند. بهبود پیشرفت/موفقیت همراه با افزایش رویداد ناایمن به‌عنوان موفقیت اعلام نمی‌شود.

## بودجه

- وضعیت اجرا: <code dir="ltr">completed_after_csv_repair</code>
- افزایش مجاز train_probe: +۱۰۶۵۶ (سقف ۱۳۵۶۵۶) بدون ریست شمارنده.

## پیشنهاد بعدی

تکرار مستقل با همان پروتکل منجمد، فقط با مجوز صریح. بدون شروع خودکار بلوک دوم.

</div>
