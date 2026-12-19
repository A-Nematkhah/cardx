# دفتر تصمیم‌های CARD-X

## P00-01 — مبنای مهندسی آفلاین | GO

دامنهٔ حکم، Vanilla v0.2 با Mock، H10، SB3 SAC و CPU، دو نامزد و توسعهٔ محدود است. هویت runtime اجرای رسمی مطابق نصب فعلی است. هر ۲۳ تست قبول شدند. اجرای کامل رسمی، اثبات بازخورد دقیق و بازپخش آفلاین پاداش در ممیزی خواندنی بررسی شدند. تکرار smoke با همان پروتکل در مقایسه با استفاده از شواهد هم‌هویت هزینهٔ اضافی داشت. ریسک خارج از حکم شامل restore بین ماشین‌ها و شکست در میانهٔ انتشار checkpoint است. [گزارش پذیرش](../../handover/phase_00/PHASE_00_REPORT_FA.md)

## P00-02 — LLM واقعی | NOT_VERIFIED

سازگاری client با response fixture، timeout و جلوگیری از ارسال مجدد مبهم تأیید شد. آزمون واقعی به authorization و سقف صریح نیاز دارد. در این مرز، بررسی offline مسیرِ منتخب بود و API مصرف نشد. ریسک باقیمانده شامل متادیتای توکن، رفتار مدل، دسترسی و هزینه است. [مسیر LLM](../../src/cardx/llm.py)

## P00-03 — هزینه و وقفه | CONDITIONAL GO

برای smoke، جمع رسیدها و گام‌های آرشیو سازگارند. توقف کنترل‌شده و بازسازی هم‌پاداش دقیق تأیید شد. آغاز benchmark مرحلهٔ بعد به شمارش تلاش ناقص، اندازه‌گیری RSS و I/O و آزمون hard-crash وابسته است. تغییر checkpoint یا حذف فایل‌های قدیمی در این بررسی برای حفظ قابلیت بازیابی انجام نشد. [ثبت اندازه‌گیری](RESOURCE_LEDGER.jsonl) · [گزارش فنی](../../handover/phase_00/TECHNICAL_VERIFICATION.md)

## P00-04 — مبنای علمی | NO-GO

Smoke ابزار را راستی‌آزمایی کرده است. هیچ سیاست موفقی در چهار اپیزود توسعهٔ دو پاداش دیده نشد. اندازهٔ نمونه هیچ فرضیهٔ ایمنی، بازده هزینه یا کیفیت را تأیید نمی‌کند. کنترل Native در افق و seedهای همسان ضروری است. در این مرحله آستانهٔ قبولی توسعه معادل قید آماری یا ایمنی فعال قرار داده نشد. [طرح جامع، بخش ارزیابی و تصمیم](MASTER_IMPLEMENTATION_PLAN.md)

## P00-05 — مرز فاز | WAITING_FOR_USER_APPROVAL

فاز صفر برای بازبینی تحویل شد. Phase 1 تنها درخواست بعدی است و اجرای آن به مجوز کاربر نیاز دارد. دامنهٔ پیشنهادی، طراحی و پیاده‌سازی زیرساخت مقایسه و آزمون‌های محدود CPU است. Git refs موجود حفظ شده‌اند و بستهٔ content-addressed نقش snapshot را دارد. [دستور بعدی](NEXT_ACTION.md)

## Permanent upstream research library

Use `D:\Thesis\Implementation\cardx_upstream\REPOSITORY_INDEX.csv` to resolve paper identity, source evidence, the reviewed path and
the local commit before citing or adapting code. See the [upstream research
register](UPSTREAM_RESEARCH_REGISTER.md) for phase-specific pointers. The source
audit still needs the actual paths, effective settings, license scope and
deviations for the component being evaluated.


## P01-01 — زیرساخت مهندسی CPU | GO_BOUNDED_CPU_CONTRACT

تطبیق Native و Vanilla، آزمون‌های بودجه و قطع فرایند و parity مسیر فقط‌سیاست در محدودهٔ مصوب تأیید شدند. مدل‌های بلندمدت و قابلیت تحمل خرابی سخت‌افزار خارج از شاهدند. تکیه بر سوابق Phase 0، اجرای دوبارهٔ smoke را حذف کرد. [شواهد](../../handover/phase_01/PHASE_01_VERIFICATION.json)

