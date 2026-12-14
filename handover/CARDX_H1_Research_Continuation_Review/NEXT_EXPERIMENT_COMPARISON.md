# Next Experiment Comparison

Offline decision analysis only. No experiment is authorized by this file.

## Candidates

| ID | Experiment | Core question answered |
| --- | --- | --- |
| A | **Reward C transfer block** (O / P / F; existing A donor) | Does shared experience transfer beyond the A→B family? Separates immature vs mature bank if P included. |
| B | **Another Reward B seed** (third matched O vs F on B) | Conditional repeatability of H1 under same family/donor/panel design. |
| C | **Alternative donor on Reward B** (new donor seed or different source reward → same B) | Donor-luck / source-identity sensitivity for the existing recipient family. |

Retraining a full new donor is **out of scope** for the immediate next step unless separately authorized; candidate C is listed for information value only.

## Information-value comparison

| Criterion | A · Reward C transfer | B · Extra B seed | C · Alt donor → B |
| --- | --- | --- | --- |
| Tests family transfer | **High** | None | Low (same B) |
| Tests repeatability of A→B | Indirect | **High** | Medium |
| Tests donor variance | Low (fixed bank) | None | **High** (if new donor) |
| Donor compute | **Zero new** (reuse bank) | Zero new | **High** (new 300k class cost) |
| Confounds if both donor & recipient change | Avoided | N/A | High if recipient also changes |
| Advances donor-inclusive economics | Medium (amortization still needs multiple B consumers; C consumers are a different product) | Low | Medium |
| Strategic-review alignment | Preferred next probe in `16_NEXT_EXPERIMENT_RECOMMENDATION.md` | Explicitly weaker alone | Useful later |
| Risk to irreversible architecture | Low if design-only freeze | Low | Low |
| Depends on hardened infra | Yes | Yes | Yes |

## Recommendation (for review, not execution)

**Prefer A (Reward C transfer design)** as the highest information-per-new-interaction probe that does **not** retrain the donor and that addresses the largest scientific hole in H1 (single recipient family).

Use **B** only if the user prioritizes A→B stability before any family change; it leaves transfer unresolved.

Defer **C** until after either (i) C-transfer results motivate source choice, or (ii) an explicit amortization study requires a second bank — and only with a separate donor budget.

Do **not** run A and B in parallel under one authorization without a multiplicity / budget freeze.

## Decision rule after an authorized A block (preview)

- If P or F clearly helps vs O without harm stop → pursue bounded confirmatory design (more seeds / panels) before claiming transfer.
- If only F helps → mature-bank hypothesis; immature prefix insufficient.
- If neither helps → suspend shared-experience claims for this C adaptation; keep negative result.
- If all arms fail learnability at 300k → C learnability unresolved; do not “repair C until it works” inside the same authorization.
