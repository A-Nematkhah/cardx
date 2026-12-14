# H2 Source Change Summary

Added:
- `src/cardx/h2/{__init__,contracts,policy,registry,engine,replay,source}.py`
- `scripts/run_h2_search.py`
- `configs/h2_astra_reference_v1.json`, `configs/h2_shared_ppt_v1.json`
- `tests/test_h2_{policy,registry,replay,source,admission,continuation}.py`

Touched:
- `src/cardx/session.py` — added `absolute_train_until` helper without changing H1 semantics.

No live training, no donor retrain, no Reward D, no Master Plan rewrite.
