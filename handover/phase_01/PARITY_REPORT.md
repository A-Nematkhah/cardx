# Phase 1 parity and regression

Base commit: `654444deed367eb210d9f5d6c185aa745d1b80a3`. The reviewed Phase 1 working tree is bound by the package hashes. No Phase 0 smoke was rerun.

| Check | Evidence and result |
|---|---|
| Baseline behavior | All four historical trajectory digests and the aggregate digest of 45 learner states reproduced. The original receipt retains no per-case validation rows for a direct historical row comparison. [Probe](evidence/historical_parity.json) |
| Foundation and Vanilla | Full suite at verification: 23 inherited and 8 new tests passed. Three later zero-simulator targeted cases passed independently. [Full suite](evidence/regression.junit.xml) · [targeted cases](evidence/offline_negative.junit.xml) |
| Implicit vs explicit defaults | Seed 1, horizon 224, deterministic CPU, 124 warm iterations per learner. Legacy stopped at step 112 and resumed. Parameters, entropy, replay, RNG, environment and last-observation hashes matched. [Fingerprints](evidence/model_parity.json) |
| Recorder noninterference | A third explicit learner without recorder or intermediate checkpoint matched the recorded learner's final state. The wall contrast includes checkpoint publication and setup. [Benchmark](evidence/benchmark.json) |
| Frozen evaluator | Full-restore and policy-only evaluation emitted identical episode rows and step events. Python, NumPy and Torch CPU RNG fingerprint was unchanged. The full path replayed 99 simulator steps; policy-only replayed zero. [Events](evidence/events.jsonl) |
| Upstream | Three pinned simulator repositories were consulted read-only; installed SB3/Gymnasium source was hashed. No upstream runtime dependencies were added. [Audit](evidence/UPSTREAM_PREFLIGHT.md) |

The Native reward function, simulator integration, observation schema, action scaling, Gymnasium flags and pinned SB3 algorithm are unchanged. Phase 1 adds a strict settings profile with the same defaults, endpoint events and an opt-in frozen evaluation path. The v2 checkpoint reader rejects older bundle/runtime identities. Archived v0.1 and v0.2 checkpoints require their original verified wheel and compatible native dependency. The new runtime identity normalizes CRLF for Python and prompt files. Exact restoration remains same-reward and same-runtime.

The main commands ran against checkout source and the existing CPU dependencies. The verification script disables socket connections:

```powershell
$env:TEMP=(Resolve-Path .t).Path
$env:TMP=$env:TEMP
& .venv-clean/Scripts/python.exe -I -B scripts/verify_phase1_local.py regression
& .venv-clean/Scripts/python.exe -I -B scripts/verify_phase1_local.py reference
& .venv-clean/Scripts/python.exe -I -B scripts/verify_phase1_local.py benchmark
& .venv-clean/Scripts/python.exe -I -B scripts/verify_phase1_local.py offline-negative
```

These commands record separate reservations. Re-execution under a new journal consumes new budget and requires fresh authority.
