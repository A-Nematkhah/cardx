# Windows execution and recovery

The supported entrypoint for this review is the deterministic, two-generation fixture from an ordinary Windows terminal. Run it in a fresh directory. It uses H4 artifacts and the integrated Thin-3 driver with fixture receipts. The first generation reaches a verified fixture finalist and the second consumes its feedback, admits three fixture slots and abstains.

```powershell
Set-Location 'D:\Thesis\Implementation\cardx'
$env:PYTHONPATH = (Resolve-Path .\src).Path
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$review = ".t\review-$([guid]::NewGuid().ToString('N').Substring(0,8))"
& $python -B -m cardx.integrated.live_smoke --run-root "$review\run" --evidence "$review\evidence" --offline-gates-only
Get-Content "$review\evidence\MOCK_PIPELINE_RECEIPT.json"
```

The validated active-suite invocation was `python -m pytest -xq --basetemp .t/f20 -p no:cacheprovider --tb=short`. Use a fresh short basetemp per approved run. The suite contains bounded live simulator fixtures and requires a separately recorded testing scope after this review boundary.

The Windows synthetic process test verified that a helper survives termination of its owning parent, holds an exclusive lock while alive, and releases it after a controlled stop. The shared-worker fixture checked runtime crashes at checkpoint publication and sidecar failure and matched subsequent learner states and transition bytes against its uninterrupted control. These results qualify the tested fixtures. They leave detached integrated execution, reboot recovery and full scheduler resumption open.

For intake, read the run's authorization, `budget/attempts.jsonl`, `.dispatch` and candidate `checkpoint_link.json` together. An age binding by itself is insufficient. A worker receipt must match its exact attempt and its durable journal settlement. Checkpoint model, state, replay, shared sidecar, cursor and digest must agree. Copying these files to a new run does not renew a grant.

The existing `scripts/detached_launch.py` and historical launchers remain references for a future terminal qualification. The reviewed integrated path has no qualified live launch, controlled-stop, reattach and resume procedure end to end. Preserve partial files and escalate an unknown dispatch for reconciliation. The original Gen1 recovery coordinator and Windows guide are indexed as historical evidence.
