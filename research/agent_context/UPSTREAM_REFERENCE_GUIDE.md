# CARD-X — Upstream reference guide

## Location

Permanent library (sibling of CARD-X, **not** a runtime dependency):

`D:\Thesis\Implementation\cardx_upstream`

| File | Role |
| --- | --- |
| `README.md` | Library purpose |
| `REPOSITORY_INDEX.csv` / `.json` | Authoritative paper↔checkout map, pins, licenses |
| `PAPER_CODE_MAP.md` | Category map and provenance links |
| `LICENSE_REGISTER.md` | Reuse conditions per checkout |
| `CLONE_REPORT.md` | Clone verification snapshot |
| `MISSING_REPOSITORIES.md` | Unverified / paper-only methods |
| `AUDIT_STATUS.csv` | Per-method audit boundary (mostly pending) |

Project pointers: `AGENTS.md`, `.cursor/rules/upstream-research.mdc`, `research/master_plan/UPSTREAM_RESEARCH_REGISTER.md`, usage log `UPSTREAM_USAGE_LOG.jsonl`.

## Rules

1. Consult the index before citing or adapting code.
2. Use the **pinned** commit; do not silently pull, reclone healthy trees, or change pins.
3. Read paper + relevant source; trace the real algorithm path; compare paper vs code.
4. Verify license at file level. Unknown root license ⇒ `REFERENCE_ONLY / NO_COPY` until clarified (`LICENSE_REGISTER.md` lists several unknowns including CARD and Text2Reward).
5. Prefer minimal adaptation inside CARD-X interfaces; never vendor entire upstream stacks as runtime deps.
6. Record path, SHA, deviations, and whether the result is reproduction, adaptation, or independent paper-based implementation.
7. Phase-specific audits are required **when that phase is authorized** — do not bulk-audit all repositories prematurely.
8. Missing official code: use supplements / paper math; label independent implementation; do not invent unstated details.

## Adaptation vs reproduction

- **Reproduction:** behavior matched under documented fixtures and claimed equivalence.
- **Adaptation / -inspired:** intentional differences listed; no silent novelty claim from cosmetic ports.
- **Audit statuses:** `AUDIT_GO`, `AUDIT_CONDITIONAL_GO`, `AUDIT_NO_GO` (master plan §3.6). GO only authorizes work inside an already authorized phase/budget.

## Phase cue (not authorization)

| Phase | Typical sources |
| --- | --- |
| 2 | CrowdNav family, SAC/PBRS references |
| 3 | LaRes, B-Pref/PEBBLE, RLPD |
| 4 | ORSO, SH/Hyperband family; EvoNav paper if still repo-missing |
| 5 | MF/Safe BAI, confseq, rising bandits |
| 6–7 | Modular + Eureka/CARD/Text2Reward family |
| 9 | RLiable / navigation benchmarks if authorized |
