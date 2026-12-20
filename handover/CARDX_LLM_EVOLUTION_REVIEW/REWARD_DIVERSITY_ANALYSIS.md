# Reward diversity and training redundancy

There are **3 unique canonical RewardSpecs out of 9 admitted candidates**, with identical executable identities in corresponding slots. The 36 unordered pairs among nine candidates contain **9 exact matches** (three within each reward lineage), and **27 different-identity pairs**. Each Gen 2/3 slot repeated its Gen 1 counterpart. Candidate lineage labels and seeds distinguished fresh learners, with no inherited model weights across generations. [Identity table and seed bindings](PROMPT_AND_IDENTITY_EVIDENCE.json)

| Slot | Weighted active terms |
| --- | --- |
| 0 | clearance_linear 3.5 (margin .20 m, floor −.30 m), progress_delta 2.8, stall .7 (distance .50 m, speed .05 m/s) |
| 1 | clearance_quadratic 4.2 (margin .15 m), progress_clip 1.9 (clip .25 m), goal_distance_penalty .6 |
| 2 | clearance_normalized 1.4 (margin .10 m), progress_clip 3.1 (clip .40 m), stall .9 (distance 1.20 m, speed .10 m/s) |

| Pair | Component set Jaccard | Shared term deltas normalized by registry range | P95 absolute shaping difference across nine training supports |
| --- | ---: | --- | --- |
| 0–1 | 0.0 | none | 5.954–6.971 |
| 0–2 | 0.2 | stall weight .200, speed .172, distance .241 | .074–.106 |
| 1–2 | 0.2 | progress_clip weight .300, clip .152 | 5.984–6.991 |

Required development-transition functional distance is **unavailable**. As a secondary diagnostic, the audit replayed the identical canonical tuple through each composer on every 97th active row through 50k in each of nine immutable **training** archives. Each support contained 516 sampled rows. Protected success and unsafe rows had identical protected labels and zero shaping, and the reported distances exclude those rows. This uniform-in-time sample retains donor-policy and visitation biases. It measures numerical scale on training support, with no claim of functional equivalence on held-out or development distributions. Pairs 0–2 were much closer in magnitude than either comparison with slot 1 even though numerical equality at tight tolerances was zero across these samples. [Numerical table and source supports](DIVERSITY_EVIDENCE.json)

On slot 1's own three early training samples, the clearance term activated on 21/456, 16/471 and 18/472 unprotected rows. Mean clearance contributions were roughly −0.00172, −0.00086 and −0.00111 while the distance term averaged −3.89, −3.83 and −3.94. The progress term averaged +0.30 to +0.32. These observations constrain a hypothesis about scale and sparse activation. They do not show that changing any one term would fix the unsafe behavior or prove a conflict on unseen development trajectories.

The six repeats in Gen 2/3 consumed **900,000 fresh steps** of the 1.35M and **899,400 updates**, plus **27,171 physical / 88,000 charged evaluation steps** and **328 reconstruction steps**. These were unintended repeats for an evolutionary goal. Under distinct seed/panel blocks they still provide useful engineering replication and repeated observations of slot 1's unsafe screen. Variation in same-spec development results combines learner seed, train scenario and evaluation panel variation, so a separate seed effect cannot be recovered. An intentional replication would have been declared before outcomes under a specified seed/panel plan.
