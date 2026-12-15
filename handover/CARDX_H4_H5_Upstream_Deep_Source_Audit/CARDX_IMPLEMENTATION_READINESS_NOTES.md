# CARDX implementation readiness (read-only audit)

Snapshot identity: branch/worktree at audit time; H4 sources under `src/cardx/h4/` copied into SOURCE_BUNDLE. **No production modifications.** `src/cardx/h5/` **absent**.

| Area | Status |
|---|---|
| Episode-level evidence | Present via eval/H2 CSVs and training logs |
| Transition-level / component telemetry | H4 telemetry spec + composer `(total, components)`; historical panels may lack per-component fields → mark missing |
| Reward identity / lineage | `ModularRewardSpec` digests; `RewardSpec.modular_*`; `parent_metadata` field available |
| Checkpoint compatibility | Changed reward ⇒ new identity; restore checks donor digests in H2 adapter |
| Generation interfaces | H4 generation 3-slot JSON; mock/archived; live provider NOT_VERIFIED |
| Relabel / donor | `experience/relabel.py` supports modular binding |
| Authorization / resources | auth seal + ledgers; H4 live blocked previously on disk <50 GiB (D now ~97 GiB free at audit) |
| Compatible upstream mechanisms without learner change | Typed child + relabel donor + continuation arm accounting + diagnostic labels on existing metrics |

H5 code should land in an isolated branch after protocol freeze; do not disturb active H4 qualification artifacts.
