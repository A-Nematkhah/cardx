# CARD-X — پذیرش علمی RQ-۲ و آماده‌سازی پاداش دوم / RQ-۳

<div dir="rtl" lang="fa">

## حکم

RQ‑۲ با تصمیم <code dir="ltr">GO_EXPLORATORY_PROMISING</code> پذیرفته شد. Reward A دست‌نخورده ماند. Reward B به‌صورت کاندید نسخه‌بندی‌شده پیاده و فقط آفلاین تأیید شد. RQ‑۳ هنوز <code dir="ltr">NOT_AUTHORIZED</code> است — توقف در <code dir="ltr">WAIT_AT_RQ3_EXECUTION_AUTHORIZATION</code>.

## پذیرش RQ‑۲

- منحنی تأییدشده: ۵۰k → ۱/۲۰ clean و ۷ unsafe تا ۳۰۰k → ۱۳/۲۰ clean و ۳ unsafe.
- بازمحاسبهٔ مستقل: ۱۲۰ اپیزود؛ صفر mismatch روی ۱۰٬۰۰۰ گذار نمونه‌شده.
- Reward A مرجع اول امیدبخش حفظ می‌شود؛ بازاجرا یا تمدید افق ممنوع.

## Reward B — هویت و پیاده‌سازی

- شناسه: <code dir="ltr">fixed_task_v0__progress_clip025_clearance025_v0</code>
- <code dir="ltr">composer_sha256</code>: <code dir="ltr">24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3</code>
- Reward A همچنان: <code dir="ltr">7544cdd475c4d77610938a0ba862e5820045e7157cc52a5b55b73bd5ce351809</code>
- فرمول اضافه‌شده فقط روی گذارهای امن غیرموفق:
  <code dir="ltr">F_clearance = -0.25 * clip((0.25 - c_min) / 0.25, 0, 1)</code>
- unsafe همچنان −۲۰؛ موفقیت واقعی بدون unsafe همان‌گام +۱۰؛ shaping روی unsafe/موفق خاموش؛ timeout امن shaping را نگه می‌دارد.
- ضریب ۰٫۲۵ انتخاب پژوهشی پیشنهادی است، نه پارامتر بهینه‌شده.
- مسیر: <code dir="ltr">src/cardx/event_reward.py</code> به‌همراه سیم‌کشی relabel / run / runner بدون بازطراحی زیرساخت.

## تأیید آفلاین

- ۱۹ تست پاس (<code dir="ltr">tests/test_rq3_reward_b_offline.py</code> + رگرسیون RQ‑۱).
- تقدم fixed-task، کران‌دار بودن clearance، تمایز cache identity، و عدم تغییر native/legacy تأیید شد.
- هیچ تعامل شبیه‌ساز یا آموزش RL جدیدی انجام نشد.

## تشخیص shaping روی آرشیو RQ‑۲

منبع: ۳۰۰٬۰۰۰ گذار آموزشی مجاز RQ‑۲.

| شاخص | مقدار |
| --- | ---: |
| میانگین <code dir="ltr">F_clearance</code> | ≈ −۰٫۰۰۰۸۶ |
| سهم غیرصفر | ≈ ۰٫۸۳٪ (۲۴۹۴ گذار) |
| میانگین غیرصفرها | ≈ −۰٫۱۰۳ |
| کران | ∈ [−۰٫۲۵, ۰]؛ همه finite |
| نسبت قدرمطلق به progress | ≈ ۰٫۳۱٪ از مجموع \|progress\| |

این آمار فقط تشخیصی است و ادعای یادگیری بهتر Reward B را پشتیبانی نمی‌کند.

## طراحی آزمایشی RQ‑۳ (پیشنهاد)

- یک یادگیرندهٔ تازهٔ SAC؛ ۳۰۰k تعامل؛ بدون Shared Replay / donor / انتقال شبکه / LLM.
- همان پنل توسعهٔ علمی RQ‑۲ و شش مرز ارزیابی.
- **تطبیق seed آموزشی با RQ‑۲ مجاز نیست** بدون بازطبقه‌بندی بلوک مستقل <code dir="ltr">rq2-fresh-outer</code> (بدون <code dir="ltr">matched_members</code>). بنابراین رزرو تازهٔ unpaired پیشنهاد شد:
  - train: <code dir="ltr">rq3-b-outer</code>، env seed <code dir="ltr">2500000</code>
  - network/learner: <code dir="ltr">14001</code> / <code dir="ltr">14002</code>
  - development: همان <code dir="ltr">rq2-fresh-dev</code>
- مقایسه با Reward A: اکتشافی و unpaired؛ نه برتری قطعی و نه replication تأییدی.

## سقف منابع پیشنهادی (هنوز غیرمجاز)

آموزش ۳۰۰٬۰۰۰؛ توسعه ۲۴٬۰۰۰ / ۱۲۰ اپیزود؛ بازسازی ۲٬۰۰۰؛ wall ۲۴۰ دقیقه؛ LLM صفر؛ همان نگهبان‌های اجرایی RQ‑۲ موفق. رانر تولیدی حفظ می‌شود با انتخاب پاداش از authorization.

## پیشنهاد مجوز hash-bound

- <code dir="ltr">handover/phase_rq3_reward_b_prep/RQ3_AUTHORIZATION_PROPOSAL.json</code>
- digest فایل پیشنهاد: <code dir="ltr">6fb83105b05cbf40f08d818ed6d013c2250ef6a2ba32dc41f5351213545af330</code>
- <code dir="ltr">rq3_execution_authorized: false</code> — قبل از اجرا لازم است binding خانوادهٔ RQ‑۳ در <code dir="ltr">PROJECT_STATE</code> و ledger زیر <code dir="ltr">runs/rq3/</code>.

## اصطلاحات چک‌پوینت RQ‑۲

- ۳۰ رکورد انتشار/ایندکس تاریخی در افق ۱۰k.
- فقط ۲ باندل کامل بازیابی روی دیسک: ۲۹۰k و ۳۰۰k.
- جزئیات: <code dir="ltr">CHECKPOINT_TERMINOLOGY_NOTE.md</code> و فیلد <code dir="ltr">terminology</code> در ایندکس RQ‑۲.

## تاریخچهٔ مجوز

حادثهٔ unused-seal صفرخرج حفظ شد: <code dir="ltr">handover/phase_rq2_fresh/UNUSED_SEAL_REMEDIATION.json</code>.

## محدودیت‌ها

- افق ۳۰۰k مرجع اکتشافی است نه تضمین همگرایی.
- یک کاندید موفق برتری پاداش را ثابت نمی‌کند؛ replication چندseed لازم است.
- مقایسه unpaired قدرت علی کمتری از طراحی matched دارد.
- H1 / Shared Experience / صرفه‌جویی محاسباتی همچنان NOT_VERIFIED و شروع نشده‌اند.
- gate پذیرش scout هنوز به خانوادهٔ RQ‑۲ گره خورده؛ برای RQ‑۳ باید در زمان مجوز bind شود.

## مرز توقف

<code dir="ltr">WAIT_AT_RQ3_EXECUTION_AUTHORIZATION</code> — آموزش RQ‑۳ یا H1 را شروع نکنید.

</div>