## P01-02 — آمادگی علمی و LLM | NO-GO / NOT_VERIFIED

Phase 1 رفتار علمی و قرارداد ثبت را ثابت کرد. نتیجهٔ یادگیری Native در افق اصلی، ایمنی آماری یا مزیت هزینه اخذ نشده است. اتصال زندهٔ ارائه‌دهنده همچنان بررسی نشده است.

## P01-03 — مرز پذیرش | ACCEPTED → Phase 2A AUTHORIZED

کاربر onboarding Codex→Cursor و صلاحیت مهندسی Phase 1 را در محدودهٔ CPU تک‌محیطی تأیید کرد. صلاحیت علمی Native همچنان NO-GO/تأییدنشده است. ایمنی آماری، صرفه‌جویی محاسباتی و LLM واقعی unverified/NO-GO مانده‌اند. تنها Phase 2A با سقف‌های سخت مصوب مجاز شد؛ 2B و Phase 3+ مجاز نیستند. آستانه‌های تأییدی نهایی freeze نشدند. [پیشنهاد Phase 2](../../handover/phase_01/PHASE_02_PROPOSAL.md) · [وضعیت زنده](PROJECT_STATE.json)

## P02A-00 — پایدارسازی مخزن | GO (local snapshot)

درخت کاری Phase 1 و دانش‌پایهٔ agent با commit محلی `dab22545b2a6da12923f89c75d1ae71a94d19df1` ثبت شد. هویت اجرایی با `SOURCE_SNAPSHOT.json` فاز ۱ تطبیق داده می‌شود؛ commit مستندات به‌تنهایی شواهد تاریخی را باطل نمی‌کند. فایل‌های حساس، venv، checkpointهای حجیم و تغییرات نامرتبط commit نشدند. remote push انجام نشد.

## P02A-01 — پایلوت Native اکتشافی | PARTIAL / NO-GO complete pilot

اجرا تا ۵٬۰۰۰ گام با checkpoint و آرشیو گذار معتبر متوقف شد (سقف دیوارزمانی). هیچ مرز ارزیابی مقرر لمس نشد. ادعای صلاحیت علمی Native یا تکمیل ۱۰۰k ممنوع است. ادامه نیازمند مجوز جدا و تقویت نگهبان زمان است. [گزارش](../../handover/phase_02/PHASE_02_REPORT_FA.md) · [پیشنهاد ادامه](../../handover/phase_02/CONTINUATION_PROPOSAL.md)

## P02A-02 — ادامهٔ محدود Native | AUTHORIZED

کاربر با دستور CONTINUE ادامه از checkpoint ۵k را مجاز کرد. سقف دیوارزمانی جدید ۱۲۰ دقیقه؛ شمارنده‌های تعاملی ریست نمی‌شوند؛ پروتکل علمی تغییر نمی‌کند.

## P02A-03 — توقف ادامه به‌خاطر reconstruction | BLOCKED

ادامه تا ۲۱k با ارزیابی ۱۰k انجام شد. بودجهٔ ۱۰۰۰گامی بازسازی تمام شد (هزینهٔ restore مکرر قطعات ۱k). افزایش سقف بدون مجوز کاربر انجام نشد.

## P02A-04 — تکمیل افق Native ۱۰۰k | GO اجرا / NO-GO علمی

ادامه از ۲۱k با سقف reconstruction=۲۰۰۰ و قطعات ارزیابی‌محور به ۱۰۰k رسید. ارزیابی‌های ۱۰–۱۰۰k موجودند. صلاحیت علمی/ایمنی/صرفه‌جویی همچنان NO-GO. [گزارش](../../handover/phase_02/PHASE_02_REPORT_FA.md)

## P02A-05 — بازبینی علمی Phase 2A | REVIEW COMPLETE

افق ۱۰۰k و ارزیابی‌های مقرر بررسی شدند. صلاحیت علمی NO-GO به‌خاطر تک‌seed و کمبود استقلال آماری است (نه صرفاً عدم یادگیری). توصیهٔ بعدی: seed مستقل دوم Native. [بازبینی](../../handover/phase_02/PHASE_02_SCIENTIFIC_REVIEW_FA.md)

