# CARD-X — گزارش علمی RQ‑۳ (Reward B، ۳۰۰k)

<div dir="rtl" lang="fa">

## حکم

اجرای RQ‑۳ کامل شد. صفحهٔ اکتشافی PROMISING: **PASS**
(9/۲۰ clean، 3/۲۰ unsafe).
مقایسه با Reward A **unpaired و اکتشافی** است؛ برتری علّی ادعا نمی‌شود.

## هویت

- پاداش: <code dir="ltr">fixed_task_v0__progress_clip025_clearance025_v0</code>
- SHA: <code dir="ltr">24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3</code>
- seeds: network <code dir="ltr">14001</code>، learner <code dir="ltr">14002</code>، env <code dir="ltr">2500000</code>
- خروجی: <code dir="ltr">runs/rq3/scout/attempt-reward-b-unpaired</code>

## منحنی یادگیری (B)

| گام | clean | unsafe | progress | clearance | timeout |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 50000 | 0.05 | 0.40 | 0.347 | 0.154 | 0.55 |
| 100000 | 0.20 | 0.35 | 0.508 | 0.174 | 0.45 |
| 150000 | 0.30 | 0.25 | 0.645 | 0.465 | 0.45 |
| 200000 | 0.35 | 0.25 | 0.633 | 0.453 | 0.40 |
| 250000 | 0.25 | 0.25 | 0.615 | 0.448 | 0.50 |
| 300000 | 0.45 | 0.15 | 0.651 | 0.390 | 0.40 |

## تشخیص clearance (آرشیو آموزشی B)

- سهم غیرصفر: 0.0082
- میانگین / مجموع: -0.000859 / -257.597
- میانگین غیرصفرها: -0.10479941236258368
- سهم تخفیف‌خورده (γ=۰٫۹۹): -162.670
- نسبت به \|progress\|: 0.0032
- دور شدن از هدف: 0.3875
- کنش نزدیک صفر: 0.0000

این‌ها مشاهده‌اند نه تبیین علّی. فعالیت کم clearance لزوماً به معنای بی‌اثر بودن یا برتری/ضعف نیست.

## مقایسه با Reward A (۳۰۰k)

- A: 13/۲۰ clean، 3/۲۰ unsafe
- B: 9/۲۰ clean، 3/۲۰ unsafe
- جزئیات: <code dir="ltr">REWARD_A_B_COMPARISON.md</code>

## منابع

- train/dev/recon: {'train_probe': 300000, 'development': 15364, 'reconstruction': 10}
- wall: 6126.3s
- peak RSS: 2226675712

## مرز توقف

<code dir="ltr">WAIT_AT_RQ3_SCIENTIFIC_REVIEW_BOUNDARY</code>
H1 / Shared / Phase 4 / صرفه‌جویی محاسباتی شروع نشده‌اند.

</div>
