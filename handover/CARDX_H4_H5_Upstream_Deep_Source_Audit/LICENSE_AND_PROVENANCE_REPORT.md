# License and provenance

## Redistributed into SOURCE_BUNDLE (permitted)

| Artifact | License | Commit | Action |
|---|---|---|---|
| Eureka prompts | MIT (`LICENSE`) | 9eee428… | Copied prompts + LICENSE notice |
| LaRes `replay_buffer.py` | MIT | ba7f452… | Excerpt + LICENSE |
| SD-KRE `component_analyzer.py` | MIT | 8179ceb… | Excerpt + LICENSE |
| URDP weight helpers | MIT (`LICENSE.txt`) | d967e72… | Excerpts + LICENSE |
| BPref `train_PEBBLE.py`, `replay_buffer.py` | MIT | f3ece2e… | Excerpts + LICENSE |
| ORSO `train_orso_budget.py` | MIT | 2be5e52… | Excerpt + LICENSE if present |
| RDA rewards + site | MIT | 0b5c2ed… | Examples only; no videos |
| BIRD configs | MIT | a24ef82… | Marked **unofficial** for third-party methods |
| CARDX H4 snapshot | CARDX project | worktree | Review copy |

## Reference-only (not redistributed)

| Artifact | Issue |
|---|---|
| CARD | No root LICENSE at pin |
| Text2Reward | No root LICENSE at pin |
| RF-Agent | No root LICENSE at pin |

Inspect locally under `cardx_upstream/`; pointers in `SOURCE_BUNDLE/references_only/`.

## Paper-only

Diagnostic, MLREF, R* — no code redistribution. Paper licenses: Diagnostic HTML lists CC-BY-4.0 for the paper text.

## Policy

No upstream code vendored into `src/cardx/`. No runtime dependency on `cardx_upstream`. Unknown license ⇒ no copy into production.
