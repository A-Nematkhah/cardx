# Candidates for separate approval

No deletion or migration is needed for the observed D: capacity.

| Candidate | Measured scope | Required evidence before action |
| --- | ---: | --- |
| New offline regression scratch `.t/s11t` and future equivalent runs | Small, reproducible fixture output | Preserve test logs, check active handles and verify each proposed path is unreferenced by durable reports |
| Reproducible project cache files | About 0.11 GiB logical across audited roots | Match explicit cache-only paths and exclude any files pinned by an evidence manifest or active process |
| Temporary publication inventory | About 0.05 GiB logical | For each path, prove the final publication is settled and revalidated, and that no checkpoint link, unfinished transaction, journal or reference points to it |
| Exact model, replay and sidecar groups | About 1.24 GiB duplicate logical bytes, mostly referenced recovery data | Preserve all original paths and receipts. A future deduplication pilot would need explicit approval, inode/reflink support, atomicity tests and a digest/restore audit |
| `.t/final-wheels` | About 2.64 GiB | The wheelhouse is referenced by the V1 stabilization runbook and manifest. Retain it unless the researcher approves relocating the entire verified offline dependency bundle with its reference mapping |
| Older engineering scratch | Varies | Short names alone do not prove a directory is disposable. `.t/r11` contains baseline deviation receipts and remains protected |

D: is the intended output volume. C: does not clear the 70 GiB production floor. Future redistribution needs a qualifying output volume and a plan that respects absolute checkpoint and donor pins. The inventory of potential scratch did not establish any older worktree, experiment run, archive, or checkpoint as safe to remove.
