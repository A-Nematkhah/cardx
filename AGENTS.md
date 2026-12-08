# CARD-X agent instructions

### Mandatory session start

Before any implementation, experiment, or phase work:

1. Read this file (`AGENTS.md`).
2. Read `research/agent_context/START_HERE.md`.
3. Read canonical `research/master_plan/PROJECT_STATE.json` (authoritative live state).
4. Read `research/master_plan/NEXT_ACTION.md`.
5. Read the applicable section of `research/master_plan/MASTER_IMPLEMENTATION_PLAN.md`.
6. Inspect Git branch, HEAD, working tree, and existing experiment evidence; never discard unique evidence or uncommitted Phase work without explicit user direction.
7. Check resource budgets and phase authorization (`PROJECT_STATE.json`, `PROTOCOL_FREEZE.json`, ledger).
8. Consult relevant upstream references under `D:\Thesis\Implementation\cardx_upstream` when the task is literature-derived.
9. Resume from the last verified checkpoint / evidence identity.
10. Execute **only** authorized work; stop at phase boundaries.

Compact orientation docs live in `research/agent_context/`. Detailed governance: `research/agent_context/GOVERNANCE.md`. If documents disagree, apply the **stricter** bound and prefer live `PROJECT_STATE.json` / `NEXT_ACTION.md` over stale plan wording or snapshots.

### Permanent governance essentials

- Do not advance beyond the authorized phase or exceed approved budgets.
- Do not use final held-out data in development.
- Do not assume API / paid LLM authorization.
- Do not claim scientific success from smoke tests; distinguish engineering GO from scientific qualification.
- Do not silently change scientific contracts or acceptance criteria after seeing results.
- Do not modify the historical CARD++ repository.
- Do not hide failed experiments or delete unique evidence.
- Do not attribute compute savings without full module cost accounting.
- CARD++ path (read-only historical): `D:\Thesis\Implementation\card-v1.0`.

### Mandatory Upstream Research Policy

CARD-X maintains a permanent local research source-code library at:

`D:\Thesis\Implementation\cardx_upstream`

Before implementing, modifying, or reproducing any algorithm inspired by a research paper:

1. Consult `REPOSITORY_INDEX.csv`.
2. Locate the corresponding local repository.
3. Read the original scientific paper and supplementary materials.
4. Inspect the relevant original source files.
5. Trace the actual execution path.
6. Identify mathematical and engineering implementation details.
7. Inspect the original configurations and effective hyperparameters.
8. Compare the paper's algorithm against the released code.
9. Verify license and attribution requirements.
10. Identify compatibility issues with CARD-X.
11. Prepare a minimal adaptation design.
12. Implement and test only the required components.
13. Record exact source paths and upstream commit identifiers.
14. Document all deviations from the original algorithm.
15. Distinguish original reproduction, CARD-X adaptation and CARD-X innovation.

Never implement a literature-inspired algorithm from memory alone when its official source code is available.

Never blindly copy an entire upstream implementation.

Do not introduce runtime dependencies on the upstream directory.

CARD-X must remain independently executable.

If upstream code is unavailable, incomplete, incompatible, or legally unsuitable for reuse, document the limitation and implement an independent version based on the scientific paper when permitted.

Do not silently update upstream repositories or change pinned commits. Review and document any proposed update first.

See also `research/agent_context/UPSTREAM_REFERENCE_GUIDE.md` and `.cursor/rules/upstream-research.mdc`.