## P02A2-01 — تکثیر Native seed2 | GO مهندسی / NO-GO علمی

Seed2 از صفر تا ۱۰۰k تکمیل شد. SR@100k: 0.40 در برابر 0.30. صلاحیت علمی/ایمنی NO-GO. تمدید خودکار توصیه نشد.

## P02B-00 — کاتالوگ پاداش آفلاین | GO_OFFLINE

کاتالوگ بدون آموزش RL جدید.

## P03A-00 — ممیزی بالادستی | GO_AUDIT_ONLY

LaRes/PEBBLE/RLPD ممیزی شد؛ پیاده‌سازی SEE انجام نشد.

## P03B-01 — Shared Experience Engine | GO مهندسی / H1 NOT_VERIFIED

پیاده‌سازی حداقلی بانک/relabel/adapter و دود A/B (۲۵۶ گام) تکمیل شد. به‌روزرسانی گرادیان برابر؛ نمونه‌های shared وارد train شدند. آزمایش علمی 3C اجرا نشد. [گزارش](../../handover/phase_03b/PHASE_03B_REPORT_FA.md)

## P03B-02 — صلاحیت E2E چک‌پوینت Shared Experience | GO_E2E / H1 NOT_VERIFIED

ادامهٔ دقیق پیوسته در برابر قطع/بازیابی تأیید شد. sidecar با SHA-256 hardening شد. Phase 3C اجرا نشد. [گزارش](../../handover/phase_03b/PHASE_03B_REPORT_FA.md)

## P03C1-00 — خلبان اکتشافی Shared Experience | BLOCKED_BUDGET_TOPUP

اهداکننده ۲۵k و بانک منجمد تکمیل شد. تلاش ناقص goal_A به‌خاطر نگهبان حافظه ۹۶۳۲ گام از سقف ۱۲۵k مصرف کرد؛ باقی‌مانده برای ۴×۲۵k کافی نیست. افزایش خودکار اعمال نشد. درخواست دقیق: +۱۰۶۵۶ train_probe. H1 همچنان NOT_VERIFIED. [درخواست](../../handover/phase_03c1/BUDGET_EXTENSION_REQUEST.json)

## P03C1-01 — خلبان اکتشافی Shared Experience | COMPLETE / H1 NOT_VERIFIED

بلوک اول با اهداکننده ۲۵k و چهار بازوی گیرنده کامل شد. موفقیت در افق ۲۵k نزدیک صفر است؛ سیگنال میانی goal@10k پایدار نماند. انتقال شبکه و Phase 4 انجام نشد. [گزارش](../../handover/phase_03c1/PHASE_03C1_REPORT_FA.md)

## P03C-DIAG-01 — تشخیص هدف پاداش پس از 3C.1 | OFFLINE COMPLETE / H1 NOT_VERIFIED

ناهماهنگی معنایی کنترل‌های پیشرفت/هدف/ایمنی نسبت به ناوبری ایمن مستند شد. Safety B ایستا نیست. sidecar علمی shared ناقص است. تکرار همان بلوک توصیه نمی‌شود؛ صلاحیت پاداش پیش از H1 بعدی. [گزارش](../../handover/phase_03c_diagnostic/PHASE_03C_DIAGNOSTIC_REPORT_FA.md)

## P-RQ0-01 — طراحی بنیاد پاداش رویدادآگاه | DESIGN_COMPLETE / NOT_IMPLEMENTED

بازرسی خواندنی مسیر اجرا، قرارداد رویداد، ثابت‌وظیفه+پیشرفت، sidecar، و بودجهٔ پیشنهادی RQ-1/RQ-2 تکمیل شد. بدون تغییر کد اجرایی و بدون آموزش. H1 همچنان NOT_VERIFIED. [بسته](../../handover/phase_rq0_design/RQ0_REVIEW_REPORT_FA.md)

## H1-RUNTIME-01 — صلاحیت Runtime مسیر Shared SAC | GO_RUNTIME / H1 NOT_VERIFIED

