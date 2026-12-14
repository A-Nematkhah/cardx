# Recipient Behavior Analysis

Generated: 2026-12-09T00:07:49.317147+03:30

Offline only. No new simulator interactions.

Source: transition archives under handover/phase_03c1/evidence/*/transitions.

## goal_A
- transitions/episodes: 25000 / 1045
- train success/collision/timeout: 0.0000 / 0.9914 / 0.0086
- mean/median displacement (m): 2.850 / 2.445
- mean goal-approach (m, +closer): 1.768; frac moved away: 0.255
- mean/median executed speed: 0.8656 / 0.8764
- frac near-stationary (mean speed < 0.05): 0.000
- mean clearance: 1.313
- sac_reward mean/std/min/max: -0.8518 / 0.2053 / -1.5590 / -0.0745
- mean discounted return (γ=0.99): -16.9737
- mean action saturation frac (|a|>0.95): 0.299
- terminal geo⊕sim disagreements: geo_not_sim=0, sim_not_geo=100
- component contributions: UNAVAILABLE (not stored in flat archive)
- trajectory polyline beyond recorded per-step obs/velocity: not inferred

## goal_B
- transitions/episodes: 25000 / 995
- train success/collision/timeout: 0.0362 / 0.9588 / 0.0050
- mean/median displacement (m): 3.243 / 2.594
- mean goal-approach (m, +closer): 2.321; frac moved away: 0.222
- mean/median executed speed: 0.8778 / 0.8967
- frac near-stationary (mean speed < 0.05): 0.000
- mean clearance: 1.438
- sac_reward mean/std/min/max: -0.7078 / 0.6173 / -1.5581 / 10.0000
- mean discounted return (γ=0.99): -15.2554
- mean action saturation frac (|a|>0.95): 0.341
- terminal geo⊕sim disagreements: geo_not_sim=0, sim_not_geo=56
- component contributions: UNAVAILABLE (not stored in flat archive)
- trajectory polyline beyond recorded per-step obs/velocity: not inferred

## safety_A
- transitions/episodes: 25000 / 205
- train success/collision/timeout: 0.0000 / 0.4439 / 0.5561
- mean/median displacement (m): 20.314 / 14.227
- mean goal-approach (m, +closer): -16.703; frac moved away: 0.704
- mean/median executed speed: 0.8887 / 0.9170
- frac near-stationary (mean speed < 0.05): 0.000
- mean clearance: 9.022
- sac_reward mean/std/min/max: -0.1371 / 1.6341 / -20.0000 / 0.0000
- mean discounted return (γ=0.99): -13.3084
- mean action saturation frac (|a|>0.95): 0.330
- terminal geo⊕sim disagreements: geo_not_sim=0, sim_not_geo=14
- component contributions: UNAVAILABLE (not stored in flat archive)
- trajectory polyline beyond recorded per-step obs/velocity: not inferred

## safety_B
- transitions/episodes: 25000 / 160
- train success/collision/timeout: 0.0000 / 0.2687 / 0.7312
- mean/median displacement (m): 22.214 / 19.112
- mean goal-approach (m, +closer): -19.888; frac moved away: 0.876
- mean/median executed speed: 0.8703 / 0.8830
- frac near-stationary (mean speed < 0.05): 0.000
- mean clearance: 10.335
- sac_reward mean/std/min/max: -0.0623 / 1.1012 / -20.0000 / 0.0000
- mean discounted return (γ=0.99): -6.9187
- mean action saturation frac (|a|>0.95): 0.287
- terminal geo⊕sim disagreements: geo_not_sim=0, sim_not_geo=10
- component contributions: UNAVAILABLE (not stored in flat archive)
- trajectory polyline beyond recorded per-step obs/velocity: not inferred

### Safety B interpretation (from recorded fields only)
- Not primarily stationary (near-stationary episode fraction = 0).
- High mean speed and large displacement with majority of episodes moving farther from the goal.
- Training timeout-heavy and collision reduced vs Goal arms → consistent with evasive / away-from-goal behavior under safety-only reward.
- Eval@25k unsafe=0 with strongly negative progress aligns with timeout-without-collision patterns.

## Eval panel aggregates (existing JSON only)

- goal_A@10000: SR=0.0 unsafe=1.0 timeout=0.0 progress=0.23356909621702066
- goal_A@25000: SR=0.0 unsafe=1.0 timeout=0.0 progress=0.1374075172980607
- goal_B@10000: SR=0.15 unsafe=0.8 timeout=0.05 progress=0.6017802925324576
- goal_B@25000: SR=0.0 unsafe=1.0 timeout=0.0 progress=0.025268172715944382
- safety_A@10000: SR=0.0 unsafe=0.2 timeout=0.8 progress=-3.3083650556992006
- safety_A@25000: SR=0.0 unsafe=0.35 timeout=0.65 progress=-2.7033756978154413
- safety_B@10000: SR=0.0 unsafe=0.1 timeout=0.9 progress=-2.7952613300389637
- safety_B@25000: SR=0.0 unsafe=0.0 timeout=1.0 progress=-4.4641677313923465

## Donor vs recipient experience shift
- Donor (dense progress) has non-zero train success (~3.2%) and moderate collisions (~64%).
- Goal recipients collide more and succeed less in training than donor.
- Safety recipients show large negative goal-approach versus donor positive approach — distribution shift is large; negative transfer risk is analytically elevated for progress-free safety recipients using a progress-trained donor bank.
- Exact per-transition feature MMD/JS: UNAVAILABLE in this diagnostic pass.
