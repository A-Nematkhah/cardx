# Reproduction

```bash
set PYTHONPATH=src
python -m pytest tests/test_h4_*.py -q
python scripts/h4_offline_admission_gates.py
python scripts/run_h4_live_engineering_qualification.py
```

Baseline deps: see DEPENDENCY_VERSIONS.txt.
Live requires free disk >= 50 GiB, available RAM >= 3 GiB throughout, and sealed coherent authorization.
Component cache remains OFF. Do not repeat the 300k donor parity scan.