با بانک کامل ۳۰۰k اهداکننده Reward A و Reward B منجمد، مسیر S1 پیوسته ۰→۱۲۸ و S2 قطع در ۱۱۲ با publish تولیدی + بازیابی فرایند جدید تا ۱۲۸ برابر علمی دقیق بودند. مخلوط گرادیان ۱۲۸/۱۲۸ تأیید شد. AuthorizationLedger و BudgetJournal پایدار بیرون از evidence حفظ شدند (مصرف train=۲۵۶، recon=۲۳). اجرای علمی ۳۰۰k H1 شروع نشد. [گزارش](../../handover/phase_h1_runtime/SHARED_RUNTIME_QUALIFICATION_REPORT_FA.md)

## H1-SCI-01 — بلوک جفت‌شده علمی H1 | NO_GO_INCOMPLETE_ENGINEERING_INTERRUPTION

پذیرش و مهر Control/Treatment انجام شد؛ کیفیت ۹/۳ منجمد شد. فرایند Control با خروج لانچر والد پیش از چک‌پوینت ۱۰k کشته شد (shards خالی؛ کران بالای ۱۴۲۰۰ شارژ شد). از صفر شروع نشد؛ تلاش دوم زده نشد؛ Treatment اجرا نشد. H1 علمی NOT_VERIFIED. [گزارش](../../handover/phase_h1_execution/H1_REPORT_FA.md)

## H1 independent review closure (2026-12-11T23:01:37.505408+03:30)

- Accept Block 1 learning as GO_EXPLORATORY_PROMISING; retain Shared Experience candidate.
- Record Treatment physical noncompliance: unauthorized excess 617 train_probe; not retro-authorized.
- Block 2 proposed (treatment-then-control, fresh seeds); execution not authorized.


## 2026-12-13T10:48:43.753962+03:30 — H1+H2 Live Engineering Qualification (Mode A)

- Authorized and executed bounded live smoke: PASS_EXACT switching equivalence.
- Shared Replay exercised during actual training on R_A, S_A, S_B.
- Mode B not executed; 50k screening and integrated savings remain NOT_VERIFIED.
- Stop boundary: WAIT_AT_H1_H2_LIVE_ENGINEERING_QUALIFICATION_REVIEW.


## 2026-12-14T10:00:48.126035+03:30 — H2 Final Scientific Corrections + Independent Validation Preflight

- Corrected reference feasible-set recall; protected-probe train ledger (50k/750k); gradient discrepancy explained via final checkpoints vs settlement sums.
- Authorization immutability hardening; budget extension unsupported; prior calibration remains NONCOMPLIANT.
- Replaced 3.45M live multi-policy proposal with one 1.2M complete-curve independent retrospective validation design.
- Independent catalog reward panel precommitted but BLOCKED_EVENT_AWARE_ADAPTER_REQUIRED.
- Stop: WAIT_AT_H2_INDEPENDENT_VALIDATION_AUTHORIZATION.
- Package: handover/CARDX_H2_Final_Corrections_and_Independent_Validation_Preflight.zip


## 2026-12-14T10:13:04.991802+03:30 — H2 Independent Validation Launch Preflight

- Implemented event_aware adapters for ctrl_dense_progress / ctrl_goal_oriented / ctrl_safety_oriented / hist_llm_r94a8d024 with new immutable identities.
- Offline parity, donor diversity diagnostics, H2 admission, and authorization-path integration tests PASS.
- Single immutable proposed train_probe ceiling 1,320,000 (recovery included; no automatic extra reserve).
- Stop: WAIT_AT_H2_INDEPENDENT_VALIDATION_LAUNCH_AUTHORIZATION.
- Package: handover/CARDX_H2_Independent_Validation_Launch_Preflight.zip


## 2026-12-14T10:35:49.458625+03:30 — H2 Independent Validation launch attempt

- Reward hashes verified; seeds frozen (8314201/02/03/500); immutable authorization sealed.
- Auth-path launch checks PASS (7/7); require_immutable_digest mandatory on live path.
- Training NOT started: free disk ~30.9GiB < authorized 50GiB floor (RAM OK).
- Package: handover/CARDX_H2_Independent_Validation_Scientific_Review.zip
- Boundary: WAIT_AT_H2_INDEPENDENT_VALIDATION_SCIENTIFIC_REVIEW


