<div dir="rtl" lang="fa">

# گزارش نهایی Phase 3B — صلاحیت مهندسی Shared Experience

## خلاصه
شکاف صلاحیت چک‌پوینت بسته شد: ادامهٔ دقیق end-to-end با `SharedReplayBuffer` در برابر آموزش پیوسته **برابر** بود (`final_equal=true`). نمونه‌های shared پس از بازیابی دوباره به گرادیان رسیدند. صلاحیت علمی H1 همچنان **NOT_VERIFIED** است و صرفه‌جویی محاسباتی ادعا نمی‌شود.

## آنچه قبلاً GO_UNIT_SIDECAR نشان می‌داد
فقط بازیابی sidecar روی بافر مصنوعی/FlatEnv (RNG و کش)، بدون قرارداد کامل pilot CrowdNav (مدل، replay، شبیه‌ساز، بازاتصال donor).

## صلاحیت E2E (افزوده)
- آموزش پیوسته در برابر قطع → `save_checkpoint` + sidecar(+SHA256) → خاتمهٔ فرایند → `restore_shared_checkpoint` → ادامه تا همان افق.
- برابری: پارامترهای Actor/Critic/Target، optimizer، آنتروپی، replay آنلاین، هویت بانک، برچسب پاداش، RNG نمونه‌بردار، هویت transitionهای نمونه‌شده، وضعیت شبیه‌ساز، RNGهای Python/NumPy/Torch، شمارندهٔ به‌روزرسانی.
- رد: sidecar گم‌شده/خراب، donor ناسازگار، bank unbound بدون fallback خاموش.

## نقص‌های رفع‌شده در همین مرحله
1. `RelabelCache` غیرقابل pickle بود و ذخیرهٔ چک‌پوینت را می‌شکست.
2. آرایه‌های donor از `replay.pkl.gz` خارج شدند؛ بازیابی نیازمند `rebind_donor` است.
3. `shared_ratio>0` بدون bank دیگر به own-only سقوط خاموش نمی‌کند.
4. یکپارچگی sidecar با فایل `.sha256` (چون `pickle.load` بایت‌های انتهایی را نادیده می‌گیرد).

## منابع (دفترکل تجمعی؛ صفر نشده)
| bucket | attempted تقریبی |
| --- | ---: |
| train_probe | 704 |
| reconstruction | 66 |
| development | 0 |
باقیمانده تقریبی: train 1344 / recon 934 از سقف ۲۰۴۸ / ۱۰۰۰.

## احکام جداگانه

| محور | حکم |
| --- | --- |
| بانک تجربه | **GO** |
| برچسب‌گذاری پاداش | **GO** |
| یکپارچه‌سازی نمونه‌برداری SAC | **GO** |
| برابری ratio=0 | **GO** |
| چک‌پوینت و بازیابی | **GO_E2E_EXACT_CONTINUATION** (ارتقا از GO_UNIT_SIDECAR) |
| حسابداری منابع | **GO** |
| رگرسیون موجود | **GO** |
| آمادگی علمی H1 / Phase 3C | **NOT_VERIFIED** / **NOT_AUTHORIZED** |

## Phase 3C
پیشنهاد به‌روز شد: افق اولیهٔ علمی **۲۵k** (نه ۱۰k)؛ مقایسهٔ matched-fresh در برابر matched-total-cost جدا؛ پاداش‌های goal/safety؛ اجرا نشده.

ZIP: `handover/phase_03b/CARDX_Phase_03B_Review.zip`

</div>
