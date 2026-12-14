# بستن نقض اعمال بودجه FRQ

<div dir="rtl" lang="fa">

**مرز:** <code dir="ltr">WAIT_AT_RQ2_FINAL_EXECUTION_AUTHORIZATION</code>

## علت ریشه‌ای

نقطهٔ ورود مهندسی با <code dir="ltr">shutil.rmtree(OUT)</code> دفتر <code dir="ltr">BudgetJournal</code> را قبل از retry پاک کرد و شمارنده‌ها صفر شدند. بررسی مجوز فقط وضعیت متنی <code dir="ltr">PROJECT_STATE</code> را می‌دید و مهر تجمعی نداشت. بنابراین همان مجوز کاربر دوباره سقف ۲۵۶ train را باز کرد (مجموع ۵۱۲).

<code dir="ltr">BudgetJournal</code> خودش تلاش ناموفق را شارژ می‌کند **اگر فایل journal حفظ شود**. اینجا journal عمداً پاک شد.

## آسیب‌پذیری RQ‑۲ تولید

پذیرش fresh فقط «خروجی استفاده‌نشده» را چک می‌کرد. حذف <code dir="ltr">runs/rq2/&lt;experiment&gt;/&lt;attempt&gt;</code> می‌توانست همان مجوز hash-bound را دوباره fresh کند. اکنون <code dir="ltr">AuthorizationLedger</code> بیرون از درخت attempt مهر می‌زند و حذف output کافی نیست.

## اصلاحات

- <code dir="ltr">cardx.resources.AuthorizationLedger</code>
- مهر در <code dir="ltr">admit_scout</code> برای fresh
- FRQ: ممنوعیت wipe/retry در حضور seal/durable_budget؛ journal بادوام

## آزمون آفلاین

- <code dir="ltr">test_scout_fresh_admission_seal_survives_output_deletion</code> — پاس
- <code dir="ltr">test_failed_attempt_consumes_budget_and_blocks_exhausted_retry</code> — پاس

## حسابداری تجمعی نهایی (بدون مجوز عطف‌به‌ماسبق)

| منبع | train | recon | development |
|---|---:|---:|---:|
| تلاش ۱ (بازسازی‌شده؛ journal پاک‌شده) | ۲۵۶ | ۴ | ۰ |
| تلاش ۲ (journal موجود) | ۲۵۶ | ۴ | ۱۵ |
| **جمع** | **۵۱۲** | **۸** | **۱۵** |
| سقف مجاز | ۲۵۶ | ۲۰۰ | ۲۰۰ |

مصرف مازاد train = ۲۵۶. عطف‌به‌ماسبق **نشده**. RQ‑۲ همچنان NOT_AUTHORIZED. پیشنهاد هویت تازه‌بند بازتولید شد.

شواهد تلاش‌ها: <code dir="ltr">preserved_attempts/</code>

</div>
