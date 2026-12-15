# CARDX H4 Live Integration Preflight — Executive Summary

**Boundary:** `WAIT_AT_H4_LIVE_ENGINEERING_QUALIFICATION_AUTHORIZATION`

## Research decision response
H4-v0.1 offline engineering conditionally accepted. This package supplies reproducible source,
independent-style adversarial tests, Mode A donor provenance reconciliation, and a **proposed**
(not sealed) live 3-arm engineering smoke. **No live training executed.**

## Donor provenance
- Prior H4 scan used matched-v1 → labeled **SEPARATE_TRAINING_ONLY_EVIDENCE**
- Mode A donor digest verified: `9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f`
- Mode A parity: rows=300000 float32_mismatches=0 ok=True

## Tests
See `OFFLINE_TEST_RECEIPT.txt` (pytest exit=0).

## Live experiment
Proposed only — see `PROPOSED_LIVE_ENGINEERING_PROTOCOL.md` and `PROPOSED_AUTHORIZATION.json`.
Do not execute without explicit researcher seal.

## Restrictions respected
Zero new simulator / SAC / eval / LLM / paid. H3 frozen. No remote push.
