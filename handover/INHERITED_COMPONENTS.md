# Inherited source and attribution

MAP: 42 matched source/destination comparisons, 29 from immutable Git blobs and 13 from an uncommitted vendor input snapshot. Each recorded source hash and Git destination hash was independently verified. For the 13 RVO2 files, working-copy bytes match the source, while the destination Git hashes reflect LF normalization. Review the observation per path in [the recorded comparison](evidence/provenance_comparison.json). Additional mapping rows record what could be established for local glue and files with no mapped predecessor.

## تفصیل مستند در گزارش مبنا

### ۷. منشأ اجزا و تغییر رفتار

مقایسه از blobهای Git مرجع انجام شد. منبع بدون commit از نسخهٔ محلی Python-RVO2 استخراج شده و برای فایل‌های قابل‌مشاهده متن پس از یکسان‌سازی پایان سطر برابر بود. در CrowdNav بدنهٔ AST توابع `reset`، `step` و `calc_reward` و بدنهٔ `ORCA.predict` برابر است. `observation.py` و چند utility بایت‌به‌بایت برابرند. بخش‌هایی از simulator برای importهای محلی و مسیر headless سازگار شدند. آداپتور Native، هستهٔ checkpoint، استنتاج بذر، کامپایلر عددی و آرشیو از CARD++ آمده‌اند. CLI، تنظیمات مستقل، runner، رسیدها، ساخت wheel و تست‌های سطح foundation در این مخزن یکپارچه شده‌اند. ارزیاب از pilot پیشین اقتباس شده و شمارهٔ case و هش‌های آغاز را افزوده است. [مقایسهٔ منبع](evidence/provenance_comparison.json) · [تغییرات](BEHAVIORAL_CHANGES.md)

مهاجرت فقط اجزای لازم H10 را بسته‌بندی کرده است. ساختار فعلی خطوط آزمایش CARD++، PPO، CLIهای gateها، انتخاب‌گر پاداش، مجموعه‌داده‌ها، checkpointهای تاریخی، backends مدل و شبکهٔ attention/prediction را در بر نمی‌گیرد. شواهد موجود انگیزهٔ کامل همهٔ حذف‌ها را ثبت نکرده‌اند. اعلان MIT شبیه‌ساز و Apache 2.0 بومی نگه داشته شد. فهرست Git مرجع مجوز سراسری CARD++ نشان نداد. بسته محلی برای تحویل به مالک منبع آماده است و دامنهٔ حق بازتوزیع عمومی بخش‌های CARD++ در این ممیزی احراز نشده است. [ثبت منشأ](COMPONENT_PROVENANCE.csv) · [اعلان CrowdNav](source/LICENSE-CrowdNav.txt) · [اعلان RVO2](source/vendor/python-rvo2/LICENSE)
