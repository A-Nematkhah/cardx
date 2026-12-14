# RQ-2 checkpoint terminology reconciliation

Do not conflate:

| Term | Count (RQ-2 fresh 300k) | Meaning |
| --- | ---: | --- |
| Publication / recovery-index records | 30 | One durable index row every 10 000 training steps (`recovery_every`). Historical publication trail. |
| Retained full recovery checkpoints | 2 | Complete `model.zip` + `replay.pkl.gz` + `state.pkl` bundles still on disk (steps **290000** and **300000**). Older full bundles were pruned after verified policy publication at scientific boundaries. |
| Scientific evaluation boundaries | 6 | 50k…300k development evaluations. |

Authoritative annotations: `handover/phase_rq2_300k_fresh/CHECKPOINT_INDEX.json` → `terminology`.

Unused-seal incident remains documented at `handover/phase_rq2_fresh/UNUSED_SEAL_REMEDIATION.json` and must not be erased from authorization history.
