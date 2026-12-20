# Integration changes

The isolated branch starts at the H15 anchor `85d2530` and applies the four Evolution V2 files from `18f4406` as a tracked cherry-pick. No change was made to either original branch.

- `xai_campaign.py` and `xai_generation.py` wire Gen1 H4 and Gen2/3 V2 to the same durable transport and campaign path. An opt-in grant binds V2 to H15, internal donor acquisition and three generation requests. Future live execution requires a separate successful provider qualification binding.
- `evolution_campaign.py` verifies the V2 envelope, keeps original dispositions, passes canonical bare specs to H4 and builds cumulative memory solely from development worker traces. Within a generation, charged training accumulates across looks. Past canonical parent identities and verified edits remain in lineage.
- `live_driver.py` allows a V2-filtered subset at the H4 boundary. The original qualification accepts only exact three-key envelopes by default. Thin-3 receives the admitted arms and fixed existing milestones, with no synthetic replacement for missing slots.
- `evaluation.py` and `_integrated_live_eval_worker.py` add optional per-episode scalar diagnostic summaries to development receipts. `evolution_memory.py` permits scoped stalling fields and existing H4 activation/contribution aggregates.
- The new scripts cover deterministic mock envelopes, bounded physical smoke, disposable checkpoint interruption, synthetic full replay capacity and read-only production reporting.

The integrated recommender still requires real-provider requalification. Its output and cumulative-memory size must meet existing token admission guards. Actual reward-learning effectiveness remains unverified.
