# Offline regression and resource exception

The corrected Windows regression reported **619 passed, one skipped, 22 deselected, zero failures**. Its selection excluded simulator/SAC cases and the sandbox-restricted system-process test. The donor archive sample skipped under the isolated worktree path passed separately using the existing donor archive. The Windows worker guard passed separately with read-only CIM access. The aggregate is **621 distinct eligible tests passed**. The first targeted regression on the committed implementation reported **27 passed**. The final focused run reported **19 passed**, including direct H15 worker bank materialization and receiving-RewardSpec relabeling using the 120-row test horizon and no SAC execution.

Coverage includes the four configuration paths, mock Gen1 and Gen2 target stops, Gen3 limit, unsafe and sparse evidence, H2 gates, aging and stagnation, budget boundary, invalid or abstained proposals, an independent verification failure, exclusion of verification input from the decision, donor acquisition reuse, versioned and pinned bank publication, deterministic sampling, corrupt/unpublished outputs and campaign recovery. The mock provider requests are local fixtures.

## Initial selection error and accounting

The first broad regression inadvertently allowed the existing discovery recovery, native entry point and H15 fresh-evaluation tests to exercise physical simulator code. Its initial 619 passes, two environment/path failures, one skip and 16 deselections are superseded for qualification by the corrected result. The accidental work is retained as a protocol deviation. These results were excluded from qualification and scientific evidence.

| Existing test | Training steps | Completed optimizer updates | Evaluation steps |
| --- | ---: | ---: | ---: |
| `test_interrupted_training_resumes_without_request_replay` | 448 | 248 | 139 |
| `test_native_entry_points_resume_and_validate` | 116 | 16 | 197 |
| `test_fresh_evaluation_gets_h15_profile_and_actual_scene_identity` | 0 | 0 | 1 |
| Total established | 564 | 264 | 337 |

Receipts from the two training tests remain under the first run's `.t/r11/test_interrupted_training_resu0` and `.t/r11/test_native_entry_points_resum0` directories, relative to the parent repository. The H15 evaluation case asserted its single step. Other initial selection tests instantiated and reset H15 scenes. Reconstruction steps and reset counts were not settled by these legacy tests and remain unquantified. The exception therefore records at least 901 physical steps, plus unknown reconstruction and resets. No authenticated API call, production donor acquisition, production campaign, held-out access, push or merge occurred.
