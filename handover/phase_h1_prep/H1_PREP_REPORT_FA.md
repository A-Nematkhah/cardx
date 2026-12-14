# CARD-X — پذیرش RQ‑۳ و آماده‌سازی H1 (Shared Experience)

<div dir="rtl" lang="fa">

## حکم

RQ‑۳ به‌عنوان <code dir="ltr">GO_EXPLORATORY_PROMISING</code> برای یادگیری‌پذیری مشاهده‌شدهٔ Reward B پذیرفته شد. Reward A و B هر دو مرجع منجمدند. مقایسهٔ A/B در سطح آموزش unpaired و اکتشافی است؛ علّیت clearance ادعا نمی‌شود. H1 و صرفه‌جویی محاسباتی همچنان <code dir="ltr">NOT_VERIFIED</code> هستند. توقف: <code dir="ltr">WAIT_AT_H1_SHARED_RUNTIME_AUTHORIZATION</code>.

## ۱) پذیرش RQ‑۳ و محدودیت حسابداری منابع

| پاداش | clean@۳۰۰k | unsafe@۳۰۰k |
| --- | ---: | ---: |
| A (RQ‑۲) | ۱۳/۲۰ | ۳/۲۰ |
| B (RQ‑۳) | ۹/۲۰ | ۳/۲۰ |

- بازبینی مستقل: ZIP CRC، ۱۲۰ رکورد ارزیابی، سناریو/هش توسعهٔ مشترک، صفر mismatch روی ۱۰k گذار — پذیرفته شد.
- ZIP بررسی قبلاً فاقد مانیفست جامع SHA‑۲۵۶ بود؛ مانیفست شواهد این بسته در <code dir="ltr">SHA256_MANIFEST.json</code> تکمیل می‌شود.
- هیچ‌کدام از آزمایش‌های تکمیل‌شده بازاجرا نمی‌شوند؛ Reward C / تیون ضریب clearance ممنوع.

### حسابداری فیزیکی RQ‑۳

وضعیت: <code dir="ltr">RQ3_PHYSICAL_COST_NOT_FULLY_VERIFIED</code>

- ۳۰۰٬۰۰۰ تعامل آموزشی ثبت و settle شده.
- سگمنت اول پس از Kill با رسیدهای ماندگار آرشیو/ارزیابی settle شد؛ wall/CPU اول **تقریبی بازسازی‌شده** (~۳۰۰۰s) است نه اندازه‌گیری فرایند.
- سگمنت دوم wall/CPU **اندازه‌گیری‌شده** (~۳۱۲۶s).
- مجموع شمارنده‌های update سگمنت‌ها: ۲۹۹٬۹۰۰.
- فیلد <code dir="ltr">updates_completed</code> در پروفایل قبلی فقط updateهای سگمنت دوم بود؛ اصطلاحات در <code dir="ltr">RESOURCE_PROFILE.csv</code> و <code dir="ltr">RQ3_RESOURCE_ACCOUNTING.json</code> اصلاح شد.
- کار فیزیکی commit‌نشده بین آخرین چک‌پوینت و Kill با لاگ‌های موجود **کران‌پذیر نیست**؛ ساخته‌سازی نمی‌شود.
- نتایج ارزیابی به‌خاطر شکاف هزینه باطل نمی‌شوند. هزینهٔ بازسازی‌شده شاهد صرفه‌جویی نیست.

## ۲) سازگاری بانک اهداکننده و relabel

منبع: آرشیو کامل RQ‑۲ (<code dir="ltr">300000</code> گذار).

