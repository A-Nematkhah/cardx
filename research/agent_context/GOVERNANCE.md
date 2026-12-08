# CARD-X — Governance

Live authority order (strictest applicable wins):

1. `research/master_plan/PROJECT_STATE.json`
2. `research/master_plan/NEXT_ACTION.md`
3. `research/master_plan/PROTOCOL_FREEZE.json`
4. Authorized phase section of `MASTER_IMPLEMENTATION_PLAN.md`
5. `AGENTS.md` / Cursor rules

Stale wording inside older plan paragraphs does **not** reopen closed phases.

## Phase authorization

- Work only inside the currently authorized phase and budget.
- End of phase: handover + ledger + decision + next proposal, then **stop**.
- Routine reversible engineering inside an open authorized phase does not need repeated approval.
- Authorization, irreversible actions, scientific protocol changes, paid API, final panel, long training, remote push, and CARD++ edits **do** need the user.

## Decision vocabulary

| Label | Meaning |
| --- | --- |
| GO | Accepted within stated scope/evidence |
| CONDITIONAL GO | Accepted with explicit unresolved limits |
| NO-GO | Target not qualified |
| INCONCLUSIVE | Insufficient interpretable evidence |
| NOT_VERIFIED | Path untested / unauthorized for real use |

Engineering GO ≠ scientific qualification.

## Scientific restrictions

- No silent contract changes (dynamics, obs/action, Native reward, terminals, metrics).
- Version scientific changes; retrain affected baselines; never mix contracts.
- Panels: train/development may run when reserved; calibration / research_validation / final are **sealed** under current freeze.
- No final held-out use in development, prompts, or replay.
- Do not claim success from smoke tests.
- Retain negative results; do not hide failures or tune until a desired outcome appears.
- Do not change acceptance criteria after seeing results without a new recorded protocol.

## Resource accounting

- Cumulative ceilings unless a protocol explicitly says otherwise.
- Do not reset ledgers across sessions/agents.
- Charge attempted, committed, failed, reconstruction, checkpoint I/O, and unknown reservations conservatively.
- Report wall time, CPU, env steps, and updates separately; do not sum unlike units.
- Attribute savings only with complete module cost (including donors, eval, restore, calibration).
- Cap reached → checkpoint and stop; never silent raise.

Implementation hooks: `src/cardx/resources.py` (phase attempts), discovery `Budget`, research `RESOURCE_LEDGER.jsonl`.

## User approval required

Phase starts; budget increases; API/LLM spend; final/calibration access; scientific contract or threshold freeze changes; upstream pin updates; destructive Git; deleting unique evidence; scientific GO claims.

## Autonomous (only if phase+budget open)

Reversible implementation inside scope; charged tests; documentation/handover; static upstream inspection; read-only preflight for the *next* phase without executing it.

## Failure handling

- Optional hypothesis fail → disable and continue simpler path if authorized.
- Core correctness/isolation fail → block dependents.
- Native qualification fail → freeze expensive dependent research; propose alternatives for approval.
- Ambiguous external LLM completion → do not auto-resubmit.

## CARD++ and upstream

- CARD++ read-only; no runtime dependency.
- Upstream: audit before literature implementation; no runtime dependency; licensing before copy.
