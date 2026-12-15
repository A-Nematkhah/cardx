# Failure diagnostic taxonomy (cross-method)

## Official / paper taxonomies

### Diagnostic-Driven Refinement (PAPER_ONLY, arXiv:2605.28918)

Dominant qualitative failures under basic one-shot prompt:

1. **Reward flooding** — shaping accumulates without task success (example: +0.02 per forward step → high return, ~5% success).
2. **Semantic / API misunderstanding** — wrong use of info fields / actions / observations.
3. **Weak / negligible shaping** — rarer; harder to separate from optimization failure.

Automated triggers (§3.4; thresholds cited as Table 17 in paper):

| Detector | Rule (paper) | Notes |
|---|---|---|
| High-return/low-success (flooding heuristic) | mean shaped reward > 0.5 AND success < 0.2 | Operational heuristic, not proof of hacking; disabled for dense locomotion |
| Weak shaping | success < 0.1 AND mean reward < 0.1 | Useful on moderately hard tasks |
| Learning plateau | improvement < 5% after >1000 probe episodes | **Inactive** under default 500-ep MiniGrid probes |

Controls: taxonomy vocabulary matters; metrics-only re-prompting collapses hard-task gains; reward-hacking detector can **false-positive** (removing it improved KeyCorridor in stress test).

### Eureka / CARD prompt tips (CODE)

Shared engineering tips (not a formal taxonomy):

- Near-zero success → rewrite entire reward.
- Flat component traces → rescale / rewrite / discard component.
- Magnitude imbalance → rescale.

These are **LLM judgment scaffolds**, not measured diagnostic gates.

### SD-KRE importance (CODE)

Correlational `|corr(component, consecutive_successes)|` + heuristic variance/range scores. **Not causal.** Do not use as sole prune trigger in CARDX.

### RDA (PAPER + examples)

Subtask-wise VLM visual failure modes (e.g., torso push instead of bilateral grasp). Requires videos/VLM — out of CARDX H5 resource envelope.

## Recommended CARDX H5 taxonomy (ADAPT, recalibrate)

Map to CrowdNav event-aware telemetry already planned in H4:

| Label | Suggested factual signals (CARDX) | Action |
|---|---|---|
| `PROTECTED_EVENT_COLLISION` / unsafe dominance | high unsafe rate; shaping skipped on U | Prefer continue or abandon; do not “fix” by densifying into unsafe |
| `FLOODING_OR_PROXY` | high shaped return / progress proxy with poor clean success | Candidate for local weight downscale or remove dense term |
| `WEAK_OR_INERT` | near-zero component activation + poor success | Candidate add/replace one component — still single-op |
| `UNDERTRAINING_SUSPECTED` | improving trend at last fidelity; missing-data low | **Continue training** / collect evidence — veto refine |
| `MISSING_EVIDENCE` | required telemetry absent | Collect more evidence; no patch |
| `API_OR_SPEC_INVALID` | schema/validation failure | Repair within slot (H4), not H5 scientific refine |

Falsifier: if taxonomy-triggered edits lose to matched continuation on the development panel, disable or raise thresholds.
