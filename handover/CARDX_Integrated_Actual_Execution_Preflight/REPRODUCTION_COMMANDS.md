# Reproduction commands

```powershell
$env:PYTHONPATH="src"
$env:PYTHONIOENCODING="utf-8"
python -m pytest tests/test_h5_integrity_corrections.py tests/test_integrated_actual_execution.py tests/test_integrated_offline_pipeline.py tests/test_h2_policy.py tests/test_h5_offline_v01.py -q
python scripts/build_integrated_actual_execution_preflight.py
```

Zero simulator / zero training / zero gradients / zero provider calls.