- زنجیرهٔ shard و گام‌ها پیوسته؛ semantics رویداد، ابعاد obs/act، collision/overlap، timeout/truncated، فقط training — تأیید شد.
- <code dir="ltr">expected_source_identity</code> به هویت تاریخی خود آرشیو (Reward A) bind شد؛ تفاوت <code dir="ltr">runtime_source</code> زنده (پشتیبانی Reward B) نادیده گرفته نشد بلکه به‌عنوان سازگاری صریح schema/env/رویداد مستند شد.
- Relabel با composer منجمد B: finite؛ تقدم fixed-task؛ cache متمایز از A؛ parity float32 پاداش A با <code dir="ltr">sac_reward</code> ذخیره‌شده روی نمونهٔ ۲۰۰۰تایی پاس.
- هزینهٔ آفلاین تقریبی: ساخت بانک ~۳٫۸s؛ relabel کامل B ~۱۱٫۵s؛ حافظهٔ آرایه‌ها ~۰٫۲۷ GiB.
- آمار پاداش آرشیو پیش‌بینی کیفیت سیاست گیرنده نیست.

شواهد: <code dir="ltr">DONOR_COMPATIBILITY_VERIFICATION.json</code>

## ۳) باقی‌ماندهٔ بلوکرهای Shared

آفلاین/فیسچر: مسیر صفر-اشتراک، batch مختلط ۵۰/۵۰، ماسک truncated، bind digest اهداکننده — OK. مارکر کامل بودن چک‌پوینت Shared فیلدهای هویت علمی بیشتری را ثبت می‌کند.

هنوز باز:

1. برابری ادامهٔ دقیق Shared با شبیه‌ساز  
2. حسابداری منابع فرایند فرزند در مسیر Shared  
3. چک‌پوینت‌های ناقص تاریخی ۳C.1 (تعمیرنشده)

## ۴) درخواست حداقل صلاحیت Runtime Shared

<code dir="ltr">SHARED_RUNTIME_QUALIFICATION_REQUEST.json</code> — هنوز <code dir="ltr">NOT_AUTHORIZED</code>؛ تحت این دستور اجرا نمی‌شود. افق پیشنهادی بسیار کوچک (مثلاً ۲۵۶ train) با دو بازوی uninterrupted / interrupted-resume.

## ۵) پروتکل آزمایشی H1 (matched)

<code dir="ltr">H1_MATCHED_PROTOCOL_PROPOSAL.json</code>

- کنترل: SAC تازه، Reward B، بدون اشتراک  
- درمان: SAC تازه، Reward B، ۵۰٪ donor / ۵۰٪ online از بانک A→B  
- matched seeds/reservation/SAC؛ بدون انتقال Actor/Critic/optimizer؛ بدون تخصیص تطبیقی  
- RQ‑۳ را به‌عنوان کنترل matched بازتعریف نکنید  
- افق اکتشافی حداکثر ۳۰۰k در هر بازو؛ اهداف کیفیت از پیش اعلام‌شده (صفحهٔ PROMISING و تعریف cost-to-quality)

## ۶) طراحی حسابداری هزینه

- **افزایشی** (مشروط به وجود donor): تعامل تازه، update، wall/CPU، ارزیابی، سربار چک‌پوینت/کش، شکست‌ها  
- **سرتاسری کشف پاداش**: ساخت/relabel donor + هر دو بازو + صلاحیت runtime + شکست‌ها  
- صرفه‌جویی فقط با حسابداری کامل و تطبیق کیفیت ازپیش‌اعلام‌شده قابل ادعا است — فعلاً NOT_VERIFIED

## ۷) سقف منابع پیشنهادی (جداگانه، غیرمجاز)

| بسته | train | development | reconstruction | wall |
| --- | ---: | ---: | ---: | ---: |
| Shared runtime qual | ۲۵۶ | ۰ | ۱۲۸ | ۲۰ دقیقه |
| H1 matched (هر دو بازو) | ۶۰۰٬۰۰۰ | ۴۸٬۰۰۰ | ۴٬۰۰۰ | ۴۸۰ دقیقه |

LLM / held-out / هزینهٔ مالی: صفر.

## مرز توقف

<code dir="ltr">WAIT_AT_H1_SHARED_RUNTIME_AUTHORIZATION</code>  
آموزش، صلاحیت runtime Shared، یا H1 علمی را خودکار شروع نکنید.

</div>
