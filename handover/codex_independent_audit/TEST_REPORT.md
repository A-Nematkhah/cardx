# گزارش آزمون

## قبل از اصلاح

- TEST_BEFORE.txt شامل ۳ شکست کنترل‌شده برای مجوز، هویت و جابه‌جایی sidecar و ۲ موفقیت target واقعی SB3 است.
- WINDOWS_TEST_BEFORE.txt شامل دو شکست تزریق WinError 5 در snapshot آغاز است. بانک نیز در BANK_TEST_BEFORE.txt دو شکست معنایی داشت.

## بعد از اصلاح

۶۵ آزمون گذشت و ۷ آزمون دارای شبیه‌ساز یا یادگیری حذف شد. دو هشدار، deprecation موجود TensorFlow برای np.bool8 و هشدار تقسیم نامعتبر fixture deliberate بودند. سه فرآیند fault injection ordinary در Phase 1 از synthetic archive استفاده می‌کنند. مدل SB3 در آزمون critic هیچ محیطی را reset یا step نمی‌کند و پیش از optimizer update منقطع می‌شود.

دستور از ریشهٔ مخزن در PowerShell و با محیط Python نصب‌شده اجرا شد.

```powershell
$a='handover/codex_independent_audit'
$env:PYTHONPATH=(Resolve-Path "$a/isolated/src").Path
$env:PYTHONDONTWRITEBYTECODE='1'
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider --basetemp .t/aud2 "$a/test_audit_regressions.py" "$a/test_windows_publication.py" "$a/test_bank_identity.py" "$a/isolated/tests/test_phase1.py" tests/test_discovery.py tests/test_foundation.py tests/test_rq1_event_reward.py tests/test_shared_experience.py -k 'not test_native_timeout_precedence_and_post_step_event and not test_terminal_observation_bootstraps_timeout_not_terminal and not test_interrupted_training_resumes_without_request_replay and not test_native_entry_points_resume_and_validate and not test_11_zero_ratio_ordinary_sac_parity and not test_16_and_17_shared_samples_reach_gradient_without_extra_updates and not test_18_checkpoint_interrupt_exact_continuation'
$env:PYTHONPATH=(Resolve-Path 'src').Path
.venv/Scripts/python.exe -B "$a/recompute_evidence.py"
```

آزمون قدیمی test_18 روی policy مصنوعی آموزش می‌دهد و تنها بخشی از state adapter را می‌سنجد. fixture آن checkpoint.json حداقلی نسخهٔ قدیمی را استفاده می‌کند و برای قرارداد جدید Shared v2 باید عمداً یک base bundle کامل بسازد. تست synthetic جدید بدون آموزش، استحکام marker و لینک را هدف قرار می‌دهد. همچنان اجرای رسمی RL برای برابری Shared v2 انجام نشده است. مجموعهٔ متمرکز نهایی نیز مقایسهٔ تمام فیلدهای نمونهٔ replay عادی و نسبت صفر را با همان seed و سطرها پوشش می‌دهد. fixture اولیهٔ این آزمون، discounts اختیاری SB3 را به‌عنوان tensor فرض کرده بود. assertion اصلاح شد تا مقدار None برابر را بپذیرد. [رسید مجموعهٔ ۶۵‌تایی](TEST_AFTER.txt) · [رسید متمرکز](TEST_FOCUSED_FINAL.txt)
