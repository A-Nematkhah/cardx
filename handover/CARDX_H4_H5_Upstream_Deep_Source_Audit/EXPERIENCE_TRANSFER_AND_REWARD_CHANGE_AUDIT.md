# Experience transfer and reward-change audit

What actually moves when the reward changes.

| Method | Factual transitions | Old reward labels | Policy params | Critics | Optimizer | Replay contents | Notes |
|---|---|---|---|---|---|---|---|
| Eureka/CARD/SD-KRE/URDP/RF-Agent | New rollouts under new reward | Discarded with old run | Fresh train typical | Fresh | Fresh | Per-run | Default IRD retrain |
| MLREF (paper) | New RL eval per pool variant | N/A modular | Not specified as rolled back | Not specified | Not specified | Not specified | Rollback = **module pool** |
| LaRes | **Kept** in shared buffer | **Multi-index rewards** stored; elite mix sampling | Elite actor can transfer / KL constrain | Elite Q1/Q2 | Ongoing SAC | Shared All_buffer | Strong transfer; different from H5 fresh child |
| PEBBLE | Kept | **Relabeled** by updated reward model | Continues | **reset_critic** after unsupervised phase | Continues after reset updates | Relabeled buffer | Learned reward ≠ typed child |
| ORSO | Per-arm training under budget | Per-arm | Arm-specific | Arm-specific | Arm-specific | Arm logs | Selection among rewards |
| CARDX H1/H2/H4 | Shared factual bank | Relabel cache by RewardSpec digest | Recipient trains | Recipient | Recipient | Donor frozen + relabel | Compatible with H5 child |
| CARDX H5 proposed | Reuse donor facts | Relabel under **child** identity | **Fresh child learner** | Fresh | Fresh | Parent checkpoint selectable | Rollback = select frozen parent, not mutate |

## Compatibility judgment

- **ADAPT** LaRes/PEBBLE insight that factual transitions can survive reward change **via relabel**, already in CARDX `experience/relabel.py`.
- **REJECT** LaRes elite policy/critic warm-start as default H5 child behavior until independently qualified.
- **REJECT** PEBBLE in-place reward-model updates for ModularRewardSpec.
- **ADOPT** H5 rule: new reward identity ⇒ new learner; donor may be relabeled; parent policy retained as frozen comparator/rollback target.
