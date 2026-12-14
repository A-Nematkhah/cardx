# RQ-2 Scientific Scout Proposal

Generated: 2026-12-09T00:20:49.745957+03:30
**NOT AUTHORIZED.** Requires RQ-1 engineering GO.

Reward: `fixed_task_v0__progress_clip025_v0` only. Independent SAC; no donor; no transfer.

Budget: 1 seed; 50k train; eval 25k & 50k × 20 eps; development ≤8000; reconstruction 1000; wall 90m; CPU; LLM 0; no held-out.

Metrics: success, clean_success, unsafe, native collision, geo overlap, timeout, progress, clearance, path efficiency, component stats, costs, checkpoint integrity.

### Gate critique

Suggested ≥5/20 clean success and ≤4/20 unsafe are exploratory screens only. Recommend soft screen: clean_success≥5/20 **or** (success≥5/20 and unsafe≤8/20) + no contract defect + human review. No auto-extend to 100k. If promising, second scout adds clearance hinge under same fixed task.
