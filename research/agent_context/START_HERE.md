# CARD-X — Agent start here

Mandatory reading order for a new coding agent. Prefer live canonical files over this folder when they disagree. This knowledge base is orientation only.

## 1. Project root and identity

- Repository: `D:\Thesis\Implementation\cardx`
- Upstream library (read-only reference): `D:\Thesis\Implementation\cardx_upstream`
- Historical CARD++ (read-only): `D:\Thesis\Implementation\card-v1.0`

## 2. Session-start checklist

1. Read [`AGENTS.md`](../../AGENTS.md).
2. Read this file.
3. Read [`research/master_plan/PROJECT_STATE.json`](../master_plan/PROJECT_STATE.json) — **authoritative live state**.
4. Read [`research/master_plan/NEXT_ACTION.md`](../master_plan/NEXT_ACTION.md).
5. Read the applicable section of [`MASTER_IMPLEMENTATION_PLAN.md`](../master_plan/MASTER_IMPLEMENTATION_PLAN.md).
6. Inspect Git branch, HEAD, and working tree; do not discard uncommitted Phase 1 work.
7. Check budgets and authorization in `PROJECT_STATE.json` and `PROTOCOL_FREEZE.json`.
8. For literature work, consult [`UPSTREAM_REFERENCE_GUIDE.md`](UPSTREAM_REFERENCE_GUIDE.md) and the upstream index.
9. Resume from the last verified evidence / checkpoint identity, not from assumptions.
10. Execute **only** authorized work. Stop at phase boundaries.

## 3. Compact context map

| Need | Document |
| --- | --- |
| Objectives and history | [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) |
| Implemented vs proposed architecture | [ARCHITECTURE_MAP.md](ARCHITECTURE_MAP.md) |
| Verified commands | [EXECUTION_GUIDE.md](EXECUTION_GUIDE.md) |
| Scientific contracts | [SCIENTIFIC_CONTRACTS.md](SCIENTIFIC_CONTRACTS.md) |
| Literature and hypotheses | [RESEARCH_MAP.md](RESEARCH_MAP.md) |
| Upstream library | [UPSTREAM_REFERENCE_GUIDE.md](UPSTREAM_REFERENCE_GUIDE.md) |
| Authorization and budgets | [GOVERNANCE.md](GOVERNANCE.md) |
| Snapshot (subordinate) | [CURRENT_STATE.md](CURRENT_STATE.md) |
| Limits and open risks | [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) |
| Persian Codex→Cursor handover | [HANDOVER_CODEX_TO_CURSOR_FA.md](HANDOVER_CODEX_TO_CURSOR_FA.md) |

## 4. Canonical plan and evidence

- Plan: `research/master_plan/MASTER_IMPLEMENTATION_PLAN.md`
- Freeze: `research/master_plan/PROTOCOL_FREEZE.json`
- Ledger: `research/master_plan/RESOURCE_LEDGER.jsonl`
- Decisions / novelty: `DECISION_REGISTER.md`, `NOVELTY_REGISTER.md`
- Phase packages: `handover/phase_00/`, `handover/phase_01/`

## 5. Default next action (verify live)

Begin with the [CARD-X v1.0.0-rc.1 master handover](../../handover/CARDX_V1_STABILIZATION_FINAL/README.md) and [release manifest](../../handover/CARDX_V1_STABILIZATION_FINAL/BASELINE_RELEASE_MANIFEST.json). The baseline awaits review at `WAIT_AT_CARDX_V1_BASELINE_FREEZE_REVIEW`. Re-read `NEXT_ACTION.md` and `PROJECT_STATE.json` every session.
