# CARD-X

CARD-X provides a recorded, CPU-based SAC foundation for flat CrowdNav H10. It runs independently of the CARD++ research repository.

## Research and execution status

The current handover is [CARD-X v1 stabilization](handover/CARDX_V1_STABILIZATION_FINAL/README.md). Live scope is recorded in [PROJECT_STATE.json](research/master_plan/PROJECT_STATE.json) and [NEXT_ACTION.md](research/master_plan/NEXT_ACTION.md).

- **H1:** Exploratory transfer evidence is promising, but scientific confirmation, broad generalization, and donor-inclusive savings are not verified. The recorded 617-interaction physical-budget excess remains disclosed.
- **H2:** Engineering and panel-specific evidence support a research candidate, not scientific qualification. Integrated H1/H2 savings are not verified.
- **H3:** The offline v0.2 validity correction found no reliable pooled advantage over H2-THIN; H3 is frozen, with no v0.3 or live-RL authorization.
- **H4:** The bounded live engineering qualification passed its stated checks; learning quality and scientific benefit remain not verified.
- **H5:** The offline selective-refinement mechanism is implemented, but child learning was not executed and scientific status remains not verified.

Gen1 is closed. Independent evaluation of the frozen `gen1_slot_1` finalist recorded 95 clean successes, two unsafe episodes and three timeouts at 300,000 cumulative training steps. Historical protocol compliance failed and the scientific outcome is `PASS_WITH_LIMITATIONS`. [Verification addendum](handover/CARDX_GEN1_VERIFICATION_ADDENDUM/EXECUTIVE_SUMMARY.md).

## Install

Use Python 3.10 and a C++ toolchain compatible with that Python. On Windows, install MSVC Build Tools with the C++ workload. Run from this repository root.

```powershell
python -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip wheel --no-deps --wheel-dir .t/wheels .\vendor\python-rvo2
$rvoWheel = (Get-ChildItem .t/wheels/pyrvo2-*.whl | Select-Object -First 1).FullName
& $python -m pip install $rvoWheel ".[test]"
& $python -m pip check
```

The vendor build compiles the Python-RVO2 extension from the included Cython and C++ sources. Torch, Gym, Gymnasium, NumPy and SB3 versions are specified in [pyproject.toml](pyproject.toml). On Windows with Python 3.10, pass `--constraint requirements-win-py310.txt` to reproduce the tested dependency resolution. A PyTorch build with the same public version but a different backend needs its own parity check. The installation does not require the CARD++ working tree.

## Run a bounded native experiment

The following are reproducibility examples only. Check the live authorization, resource ledger, and next action before any execution.

```powershell
& $python -m cardx.cli train --config configs/native-h10-smoke.json --out runs/native-h10 --until 64
& $python -m cardx.cli train --out runs/native-h10 --resume
& $python -m cardx.cli validate --out runs/native-h10
& $python -m cardx.transitions runs/native-h10/transitions
& $python -m pytest -q --basetemp .t/pytest tests
```

Use an unused run directory and a dedicated pytest temp directory. The config fixes the total training horizon, recorder shard size, checkpoint cadence, CPU threads and separate validation reservation. To use a numeric reward, pass `--reward-file` on the initial train command. The expected interface is `compute_dense_reward(self, action, obs)`, where `self.pre_obs` is the previous 116-element observation and `action` is the commanded two-element action. The compiler validates its supported numeric subset. Reward totals and all returned components must be finite.

Each successful training and validation invocation writes a resource receipt under `resources/`. The archive stores native and SAC rewards, pre/post observations, commands and actual executed velocities, episode and scenario identities and separated terminal flags. Relabeling reads active shards and computes alternate rewards against the original recorded transitions. It does not modify the learner replay buffer. Exact continuation loads the linked model, replay and runtime state and requires a compatible installed build and original configuration. Only restore checkpoints from a trusted source.

The evaluator uses fresh native-reward validation scenarios and reports simulator collisions, post-step geometric overlap, clearance, discomfort and task outcomes separately. The validated learner contract is one deterministic CPU SAC environment. See [architecture and provenance](docs/ARCHITECTURE.md) and the [Persian readiness report](docs/READINESS_FA.md).

## Vanilla iterative reward discovery (v0.2)

The following are reproducibility examples, not current authorization to run an experiment. Check the live state, next action, and resource ledger first.

```powershell
& $python -m cardx.discovery --config configs/vanilla-smoke.json --out runs/vanilla-demo
& $python -m cardx.discovery --out runs/vanilla-demo --resume
```

