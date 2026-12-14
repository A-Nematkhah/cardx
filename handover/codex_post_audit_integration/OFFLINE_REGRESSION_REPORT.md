# آزمون‌های اجراشده روی منبع تولید

**۸۱ پاس، صفر شکست و ۷ مورد خارج از انتخاب.** خروجی روی src فعلی اجرا شده است. دو هشدار از deprecation در TensorFlow و تقسیم نامعتبر intentional در fixture پاداش موجود بودند. آزمون native Windows موفق بود و از یک خوانندهٔ جداگانه با CreateFileW و منع delete-share استفاده کرد. writer در حالت transient همان staging را منتشر کرد و در حالت persistent پس از ۶ تلاش هدف قدیمی و شاهد orphan حفظ شدند.

گزینش شامل چهار مجموعهٔ موجود Phase 1، Discovery، Foundation و Event-aware/Shared و سه فایل تازه است. هفت آزمون حذف‌شده محیط واقعی یا RL حتی روی محیط مصنوعی را step/learn می‌کنند. آزمون ارزیابی runner، loader و evaluate را با مرزهای fixture جایگزین می‌کند. آزمون Shared از ReplayBuffer و RelabelCache واقعی با bundle مصنوعی استفاده می‌کند و بازسازی شبیه‌ساز یا update را اجرا نمی‌کند. آزمون بازسازی الحاقی، فرایندهای synthetic Phase 1 را روی مسیر publication واقعی اجرا می‌کند.

از ریشهٔ مخزن در PowerShell اجرا شد.

```powershell
$a='handover/codex_post_audit_integration'
$env:PYTHONPATH=(Resolve-Path src).Path
$env:PYTHONDONTWRITEBYTECODE='1'
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider --basetemp .t/pai3 --junitxml "$a/OFFLINE.junit.xml" tests/test_post_audit_scout.py tests/test_post_audit_publication.py tests/test_post_audit_shared.py tests/test_phase1.py tests/test_discovery.py tests/test_foundation.py tests/test_rq1_event_reward.py tests/test_shared_experience.py -k 'not test_native_timeout_precedence_and_post_step_event and not test_terminal_observation_bootstraps_timeout_not_terminal and not test_interrupted_training_resumes_without_request_replay and not test_native_entry_points_resume_and_validate and not test_11_zero_ratio_ordinary_sac_parity and not test_16_and_17_shared_samples_reach_gradient_without_extra_updates and not test_18_checkpoint_interrupt_exact_continuation'
```

آزمون جداگانهٔ ورود واقعی CLI بدون مجوز، پیش از ساخت runs/rq2 با خطای permission متوقف شد. [رسید CLI](PRODUCTION_DENIAL.txt) · [رسید کامل آزمون‌ها](OFFLINE.junit.xml) · [stdout](OFFLINE_TESTS.txt)
