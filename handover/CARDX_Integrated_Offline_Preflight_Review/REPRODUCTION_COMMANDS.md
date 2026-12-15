# Reproduction

```bash
set PYTHONPATH=src
python -m pytest tests/test_h5_integrity_corrections.py tests/test_h5_offline_v01.py tests/test_integrated_offline_pipeline.py -q
python -m pytest tests/test_h4_contracts.py tests/test_h4_parity.py tests/test_h4_sealed_artifact.py -q
python scripts/build_integrated_offline_preflight.py
```