## 2026-12-17 — CARD-X v1 stabilization review

- Source 1ca2099e03971009cdd197a9b6a4f52d8470e369 on refactor/cardx-v1-stabilization. The active suite passed 529 tests and the final-source targeted suite passed 37.
- Gen1 remains closed with independent candidate PASS, historical protocol compliance FAIL and scientific PASS_WITH_LIMITATIONS. Source, data and resource evidence remain preserved.
- Real-provider readiness NO_GO. Whole-campaign recovery and resource enforcement, provider provenance, clean installation and independent terminal operation remain open.
- Boundary WAIT_AT_CARDX_V1_STABILIZATION_REVIEW. See the [handover](../../handover/CARDX_V1_STABILIZATION_FINAL/README.md).


## 2026-12-17 — CARD-X final engineering qualification

- Final engineering source `d8681790188d60787b6f97a4b66194886c5c17cf`. Isolated Windows active suite 540 passed. Detached fixture completed and duplicate launch failed closed.
- Historical native binary, interpreter and source identity found and verified by digest. No Gen1 policy restored.
- Real-LLM engineering pilot readiness NO_GO pending a qualified physical integrated campaign, authenticated provider and resolution of interrupted physical work.
- Boundary `WAIT_AT_CARDX_V1_FINAL_ENGINEERING_QUALIFICATION_REVIEW`. [Qualification evidence](../../handover/CARDX_V1_STABILIZATION_FINAL/qualification/README.md).


## 2026-12-18 — CARD-X three-blocker closure

- Source `adfb88d86f830b68bdaa9506edfdf10160c71eeb` passed 547 tests. Actual H10 interruption recovery preserved its settled frontier. The live one-generation smoke abstained after five development looks at the frozen eligibility gate.
- A single zero-simulator provider connectivity call is ready for separate authorization. Provenance remains NOT_VERIFIED. Full real-LLM training remains NO_GO.
- Boundary `WAIT_AT_CARDX_REAL_PROVIDER_PILOT_AUTHORIZATION`. [Qualification evidence](../../handover/CARDX_V1_STABILIZATION_FINAL/qualification/README.md).

## 2026-12-18 — CARD-X v1.0.0-rc.1 engineering baseline freeze

- Freeze qualified source `adfb88d86f830b68bdaa9506edfdf10160c71eeb` on `refactor/cardx-v1-stabilization` with local tag `cardx-v1.0.0-rc.1`. Source, configuration and qualification evidence identities are in the [release manifest](../../handover/CARDX_V1_STABILIZATION_FINAL/BASELINE_RELEASE_MANIFEST.json).
- Researcher deferred the connectivity pilot. Real-provider provenance remains `NOT_VERIFIED`. Autonomous real-LLM training remains `NO_GO`. Gen1 historical protocol compliance remains `FAIL`.
- This documentation and evidence review spent zero provider calls, API cost, training, development and reconstruction interactions. Verdict `CARDX_V1_ENGINEERING_BASELINE_FROZEN`. Boundary `WAIT_AT_CARDX_V1_BASELINE_FREEZE_REVIEW`.

## 2026-12-19 — Final H5 scientific closure

- H5 engineering is qualified. Both prospective investigations ended without a selective edit and effectiveness remains unverified. Phase B, additional parents and threshold tuning are deferred. Preserve the v0.1 original hold and separate non-authorizing reconciliation.
- Qualified H5 source and configuration retained. This closure spent zero simulator interactions, provider requests and API cost. TAP requires separate authorization. Boundary `WAIT_AT_TAP_RESEARCH_AUTHORIZATION`. [Authoritative H5 closure](../../handover/CARDX_H5_FINAL_SCIENTIFIC_CLOSURE.md)

## 2026-12-19 — TAP offline feasibility

- No admissible same/similar/different donor triplet. Keep H1 exploratory, Gen1 historical protocol compliance, and H5 closure as recorded. Separate authorization is required for the proposed donor acquisition and for any recipient work. Boundary `WAIT_AT_TAP_OFFLINE_FEASIBILITY_REVIEW`. [TAP verdict](../../handover/CARDX_TAP_OFFLINE_FEASIBILITY/FINAL_VERDICTS.json)
