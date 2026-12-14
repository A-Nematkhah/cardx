# تاریخچهٔ Cursor و مرزهای هویت

| توالی | فعالیت و شاهد |
|---|---|
| ۸ دسامبر، ۱۰:۴۱ تهران | 0325259 و 1c2720e پایهٔ مستقل، خط‌پایان و provenance |
| ۸ دسامبر، ۱۱:۵۲ | 654444deed367eb210d9f5d6c185aa745d1b80a3 baseline گزارش انتقال Codex→Cursor و Vanilla v0.2 |
| ۸ دسامبر، ۱۵:۴۳ | dab22545b2a6da12923f89c75d1ae71a94d19df1 آخرین commit و مرز تثبیت Phase 1. این commit بخش مهمی از تغییرات پس از handover را دارد |
| پس از Phase 1 | Phase 2A، 2A.2، کاتالوگ 2B و audit upstream در handover/phase_02* و phase_03a |
| Phase 3B و 3C.1 | پیاده‌سازی بانک، cache، sampler و adapter. سپس smoke، آزمون بازیابی، donor و چهار بازوی ۲۵k، تلاش ناموفق و ادامه |
| تشخیص پس از 3C.1 و RQ‑0/0.1 | تشخیص اهداف کنترل، truth table، تفکیک Done از Unsafe و طراحی تراکنش، سپس پذیرش طراحی. snapshot دقیق canonical پیش از RQ‑0 موجود نیست |
| ۹ دسامبر، پیش از ۱۰:۲۹ | پیاده‌سازی RQ‑1، اصلاح دامنهٔ پذیرش Shared و ادامهٔ دقیق standalone بسته A. رسید acceptance اصلاح‌شده ساعت ۱۰:۱۹ است |
| ۹ دسامبر، ۱۰:۳۶ تا ۱۰:۴۸ | freeze مجزا درج شد و runner با seed 13 شروع شد. حین بازبینی آرشیو از ۱۰k به ۲۰k رسید و در ۳۰k با WinError 5 متوقف شد |
| ۹ دسامبر، پس از توقف | Cursor هویت runner را زیر تنظیمات قطعی ساخت، سیاست ۱۰k recovery اضافه کرد، retry جایگزینی فایل را افزود و وضعیت را به NO_GO ناقص برد. این تغییرات جزو اجرای تاریخیِ شکست‌خورده نبودند |

branch آغاز ممیزی feature/vanilla-reward-discovery روی dab2254 بود. main روی 1c2720e و tag foundation-v0.1 روی همان commit است. فایل‌های جدید Phase 2 تا RQ‑2 و تغییرات tracked در working tree وجود داشتند. INITIAL_GIT_STATUS.txt شامل فهرست کامل اولیه است. هویت package در Native و پایلوت 3C.1 به ترتیب f3f23080… و 88839f14… بود. هویت اجرای RQ‑2 برابر ac0d9e6e… است و با بازسازی digest منبع اولیه مطابقت دارد. هویت‌های اجرایی در JSONهای مستقل ثبت شده‌اند.

[تحویل Codex→Cursor](../../research/agent_context/HANDOVER_CODEX_TO_CURSOR_FA.md) · [فهرست Git اولیه](INITIAL_GIT_STATUS.txt) · [تغییرات tracked](TRACKED_CURSOR_SOURCE_DIFF.patch) · [هویت‌ها](SOURCE_CHANGE_MANIFEST.json)
