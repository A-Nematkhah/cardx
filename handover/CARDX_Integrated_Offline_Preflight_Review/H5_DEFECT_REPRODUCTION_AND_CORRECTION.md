# H5 defect reproduction and correction

## Reproduced defects (pre-fix)
1. Different `run_id` across looks — allowed by prior `paired_looks_compatible`
2. Reused evaluation/paid receipt identifiers across looks
3. Invalid chronological timestamps accepted via string compare
4. Repeated `look_index` accepted
5. `training_diagnostic` population could yield selective ALLOW
6. Fractional `geometric_overlap_steps` silently truncated via `int(0.9)->0`
7. Modified `evidence_digest` not recomputed/verified
8. Nonempty non-hex receipt strings treated as verified
9. Selective `apply_typed_patch` callable without authentic DecisionReceipt
10. Child `composer_sha256` diverged when custom reward_id used vs generation admission

## Corrections
- Operational evidence class requires development population, hex64 receipts, ISO cutoffs,
  consecutive look indices, unique eval/paid receipts, external expected identities,
  recomputed digest verification.
- Retrospective/mock evidence cannot set `allows_operational_refinement`.
- `execute_operational_refinement_transaction` binds decision+patch+lineage+slot; one review once.
- Canonical `modular_reward_identity(child)` used everywhere (no custom reward_id in math identity).
- Parent components derived only from verified `ModularRewardSpec`.
