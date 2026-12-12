# CARD-X

CARD-X provides a recorded, CPU-based SAC foundation for flat CrowdNav H10. It runs independently of the CARD++ research repository.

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

After installing this version, run the offline discovery experiment from the repository root with a new output path.

```powershell
& $python -m cardx.discovery --config configs/vanilla-smoke.json --out runs/vanilla-demo
& $python -m cardx.discovery --out runs/vanilla-demo --resume
```

The Native foundation commands above train directly with the simulator reward. Use `configs/native-baseline.json` and `configs/vanilla-baseline.json` for the planned matched research comparison. The real-provider example is `configs/vanilla-real-llm.json`. It needs an explicit paid authorization flag in addition to the configured credential. See the [protocol](docs/vanilla_baseline/EXPERIMENT_PROTOCOL.md), [provider contract](docs/vanilla_baseline/LLM_INTERFACE.md) and [Persian report](docs/vanilla_baseline/BASELINE_REPORT_FA.md).

## Post-H1 maintenance review

Scientific execution remains paused. The scientific record stays at Block 2. See
[the engineering review](handover/CARDX_Post_H1_Independent_Engineering_Audit.zip)
for the independent maintenance decision. Historical launcher scripts contain
fixed experiment paths and can publish evidence. Do not run them as diagnostics.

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