The Native foundation commands above train directly with the simulator reward. Use `configs/native-baseline.json` and `configs/vanilla-baseline.json` for the planned matched research comparison. The real-provider example is `configs/vanilla-real-llm.json`. It needs an explicit paid authorization flag in addition to the configured credential. See the [protocol](docs/vanilla_baseline/EXPERIMENT_PROTOCOL.md), [provider contract](docs/vanilla_baseline/LLM_INTERFACE.md) and [Persian report](docs/vanilla_baseline/BASELINE_REPORT_FA.md).

## Research records

H1–H5 implementation details, reports, resource accounting, and limitations are
maintained in `handover/` and `research/`. Review the canonical state and phase
authorization before using any launcher; historical scripts may have fixed
experiment paths and are not diagnostic commands.

### Local verification on Windows

Run from the root with the pinned Python 3.10 environment. Use the source tree
explicitly because an installed wheel can predate the checkout. Use a fresh,
short temporary path for each run. Pytest clears its base directory.

```powershell
$env:PYTHONPATH = "$PWD\src;$PWD"
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$python = '.\.venv\Scripts\python.exe'
& $python -B -m cardx.cli --help
& $python -B -m cardx.discovery --help
& $python -B -m cardx.transitions --help
$base = ".t/test-" + [guid]::NewGuid().ToString('N').Substring(0,10)
& $python -B -m pytest tests -p no:cacheprovider --basetemp=$base -ra
```

The tests include bounded simulator and SAC work. Record a separate engineering
budget before running. Keep mock generation enabled. Never supply credentials to
a fixture. Check the live state, next action, authorization, registry and remaining
journal balances before any scientific run.

### Trusted recovery

Use only locally trusted checkpoints. Hashes detect corruption and do not
authenticate pickle files. Preserve the interrupted directory and journal.
Under the existing single-writer lock, recover pending publication through
`recording.recover_checkpoint_publication`, resolve `checkpoint_link`, and
verify the linked bundle against the original identity. For shared replay also
verify the complete marker, restore through `restore_shared_checkpoint` and
rebind the exact training donor and reward. Keep unsettled attempts charged.
Never edit counters, delete a lock on an uncertain PID, use directory timestamps
to pick a checkpoint, or treat a trained policy alone as resumable.
Resume requires a valid authorization and matching configuration. A changed
runtime digest needs review before use with existing scientific receipts.

### Prospective H1 physical accounting and recovery

For a separately authorized serial H1 worker, keep the entire budget directory,
including all UUID-named progress files. The process owning the OS writer lock
in `runs/h1/.workers` has exclusive admission. Its last admission record is
diagnostic only. Windows can assign the virtual-environment launcher a different
PID from the Python interpreter. A stale heartbeat or PID alone cannot release
a worker. Check both the worker lock and the run lock before offline recovery.

1. Preserve the journal, pending transaction, link, transitions and evaluation
   receipts. Verify the run identity, approval hash, original interaction limits
   and last valid checkpoint. Never substitute a different donor or recipient.
2. With the run offline and both locks held, reopen
   `BudgetJournal(root / "budget", limits, create=False)`. Examine
   `snapshot()["unknown_reserved"]`. For an interrupted segment created with
   `durable_progress=True`, invoke `journal.reconcile_interrupted(segment_id)`
   once. The journal takes its own budget lock. Never apply this to legacy
   settlements. Missing or inconsistent evidence requires review.
3. The settlement charges advance grants of up to 32 per bucket, capped by its
   reservation, including any unused tail. Recorded progress is a lower bound.
   The wall charge includes downtime and interrupted CPU time is unknown.
   Failed and uncommitted subsets overlap the charged totals. Do not sum them.
   Tag training reservations with purpose donor, recipient or smoke. Development
   and reconstruction have separate counters. Loading an existing bank does
   not regenerate its donor. Keep original generation costs separately.
4. Resume only through renewed admission with the same sealed identity, active
   arm and valid time window. A checkpoint cannot refund any charge. If the
   remaining physical allowance cannot reach the fixed horizon, stop. The
   grant size bounds accounting uncertainty, not work lost since a checkpoint.
   Never reuse historical launch, settlement or report scripts as generic commands.
   After an OS restart follow the same offline verification process. Physical
   reboot survival remains unverified.

The new process regression in `tests/test_final_qualification.py` starts bounded
CPU workers and externally terminates only test children. Use a short fresh
temporary path and reserve for child work separately from parent counters.
