# H5 matched-budget pilot

Protocol proposal for review. Training authorization, final pilot freeze and data collection are pending.

## Blocks and execution

Use the frozen CrowdNav H10 task, CPU SAC, canonical evaluation semantics and the qualified existing frozen donor at 0.5. Use two predeclared independent parent/seed blocks. These proposed assignments must pass scenario and donor disjointness preflight before a launch grant.

| Block | Parent family and canonical specification | Parent network / learner / simulator seeds | Child network / learner / simulator seeds | Development / endpoint base seeds |
|---|---|---|---|---|
| 1 | Clearance and stall. `clearance_normalized@1` margin 0.3 m at weight 1.0, `stall@1` speed 0.05 m/s and goal distance 1 m at weight 0.05. | 4100001 / 4100002 / 4200001 | 4100101 / 4100102 / 4200101 | 4300001 / 4400001 |
| 2 | Progress shaping. `progress_clip@1` clip 0.25 m at weight 2.0. | 5100001 / 5100002 / 5200001 | 5100101 / 5100102 / 5200101 | 5300001 / 5400001 |

Block 1 allows the structural absence condition and leaves learning and safety conditions empirical. Block 2 is a goal-present control for the same decision rule. Both use a shared 100k parent prefix with paid looks at 50k and 100k. Use 20 development episodes at val cases 0–19 per look and 100 independent development endpoint episodes at val cases 0–99 under the endpoint seed. Match cases, actual seeds, physical initial-state hashes, evaluation configuration and evaluator source across arms within each block. Bind each look to the approved plan, actual checkpoint, settled evaluation and review cutoff. Fail closed on missing identity, episode fields, unverified units or settlement.

| Arm | At the decision boundary | Remaining allowance and endpoint |
|---|---|---|
| NEVER_REFINE | Keep the parent reward and eligible checkpoint. | Continue 200k to parent age 300k. |
| ALWAYS_REFINE | Request exactly one bounded edit under the common proposal protocol after the shared integrity and severe-safety guard. | Fresh child trains for up to 200k. If the single edit fails admission, continue the admissible parent within that same allowance. |
| SELECTIVE_REFINE | Freeze the original ordered decision receipt before revealing proposal contents or future outcomes. Use the same candidate edit protocol on ALLOW. Continue on no-edit, improving or unresolved outcomes if the parent is admissible. | Fresh child to 200k or continued parent to 300k. If the edit fails admission, apply the same admissible-parent fallback. |

Hold all affected arms when the common integrity or severe-safety guard fails. Preserve actual time and charges of stopped branches. Use fresh SAC networks, optimizers, replay and RNG for every child. Require exact identity and reconstruction for continued parents. The 200k child endpoint has a different training age from the 300k parent endpoint. The pilot has development endpoints only. If the gate permits zero edits across both blocks, report `NOT_EXERCISED`.

## Common manual proposal

One shared manual proposal opportunity per block at 100k for all arms, with the selective decision sealed before the response is revealed. Record the full prompt and input evidence digest. The researcher supplies one immutable raw response and attests model name/version, interface, time, known token usage and known actual cost. Archive prompt and response hashes, author, timestamps, rejection reason and validation receipts. Unknown cost or tokens stay unknown. Run zero programmatic provider calls and zero local model executions. Keep the shadow proposal with the never-refine audit trail and exclude it from its learner.

Use one typed operation through H4 and immutable lineage. For the clearance/stall family the common protocol permits precisely `ADD progress_clip@1` with clip 0.25 m and weight 2.0. For the progress family the always-refine proposal may change the weight of the existing term once, within the predeclared interval [1.0, 3.0], excluding 2.0. Selective retains its original ADD-only scope and its goal-present no-trigger rule. Validate typed schema and protected task/event semantics. No additional manual request on malformed or rejected output. Charge the block proposal logically to each arm and physically once when shared. Preserve raw cost and operator time even for rejections.

## Analysis to freeze before launch

Use the parent/seed block as the unit of replication. Report both paired selective-minus-never and selective-minus-always contrasts per block and their equal-weight descriptive mean. Show training and endpoint data by arm, with development episode distributions as within-policy description. Report elapsed wall time and attempted/committed training interactions, gradient attempts/completions, resets, reconstruction, relabeling, evaluation actual/charged cost, historical donor acquisition and recipient share, proposal frequency, rejections, tokens/cost and overall cost inclusive of donor. Report all endpoint outcomes, including interrupted, rejected and abstaining branches, and preserve the frozen paired denominator. Missing endpoints yield unresolved contrasts.

Proposed descriptive advancement rule for review and freeze. Require both blocks complete, at least one valid selective edit exercised, and no block with more unsafe outcomes than either comparator on its matched 100-episode endpoint panel. Against **each** comparator require either a mean clean-success increase of at least five percentage points with no block losing more than five points and no increase in logical training allowance, or at least 10% lower all-in logical cost with no block losing more than five clean-success points. A cost claim additionally requires complete measured wall-clock and donor-inclusive accounting under the same attribution basis. Report timeouts, path efficiency and navigation time among clean successes with denominators, and discomfort seconds per episode. Flag any reversal between blocks. Two blocks support a pilot continuation decision only. If dominance is unsupported, retain the simpler eligible workflow and defer the H5 benefit claim.

Demonstrate deterministic equivalence of configuration, seed state, reward, donor relabel, proposal, exact prefix checkpoint and evaluation before physical branch reuse. Retain logical charges per arm and physical ledger totals. An optional, separately authorized **restart-only** comparator would train a fresh learner for 200k under the unchanged parent reward and the child seed protocol. This helps estimate restart effects and adds up to 400k fresh steps plus two endpoint evaluations.

The current integrated Thin-3 controller only implements the per-generation 50k/100k/300k progression. It does not own this matched cross-arm experiment or authenticate physical evaluation receipts into H5 automatically. A sealed execution plan needs that bridge, an independent development evaluator binding, and a proven 200k child frontier before launch. The engineering envelope used for code qualification confers no pilot execution authority.
