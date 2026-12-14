# Resource Instrumentation Design (Proposal)

Generated: 2026-12-09T00:20:49.745957+03:30

Aggregate counters: bank_construction_s, relabel_s, cache_hits/misses, sampler_overhead_s, gradient_updates, env_interaction_s, checkpoint_publish_s, reconstruction, failed_attempts, peak_rss / peak_tree_rss, active_wall_s.

Rules: non-overlapping categories; missing ⇒ `UNAVAILABLE` never 0; measure overhead with a bounded calibration toggle in RQ-1.
