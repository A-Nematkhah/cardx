# Offline prototype report

The offline code is [prototype.py](prototype.py). It reads real, settled development receipts using explicit evaluator kind, grant, candidate, age, panel and spec checks. It recomputes outcome metrics, accumulates facts by immutable candidate-age reference, compacts them into review prompts, and uses the existing H4 admission callback before local role and novelty review. It rejects exact spec duplicates, cosmetic reordering, unsupported lineage and future/verification references, multiple component edits in repair, invalid H4 bounds and synthetic witness aliases. A permitted intentional replication is tagged separately. No provider or learner is imported by the prototype. The historical audit imports the pinned interfaces for read-only inspection. Neither path invokes any simulator, environment reset, evaluation, training or network request.

Replay the commands from the original workspace with the isolated runtime checkout on PYTHONPATH. The audit regenerates local evidence derivatives without touching the original run.

```powershell
$env:PYTHONPATH = 'D:/Thesis/Implementation/cardx/.t/x3/src'
./.t/final-env/Scripts/python.exe -B handover/CARDX_LLM_EVOLUTION_REVIEW/audit_original.py
./.t/final-env/Scripts/python.exe -B -m pytest -q handover/CARDX_LLM_EVOLUTION_REVIEW/test_prototype.py --basetemp .t/evolution-review-next
```

**16 tests passed.** The functional gate was tested on explicitly synthetic, protected-event-compatible tuple fixtures. No qualifying empirical development tuples were located. Warning plus blocked release remains the appropriate interpretation of unknown functional influence. The generated Gen 2/3 request texts are historical counterfactual design examples and were never sent. [Focused failed slot diagnosis](SLOT_1_REPAIR_EVIDENCE.json) · [Gen 2 proposed prompt](PROPOSED_GEN2_PROMPT.md) · [Gen 3 proposed prompt](PROPOSED_GEN3_PROMPT.md)

| Isolated change | Demonstration |
| --- | --- |
| Earlier feedback leaked verification accounting in a mixed ledger | New packets are computed through development-specific receipt paths and contain no mixed settlement journal, verification attempt metadata, independent counts or final access. |
| Earlier payload permitted repeat | The prototype rejects reuse across generations and same-envelope duplicates unless an exact, preapproved intentional replication is named. |
| Prior feedback failed to identify a concrete edit | Slot 1 evidence now distinguishes native collision and geometric overlap, quantifies clearance and episode duration and demands one named component change tested on safety. Causal attribution remains conditional on future experiments. |
| No valid response | The slot abstains or receives an explicit rejection. No paid repair or fallback is available. |

The repository's production pipeline, baseline tag and original run were left unchanged. This branch is not cleared for live use. **WAIT_AT_CARDX_LLM_EVOLUTION_DESIGN_REVIEW**.
