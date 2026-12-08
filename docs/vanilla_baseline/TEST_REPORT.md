# Verification

| Check | Outcome |
| --- | --- |
| Foundation v0.1 installed wheel, tagged as `foundation-v0.1` | 7 passed, no failures or skips |
| CARD-X v0.2 installed wheel in the isolated CPU venv | 23 passed, no failures or skips |
| Foundation parity against CARD++ `3dc3850` | Four simulator traces, learner state at 45 update boundaries and two validation cases matched |
| Offline end-to-end smoke | Two valid, distinct rewards, two real SAC trainings, four independent development episodes, real feedback and `NO_SELECTION` |
| Recovery and corruption | A run interrupted at transition 112 resumed to 224. The recovered parameters, replay, RNG and environment matched an uninterrupted control. Completed training, responses and evaluation were reused. A modified response was rejected. |
| Negative cases | Invalid formats, imports, out-of-range indices, non-finite rewards, successful/exhausted repair, timeout and ambiguous request recovery, resource caps and no eligible result |
| Installation and runtime checks | Wheel installed, pip check and selected Ruff checks passed. Package contains all four prompt templates. Runtime has no dependency on CARD++ or historical Gate code. |

The first 256-step smoke found that the foundation had replayed commands without reproducing interleaved NumPy draws by SB3. Both candidates trained, but their checkpoint restore failed. The fix records the NumPy state before each simulator step and restores it during prefix reconstruction. It leaves live simulator commands and update behavior unchanged. The direct parity result is in [FOUNDATION_PARITY.json](FOUNDATION_PARITY.json). The failed run's compact evidence is in the review bundle.

Example verification from the project root after installation:

```powershell
& .\.venv-clean\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp .t/vanilla-test tests
& .\.venv-clean\Scripts\python.exe -m cardx.discovery --config configs/vanilla-smoke.json --out runs/vanilla-demo
& .\.venv-clean\Scripts\python.exe -m cardx.discovery --out runs/vanilla-demo --resume
```
