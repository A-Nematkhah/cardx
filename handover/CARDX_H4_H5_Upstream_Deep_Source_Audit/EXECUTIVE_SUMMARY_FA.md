# خلاصه اجرایی — ممیزی عمیق سورس بالادستی H4/H5

<div dir="rtl" lang="fa">

**مرز توقف:** `WAIT_AT_H4_H5_UPSTREAM_DEEP_SOURCE_AUDIT_REVIEW`

## حکم اصلی

ساده‌ترین سازوکار انتخابی اصلاح پاداش که با شواهد اجرایی موجود قابل دفاع است:

**دروازه تشخیصی سبک (taxonomy + شواهد اپیزود/تله‌متری) → حداکثر یک وصلهٔ تایپ‌شدهٔ محلی روی فرزند immutable → یادگیرندهٔ تازه برای فرزند + relabel اهداکنندهٔ منجمد → مقایسهٔ بودجهٔ برابر با ادامهٔ آموزش والد → انتخاب/رد/بازگشت به نسخهٔ منجمد قبلی.**

طراحی پیشنهادی فعلی H5 (از `FUTURE_H3_H5_INTERFACES.md` + الزامات مأموریت §10) باید **حفظ و فقط حداقلی اصلاح** شود؛ نه رد، نه گسترش تکاملی/درخت‌جستجو/VLM.

## یافته‌های کلیدی اکتساب

| هدف | وضعیت |
|---|---|
| A1 Diagnostic-Driven Refinement (2605.28918) | **PAPER_ONLY** — مکمل ادعا شده؛ مخزن عمومی تأییدنشده |
| A2 MLREF (2608.18827) | **PAPER_ONLY** — `daanpanis/MLRef` خالی و نامرتبط است |
| A3 R* (ICML 2025) | **PAPER_ONLY** — نویسنده/Awesome: Code Not found |
| A4 RDA | **رسمی جزئی**: `nitinkamra1992/reward-design-agent@0b5c2ed` — مثال پاداش + وبسایت MIT؛ چارچوب اجرایی کامل منتشر نشده |
| Priority B (CARD/Eureka/SD-KRE/URDP/Text2Reward/RF-Agent/LaRes/BPref) | پین‌ها محلی تأیید شدند؛ بدون به‌روزرسانی مخزن |
| اضافی | ORSO (بودجه/انتخاب آنلاین)، BIRD/ERA (بنچمارک غیررسمی IRD با پروتکل matched) |

**بسته H5 zip ذکرشده در مأموریت در کارپوشه یافت نشد.** طراحی H5 از `FUTURE_H3_H5_INTERFACES.md` + چک‌لیست §10 بازسازی شد و در `UNRESOLVED_SOURCE_GAPS.md` ثبت است.

## پاسخ به سؤال مرکزی H5

تقریباً هیچ پیاده‌سازی رسمی pinned، تصمیم صریح «ادامه آموزش همان پاداش در برابر اصلاح» را با **بودجهٔ کل برابر** در کد پیاده نکرده است.

- Eureka/CARD/SD-KRE/RF-Agent: زمان‌بندی تکرار ثابت یا بازخورد خطا/آمار → همیشه فرصت بازنویسی.
- Diagnostic paper (فقط مقاله): کنترل بودجهٔ برابر را گزارش می‌کند؛ در MiniGrid سخت اصلاح > آموزش طولانی؛ در Hopper ادامه آموزش برنده است.
- MLREF (مقاله): rollback روی **استخر ماژول پاداش**، نه لزوماً policy/optimizer/replay.
- LaRes: انتقال تجربه/برچسب چندپاداشی و elite nets — فرض متفاوت از فرزند typed تازه.
- PEBBLE: مدل پاداش یادگرفته + relabel + reset critic — با قرارداد immutable typed CARDX ناسازگار به‌عنوان الگو.

## توصیه معماری

**RETAIN + MINIMAL CORRECTIONS** (جزئیات در `RECOMMENDED_H5_ARCHITECTURAL_CORRECTIONS.md`).

نوآوری را ادعا نکنید؛ ترکیب «immutable typed child + equal-budget continuation + evidence-gated single local patch» نزدیک‌ترین شکاف علمی قابل آزمون است.

</div>
