# Reward component and patch comparison

| Method | Representation | Patch unit | Identity | Mutation ops | CARDX fit |
|---|---|---|---|---|---|
| H4 ModularRewardSpec | Ordered typed terms `{component,params,weight}` | Whole new immutable spec | content digest | N/A (offline gen) | Base |
| Proposed H5 | Same + parent_metadata | **Single** op: weight/param/add/remove/replace one module instance | new child digest | Local | Target |
| MLREF (paper) | Named modules + weights linear sum | Module add/delete/modify/rewrite; merge | Module name versions | Pool evolution | ADAPT reuse; DEFER pool evo |
| SD-KRE | Eureka-style rew_dict components | Prompted rewrite + DB snippets | Snippet DB | Heuristic importance | REFERENCE telemetry |
| URDP | Components + weights | Structure screen + BO weights | Sample groups | Nested BO | REJECT BO |
| R* (paper) | Modular population | Mutation/crossover + preference param align | Archive fitness | Evolutionary | DEFER |
| RDA examples | Weighted normalized subtask terms in Python | Whole-function rewrite via VLM | File examples only | Evolutionary (paper) | REFERENCE structure examples |
| Eureka/CARD | Free-form / dual code | Whole-function reflection | Best path tracking | Full rewrite | REFERENCE feedback tips |
| LaRes | Population of `compute_reward` | Replace non-elites | Pop index | Evolutionary + transfer | REJECT as H5 default |
| PEBBLE | Neural reward model | Gradient update | Checkpoint steps | Continuous | REJECT for typed specs |

**Patch recommendation:** Keep H5 single-operation typed child. Do not adopt free-form whole-program rewrite as the scientific refine arm (H4 already bounds generation/repair).
