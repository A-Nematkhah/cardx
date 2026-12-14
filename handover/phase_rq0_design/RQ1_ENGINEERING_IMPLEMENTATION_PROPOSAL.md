# RQ-1 Engineering Implementation Proposal

Generated: 2026-12-09T00:20:49.745957+03:30
**NOT AUTHORIZED.**

Scope: event-aware ABI + fixed-task composer + one progress shaping; parity/truth-table tests; wire shared sidecar into production publish/recover; resource counters; Native/legacy regression.

| Bucket | Proposed | Alt if insufficient |
| --- | ---: | ---: |
| train_probe | 1024 | 2048 |
| development | 0 | 0 |
| reconstruction | 512 | 1024 |
| wall minutes | 45 | 60 |
| device | cpu | cpu |
| LLM / held-out | 0 / no | 0 / no |

Prefer 1024/512 first; stop and request alt if cross-process shared continuation cannot fit.
