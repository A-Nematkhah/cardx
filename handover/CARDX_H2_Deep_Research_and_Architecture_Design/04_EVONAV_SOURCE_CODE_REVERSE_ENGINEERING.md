# EvoNav • distinguish paper, reproduction and local variant

[Zhao et al., EvoNav](https://arxiv.org/pdf/2605.11859), §5.1, Algorithm 1 and appendix Tables 3–6. The canonical index has no verified official clone. No author release was verified in this investigation. Local source is **third-party evidence**, outside the 34 canonical repositories. No upstream or local reproduction was run. No permission to copy is inferred.

## Paper path

|Stage|Information and spend|Implication|
|---|---|---|
|I|Eight candidate population, ten generations, Score1 over a fixed trajectory dataset with 100 scenarios × ten trajectories. Selection, crossover, mutation and new random proposals change ancestry.|Dataset evaluation separates syntax and behavior cheaply. Ranking pre-trained traces is vulnerable to distribution shift. Generation count times population is not a count of independent families.|
|II|Lightweight A2C training with 8,000 steps, 50 evaluation episodes up to 100 steps per evaluation, 16 refinement rounds. Rollout metrics include success, navigation time, path length, intrusion and social distance. Feedback drives LLM refinement and ranking. The paper passes the evolved population forward and uses a final multi-objective LLM ranking after full refinement.|A full invocation can spend 5,000 evaluation transitions on top of training. A different reward in the next round starts a different comparison.|
|III|Fresh PPO, paper scale 10⁷ steps, 500 episodes, three rounds and crowd counts 5/10/15/20 in the evaluation design.|Record actual jobs and scenario sweeps individually. A sweep is a domain change. It cannot be counted as simply continuing the stage II optimizer.|

The curriculum presumes cheap ranking or refinement keeps enough promising lineages for expensive evaluation. Later quality can reflect additional training, a new policy class, a different reward and shifted scenarios. Stagewise gains cannot identify the causal contribution of the scheduler.

## Actual code examined

../EvoNav-Classic and ../Evonav_AMFRS report HEAD 951f93b218efa75d545308969911da9ff4932cb7. The latter points at [a local reproduction's remote](https://github.com/A-Nematkhah/evonav-baseline/tree/951f93b218efa75d545308969911da9ff4932cb7). ../Evonav_baseline at 0dcf2c7ed55b0f3316d281621130054c61aa32c1 is a separate AMFRS variant. See CLASSIC_BASELINE.md and the working files under ../EvoNav-Classic/evonav_env/crowd_nav/reward_search/. Shared HEAD alone cannot prove identical working trees.

1. pipeline.py EvoNavRunConfig L45–117 and _score_fn L158–177 distinguish dataset scoring from opt-in smoke scores. EvoNavPipeline.run L204–470 creates stage runners, serializes populations and ranking/history, passes stage1_pop into the next runner and stage2_pop into stage III and writes best IDs. A best artifact is separate from the population handed forward. Stub metrics cannot validate rank prediction.
2. stage2.py train_and_eval L318–400 branches into A2C or PPO construction. refine_candidate L718, run_round L854 and run L978 associate feedback, parents, rounds and candidates. These are repeated training/refinement calls. There is no same-SAC state across stages.
3. stage3.py L63–66 distinguishes the **500k** implementation setting from the 10M paper scale. train_and_eval L335, PPO creation L388, refine_candidate L617, run_round L729, sweep L855 and run L882 are separate operations. Count any sweep on top of training.
4. pipeline.py _best_by_last_metrics L475–495 maximizes SR − CR − 0.5 TR from metadata, then tries parent IDs and the current ID in last-round history, finally a score fallback. A zero fallback score is falsey. Refined children can be credited with parent metrics. The scalar also permits a high-success entrant to compensate for harm. Neither behavior is an independent safety gate.

## H2 extraction

Adopt a cheap-to-expensive evaluation ledger, immutable parent identifiers, stage summaries and a distinct final verification. Charge every evaluation. Pass the exact same candidate, SAC state, H10 task and objective forward. A changed reward creates a different registry entry outside an active search. Reject Score1 gating, proxy-policy transfer, mutation, parent-score fallback, multi-density promotion and compensating safety weights. Freeze four identities and compare their outcomes at matched ages. This takes a research pattern from EvoNav without claiming to reproduce its pipeline.
