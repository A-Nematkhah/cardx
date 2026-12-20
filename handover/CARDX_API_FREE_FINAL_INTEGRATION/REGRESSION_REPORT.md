# Regression and preservation

The complete integration suite reported 614 passed, one skipped and 16 warnings in 138.86 seconds on Windows. The skip was the historical Reward C donor archive's relative path under the isolated worktree. The same test with the integrated code and the historical data path available passed in 5.03 seconds. Thus 615 distinct tests passed across the two invocations. Warnings came from Gym precision conversion and the test for deliberately invalid numeric reward output.

The targeted fixture run passed 33 tests. A broader initial sandboxed run passed 387, deselected one and failed only the Windows process-list guard because CIM was unavailable there. It passed in the full run with Windows read access. The underlying safety guard remains intact.

Historical integrity checks independently matched eight frozen Git objects at the H10 release tag, all 42 E1 and 21 E1.1 handover files, 17 Evolution V2 remediation files, 11 H15 qualification files, both frozen E1.1 wire payload hashes and 17 physical smoke hashes. The H15 anchor and standalone Evolution V2 worktrees remained clean at their original commits. No historical scientific verdict was changed.

The suite covers deterministic validation, information isolation, recovery, resource accounting and H10/H15 environment compatibility. Provider requests remained at zero. No existing held-out panel was accessed.

[Verification detail](VERIFICATION_EVIDENCE.json)
