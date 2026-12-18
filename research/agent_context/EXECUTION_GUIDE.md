# CARD-X — Execution guide

The [CARD-X v1.0.0-rc.1 runbook](../../handover/CARDX_V1_STABILIZATION_FINAL/RUNBOOK.md) owns the qualified installation, integrated entry point, mock and recorded modes, test command and recovery procedure. The examples below document the separate Native and Vanilla paths. Check the live grant and use a fresh output directory for any authorized execution.

## Install (from repository root)

```powershell
python -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip wheel --no-deps --wheel-dir .t/wheels .\vendor\python-rvo2
$rvoWheel = (Get-ChildItem .t/wheels/pyrvo2-*.whl | Select-Object -First 1).FullName
& $python -m pip install $rvoWheel ".[test]"
& $python -m pip check
```

On Windows Python 3.10, the README documents optional `--constraint requirements-win-py310.txt` for the tested resolution.

## Native train / resume / validate

CLI entry: `cardx` → `cardx.cli:main` (also `python -m cardx.cli`).

```powershell
& $python -m cardx.cli train --config configs/native-h10-smoke.json --out runs/native-h10 --until 64
& $python -m cardx.cli train --out runs/native-h10 --resume
& $python -m cardx.cli validate --out runs/native-h10
```

- Initial train requires `--config`; optional `--reward-file` for numeric rewards; optional `--until` within fixed horizon.
- Resume forbids new config/reward files and uses `run.json` identity.
- Validate restores the linked checkpoint and runs development cases from the stored configuration.

Matched research configs (not smoke): `configs/native-baseline.json`.

## Transition archive inspection / offline relabel

```powershell
& $python -m cardx.transitions runs/native-h10/transitions
& $python -m cardx.transitions runs/native-h10/transitions --reward-file path\to\reward.py
```

Relabel compares alternate rewards to stored `sac_reward`; it does **not** mutate the learner replay buffer.

## Vanilla discovery (Mock)

```powershell
& $python -m cardx.discovery --config configs/vanilla-smoke.json --out runs/vanilla-demo
& $python -m cardx.discovery --out runs/vanilla-demo --resume
```

Real provider template: `configs/vanilla-real-llm.json` plus **`--authorize-paid-api`** and the provider environment variable. Not authorized by default.

## Final evaluation (operator path)

```powershell
& $python -m cardx.final_eval --run <discovery_root> --panel <panel.json> --out <outside_discovery_root>
```

Requires a `SELECTED` candidate, isolation vs train/development, and must not run inside an active development budget attempt. Final panel remains sealed under current freeze.

## Tests

```powershell
& $python -m pytest -q --basetemp .t/pytest tests
```

Suites: `tests/test_foundation.py`, `test_transition_archive.py`, `test_discovery.py`, `test_phase1.py`. Optional CARD++ parity: `tests/reference_parity.py` (needs explicit reference checkout; not part of default independence).

Phase 1 local helper (if present in working tree): `scripts/verify_phase1_local.py` — verify before relying on it.

## Recovery notes

- Resume Native: `train --resume` with intact `checkpoint_link.json`, transitions manifest, and matching runtime identity.
- Pending checkpoint publication: recovered via `recover_checkpoint_publication` under the run writer lock when starting train.
- Vanilla: `discovery --resume` reloads sealed iteration artifacts; ambiguous external LLM completions block automatic resubmit.
- Only restore **trusted** local checkpoints (pickle/model zip).

## Authorization reminder

Presence of a command does **not** authorize a workload. Check `PROJECT_STATE.json` / `NEXT_ACTION.md` before any non-trivial run.
