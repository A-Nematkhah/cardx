# Donor Mode Integration Report

## Mode A
`bind_existing_frozen_donor` — sealed digest, historical cost analytical only.

## Mode B
`select_donor` (precommitted/explicit/seeded) → isolated acquisition → `seal_in_search_donor` → recipient shared binding.
Donor remains Task A eligible; Task B can stop when donor itself confirms (offline fixture covered).
Acquisition/integrity failures are fail-closed in offline fixtures (censored/publish_failed/missing/exhaustion).
