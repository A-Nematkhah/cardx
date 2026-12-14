# شواهد AuthorizationLedger (پس از ZIP قبلی)

<div dir="rtl" lang="fa">

**مرز:** <code dir="ltr">WAIT_AT_RQ2_FINAL_EXECUTION_AUTHORIZATION</code>  
صلاحیت runtime تکرار نشد. تعامل شبیه‌ساز تازه اجرا نشد. مازاد ۲۵۶ عطف‌به‌ماسبق نشد.

## ۱) Diff منبع مرتبط

### <code dir="ltr">src/cardx/resources.py</code> — کلاس جدید

افزوده شده: <code dir="ltr">AuthorizationLedger</code> با <code dir="ltr">require_unused</code> / <code dir="ltr">seal_open</code> تحت <code dir="ltr">writer_lock</code> + append/fsync.

SHA-256 فعلی: <code dir="ltr">570ee4df04730ec567beb348c5d4076f11643d68cf444eb8d0b0493256810743</code>

### <code dir="ltr">src/cardx/scout.py</code> — پذیرش

- مسیر ledger: <code dir="ltr">authorization_ledger(root)</code>
- fresh: پس از اعتبارسنجی هویت، <code dir="ltr">ledger.seal_open(...)</code> قبل از هر spend
- resume: نیازمند مهر موجود؛ سپس <code dir="ltr">BudgetJournal(... create=False).snapshot()</code> و <code dir="ltr">check_budget</code> روی remaining

SHA-256 فعلی: <code dir="ltr">b3205c0c9914fe63e2dc03433acd7dbc3c79635ef292f6764e731932a58fe49c</code>

### <code dir="ltr">scripts/run_final_standalone_qualification.py</code> — ورود مهندسی

- <code dir="ltr">AUTH_LEDGER = .../authorization_ledger/seals.jsonl</code>
- <code dir="ltr">DURABLE_BUDGET = .../durable_budget</code>
- اگر seal یا durable_budget موجود باشد → <code dir="ltr">PermissionError</code> (بدون wipe)
- فقط <code dir="ltr">evidence/</code> قابل پاک‌سازی است؛ ledger/durable نه
- journal کودکان روی <code dir="ltr">DURABLE_BUDGET</code>

SHA-256 فعلی: <code dir="ltr">5d23a6f9700a20299a80d76e6d9b837ad4a8997fdc381499d63553cb5aff7858</code>

## ۲) مکان پایدار ledger و استقلال از حذف attempt

| نقش | مسیر |
|---|---|
| RQ‑۲ تولید | <code dir="ltr">&lt;repo&gt;/runs/rq2/.authorization_ledger/seals.jsonl</code> |
| FRQ مهندسی | <code dir="ltr">handover/cursor_final_runtime_qualification/authorization_ledger/seals.jsonl</code> |

درخت attempt: <code dir="ltr">runs/rq2/&lt;experiment&gt;/&lt;attempt&gt;/</code>  
حذف این درخت مهر را پاک نمی‌کند. تست حذف output + fresh مجدد → رد.

## ۳) اتمی‌بودن و جلوگیری از fresh تکراری

- <code dir="ltr">seal_open</code>: داخل <code dir="ltr">writer_lock(parent)</code> → <code dir="ltr">require_unused</code> → append + flush + fsync
- قفل غیرمسدودکنندهٔ یک‌نوبتی؛ تداخل همزمان دوم در حین قفل → شکست قفل/رد (آزمون استرس چندفرایندی اختصاصی نوشته نشده؛ پوشش همزمانی = قفل فایل موجود)
- شواهد ترتیبی: fresh → حذف output → fresh دوم = <code dir="ltr">PermissionError: already sealed</code> (پاس)
- double <code dir="ltr">seal_open</code> همان digest = رد (پاس)

## ۴) Resume و مصرف تجمعی

<code dir="ltr">test_scout_admission_positive_and_explicit_resume</code> (پاس در همین نشست، همراه دو تست جدید):

- fresh مهر می‌زند
- ۱۰٬۰۰۰ <code dir="ltr">train_probe</code> در journal attempt شارژ و settle می‌شود
- resume پذیرفته می‌شود و از همان <code dir="ltr">BudgetJournal</code> با <code dir="ltr">create=False</code> remaining را می‌خواند
- fresh دوم در حضور output رد می‌شود

## ۵) دو تست جدید — نام، assert، نتیجه

| تست | assertهای کلیدی | نتیجه |
|---|---|---|
| <code dir="ltr">test_scout_fresh_admission_seal_survives_output_deletion</code> | پس از <code dir="ltr">rmtree(admission.root)</code>، fresh دوم با <code dir="ltr">match="already sealed"</code> | **۲ پاس در اجرای مجدد ۱۴۰۹-۱۲-۰۹؛ مجموعه ۳ تست مرتبط پاس** |
| <code dir="ltr">test_failed_attempt_consumes_budget_and_blocks_exhausted_retry</code> | پس از failure: <code dir="ltr">attempted==7</code>, <code dir="ltr">remaining==3</code>؛ reserve کامل مجدد → <code dir="ltr">BudgetExceeded</code>؛ double seal → <code dir="ltr">already sealed</code> | **پاس** |

