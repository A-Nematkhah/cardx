# Offline review commands

From the isolated checkout, use the repository's existing virtual environment. Keep the pytest scratch path short on Windows.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
../../.venv/Scripts/python.exe -m pytest -q --basetemp D:/Thesis/Implementation/cardx/.t/v11-review tests/test_h15_ags_deb.py tests/test_h15_evolution_pipeline.py tests/test_h15_self_contained_donor.py
$env:PYTHONPATH = 'src'
../../.venv/Scripts/python.exe handover/CARDX_V1_1_AGS_DEB/analyze_h10.py ../.. h10-review-metrics.json
```

Future live grant configuration takes `--adaptive-stopping-config` and `--dynamic-bank-config` during grant issuance. Each points to its versioned JSON contract in this package and requires H15 Evolution V2. Omit a setting for the corresponding control. Execution reads the settings from the sealed grant. The existing provider and runtime preflight still applies.

Issue no live grant at this review boundary. Review and separately authorize each later qualification stage before using the live entry point.
