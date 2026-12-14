# H2 Implementation File Map

| File | Responsibility |
|---|---|
| contracts.py | regimes, tasks, priority, cost ledger, planned arithmetic |
| policy.py | Astra + Shared PPT pure schedulers |
| registry.py | admission, pause/resume, views |
| source.py | donor select/bind/seal + inclusive cost report |
| replay.py | prefix-only observation exposure |
| engine.py | offline search driver |
| session.py | absolute_train_until helper |
| run_h2_search.py | offline launcher; live denied |