اجرای تأیید: <code dir="ltr">3 passed</code> (دو تست بالا + resume مثبت).

## ۶) رد مجوز مهندسی خسته‌شده

فراخوانی مجدد <code dir="ltr">run_parent()</code> روی درخت فعلی:

<code dir="ltr">PermissionError: Prior FRQ authorization seal or durable budget exists; wipe/retry under same auth denied</code>

مهر زنده:

<code dir="ltr">handover/cursor_final_runtime_qualification/authorization_ledger/seals.jsonl</code>  
<code dir="ltr">EXHAUSTED.json</code>: <code dir="ltr">cumulative_train_probe=512</code>, <code dir="ltr">EXHAUSTED_NOT_RETROACTIVELY_AUTHORIZED</code>

## ۷) عدم تغییر قرارداد علمی

مقایسهٔ هش فایل‌های علمی نسبت به ادغام Codex (بدون تغییر معنایی در این اصلاح):

| فایل | SHA-256 | تغییر در اصلاح ledger؟ |
|---|---|---|
| <code dir="ltr">run.py</code> | <code dir="ltr">8c137ac1…</code> | خیر |
| <code dir="ltr">checkpoint.py</code> | <code dir="ltr">f7fe0e65…</code> | خیر |
| <code dir="ltr">learner.py</code> | <code dir="ltr">00d80254…</code> | خیر |
| <code dir="ltr">evaluation.py</code> | <code dir="ltr">2b861b11…</code> | خیر |
| <code dir="ltr">event_reward.py</code> | <code dir="ltr">6c359048…</code> | خیر |
| <code dir="ltr">environment.py</code> | <code dir="ltr">80d979a7…</code> | خیر |
| <code dir="ltr">run_rq2_300k_scout.py</code> | <code dir="ltr">dcad42cb…</code> | فقط اصلاح scratch قبلی؛ نه ledger |

اصلاح ledger فقط پذیرش/مهر منابع است؛ SAC، پاداش، دینامیک شبیه‌ساز، RNG و معنای ارزیابی علمی را تغییر نمی‌دهد.

## ۸) پیشنهاد بازتولیدشده RQ‑۲

فایل کامل: <code dir="ltr">handover/cursor_final_runtime_qualification/RQ2_FINAL_AUTHORIZATION_PROPOSAL.json</code>

- <code dir="ltr">status</code>: <code dir="ltr">UNAPPROVED_PROPOSAL</code> / <code dir="ltr">rq2_execution_authorized: false</code>
- <code dir="ltr">runner_sha256</code>: <code dir="ltr">dcad42cbba2f5a6aacf741bd21ad6752f87cc7c9df388241126ea5054256f252</code>
- <code dir="ltr">src/cardx/scout.py</code>: <code dir="ltr">b3205c0c9914fe63e2dc03433acd7dbc3c79635ef292f6764e731932a58fe49c</code>
- <code dir="ltr">src/cardx/resources.py</code>: <code dir="ltr">570ee4df04730ec567beb348c5d4076f11643d68cf444eb8d0b0493256810743</code>
- <code dir="ltr">runtime_source_sha256</code>: <code dir="ltr">bd304bee3155d073c46c691ef05af08fa7ca3c5c283d4325bf5d31d56f09d905</code> (تأیید تطبیق مجدد با منبع جاری: true)
- <code dir="ltr">reward_sha256</code>: <code dir="ltr">7544cdd4…ce351809</code> (مرجع بدون تغییر)
- <code dir="ltr">frq_excess_not_retroactively_authorized</code>: true

## ۹) حسابداری تجمعی نهایی

| منبع | train | recon | development | نوع شواهد |
|---|---:|---:|---:|---|
| تلاش ۱ (شکست هویت ارزیابی) | ۲۵۶ | ۴ | ۰ | **بازسازی‌شده** از stdout/parent (journal با rmtree پاک شد) |
| تلاش ۲ (موفق) | ۲۵۶ | ۴ | ۱۵ | **اندازه‌گیری مستقیم** <code dir="ltr">evidence/budget/attempts.jsonl</code> |
| **جمع** | **۵۱۲** | **۸** | **۱۵** | |
| سقف مجاز | ۲۵۶ | ۲۰۰ | ۲۰۰ | |
| مازاد غیرمجاز train | **۲۵۶** | — | — | عطف‌به‌ماسبق **نشده** |

مصرف تاریخی مهندسی ۵۱۲ و مازاد ۲۵۶ حفظ شده‌اند.

## نقص باقی‌مانده؟

نقص اعمال بودجهٔ گزارش‌شده اصلاح و با آزمون آفلاین پوشش داده شد. آزمون استرس همزمانی چندفرایندی جداگانه وجود ندارد؛ این محدودیت شواهد است نه نقص بازِ پذیرش تک‌نخی تحت قفل. RQ‑۲ همچنان NOT_AUTHORIZED.

</div>
