# Phase 3B Known Limitations

1. **Scientific H1 not verified** — smoke and E2E checkpoint tests are engineering-only.
2. **Native not relabelable** from flat archives; kept as `REFERENCE_NOT_NUMERIC`.
3. **Donor cost** — Native seed2 archive used for engineering verification is not free in scientific accounting (Phase 3C must charge cold-start / amortized donor cost).
4. **Donor bank arrays are not embedded in `replay.pkl.gz`** — restore requires `rebind_donor` + sidecar; this is intentional for size/integrity.
5. **Zero-ratio bitwise trajectory equality** across separately constructed SAC objects is not claimed; update-count + `super().sample` path are the regression targets.
6. **No actor/critic transfer**, reward normalization, or adaptive ratios.
7. **Behaviorally similar progress rewards** must not be treated as independent families in Phase 3C.
8. **Archive `action` is the policy action passed to `env.step`** (TrainingObserver); executed velocity is provenance-only and not used for numeric relabel v1.
9. **RLPD root LICENSE file** was not found at pack time; do not copy RLPD code.
10. Real LLM integration remains **NOT_VERIFIED**.
11. **10k scientific horizon is not assumed informative** (Native SR@10k=0 for both seeds).
