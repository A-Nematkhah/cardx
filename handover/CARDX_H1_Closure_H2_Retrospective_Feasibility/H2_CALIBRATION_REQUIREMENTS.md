# H2 Calibration Requirements

Generated: 2026-12-13T09:09:52.861254+03:30

## Verdict on irreversible early elimination
Existing isolated curves show late bloomers and non-monotonic safety (especially Reward C Control).
**No early checkpoint is yet reliable enough for irreversible candidate elimination.**

## Recommended initial H2 stance
- Prefer **pause-and-resume** / protected probes over Successive Halving–style hard prunes.
- Keep isolated and shared regimes as **separate calibration problems**.
- Do not calibrate a shared-replay scheduler using isolated curves (or the reverse).

## Minimum calibration content (before prospective claims)
1. ≥4 **distinct** reward lineages with matched seeds/panels under a **fixed replay regime**.
2. Complete curves to a common H with fixed checkpoint grid.
3. Include delayed, unsafe, and failed learners (not winners only).
4. Hold out entire lineages for validation (no splitting checkpoints of one curve across calibrate/validate).
5. Prespecify false-elimination / false-acceptance tolerances before seeing validation outcomes.

## Estimated calibration interaction scale (illustrative)
Using measured isolated throughput ≈ 53.81 interactions/s
(Reward C post-hardening measured physical_accounting.json).

| Design | Nominal train | Approx active wall |
| --- | ---: | ---: |
| 4 rewards × 1 seed × 300k isolated | 1,200,000 | ~6.2 h |
| 4 rewards × 2 seeds × 300k isolated | 2,400,000 | ~12.4 h |

Evaluation episodes extra (6 looks × 20 ep × candidates × seeds) must be budgeted separately.
These are **not authorized** here; they bound whether H2 calibration is worth pursuing.

## Ranking evidence status
`H2_RETROSPECTIVE_RANKING_EVIDENCE = INSUFFICIENT`
