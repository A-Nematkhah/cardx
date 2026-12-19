# CARD-X — Research map

Facts = published methods or local recorded outcomes. Proposals = open hypotheses. See `NOVELTY_REGISTER.md` and the literature matrix for detail.

## Hypotheses

| ID | Idea | Nearest literature | Falsifier (summary) |
| --- | --- | --- | --- |
| H1 | Factual experience reuse + relabel | LaRes, PEBBLE, RLPD | No wall-time benefit under matched updates/donor cost, or worse safety |
| H2 | Progressive same-learner schedules | ORSO, SH, EvoNav | No gain vs full retrain, or late-bloomer elimination |
| H3 | Risk-aware joint `TRAIN/EVALUATE/ADD_SEED` | LaRes/ORSO + MF/Safe BAI / rising bandits | Simple baseline matches frontier or risk bounds fail |
| H4 | Modular reward representation | MLREF, SD-KRE, URDP, R*, PBRS | Expressiveness loss or overhead dominates |
| H5 | Selective refinement vs continue parent | Eureka, Text2Reward, CARD | Benefit only from extra training, not decision |

H5's current investigation is closed. Engineering is qualified, positive selective refinement was not exercised in either prospective pilot, scientific effectiveness remains unverified and further experiments are deferred. [Closure](../../handover/CARDX_H5_FINAL_SCIENTIFIC_CLOSURE.md)

**Candidate main novelty:** H3. Enabling modules are not assumed novel by themselves.

## Module → papers → upstream (purpose)

| Module | Why included | Example papers | Local checkout (if any) |
| --- | --- | --- | --- |
| Generation/refine | Executable reward + real feedback baseline | Eureka, Text2Reward, CARD, RF-Agent | Eureka, Text2Reward, CARD, RF-Agent, … |
| Experience reuse | Cut repeated data cost | LaRes, PEBBLE/B-Pref, RLPD | LaRes, BPref, RLPD |
| Progressive training | Avoid full H for every arm | ORSO, Hyperband/ASHA/BOHB | ORSO, Hyperband, …; **EvoNav repo unverified** |
| Risk allocation | Safety + abstention under nonstationary curves | Safe/MF BAI, confseq, rising bandits | partial code; many paper-only |
| Modular reward | Diagnostics / rollback | SD-KRE, URDP; MLREF/R* often paper-only | SD-KRE, URDP |
| Reward theory/safety | Diagnostics, not selectors | EPIC, hacking literature, CPO | EPIC, Safety-Gymnasium, … |
| Navigation env | Task fidelity | CrowdNav, DS-RNN, CrowdNav++ | three independent checkouts |

Index authority: `D:\Thesis\Implementation\cardx_upstream\REPOSITORY_INDEX.csv`.

## Experimental controls (required when testing claims)

- Matched total budget (env steps, updates, wall reported separately).
- Multiple independent training seeds for algorithm-level claims.
- Panel isolation; frozen metrics before confirmatory tests.
- Independent safety measurement (not the optimized reward alone).
- Ablate modules separately before combining.
- Keep failed candidates and incomplete-work costs.

## Historical negative evidence (CARD++, read-only)

Documented in `card-v1.0/docs/cleanup_audit/HISTORICAL_RESEARCH_REGISTER.md`: Gate 1 calibration, CPS, learnability, Micro-RL/judge paths often **NO-GO** as production selectors. Offline scores are not automatic predictors of final policy success/safety. This does **not** forbid all future offline methods, but forbids treating them as mandatory Gate 1 replacements without new calibrated evidence.

## Risks

Literature overlap with LaRes/ORSO; Native learnability failure blocking later phases; negative transfer; false early elimination; BAI assumption mismatch; license blocks on copy; calibration cost exceeding savings.
