# ORSO • what the pinned program actually schedules

[ORSO, paper and appendix](https://arxiv.org/html/2410.13837v3) · [released driver](https://github.com/Improbable-AI/orso/blob/2be5e520f4dc4159b2061e94dd98f4580858720f/src/train_orso_budget.py). Local ORSO/ at that SHA, MIT. Static reconstruction of main (from L133). No Isaac Gym, generation service or training executed.

## Evidence boundary

The release implements a budgeted evolutionary path. README around 39–50 describes fixed-set work separately. The pinned config tree has config.yaml and Hydra support, lacks the referenced env group carrying cfg.env.mab (L143). Example root defaults include ant, seed 42, dense, budget 5. K, c, discount and actual task steps require resolved configuration. Do not assign observed defaults to missing groups. The following trace covers D³RB within this driver. There are also ETC, epsilon-greedy, UCB, EXP3 and ED²RB branches. The code is evidence for mechanisms, insufficient for an exact executable fixed-set replication.

## Control flow and data

~~~
N = floor(total_timesteps / (num_envs * num_steps))
q = max(1, N // 100)                         # PPO iterations per nominal decision
T = cfg.budget * N
b = 1
while b < T:
    construct reward functions from generated task code and message histories
    create separate fresh PPO agents, optimizers and arm state for this generation
    choose initial arm at random, initialize per-arm visits n=0, mean sentinel=100000
    initialize coefficients d=1, potentials phi=1, delta=.1, arm histories and regret
    while max(arm PPO iteration counts) < N:
        collect rollout and update selected agent, increment its iteration count
        append task consecutive-success statistic cs to arm and current block
        compare to incumbent trace at matching arm age, accumulate reference gap
        if iteration % q == 0 or invalid or any arm reached N or b == T:
            z = sum(gamma^(m-1-k) * cs[k]) / sum(gamma^(m-1-k)), k=0..m-1
            prev[i]=z, best[i]=max(best[i],z)
            mean[i]=(n[i]*mean[i]+z)/(n[i]+1), n[i]+=1
            h = sqrt(log(K log(n) / delta) / n) elementwise
            if mean[i]+d[i]/sqrt(n[i])+c*h[i] < max(mean-c*h): d[i]*=2
            phi[i]=d[i]*sqrt(n[i])
            next = cyclic successor if any n==0 else random argmin(phi)
            save outgoing state, install incoming reward / learner / environment state
            clear block observations
        if later generation and all gap_i/steps_i > ms/sqrt(steps_i)
             and incumbent peak ms exceeds every current observed success: break
        iteration+=1, b+=1
        if b>T: break
    choose argmax of each arm's best block score for feedback
    mark finished if that trace reached N
    compare its peak success to incumbent and pad short incumbent with its last value
    update generation context and iterate subject to remaining budget
~~~

* L306–318, 356–455 set clocks, generation, agents and reward bindings. The initial generation starts from scratch. Subsequent generations combine fresh candidates (integer half) with history-conditioned proposals. Completion of the chosen trace gates usable feedback. New generations reconstruct a population. A mutated reward cannot inherit evidence of the preceding one.
* L455–530, 695–725. The block clock is global within the loop. It can cut a block short. Success comes from environment info on completed episodes, aggregated through per-arm recent histories (deque sized by num_steps), zero when empty and invalid values can be penalized by negative infinity. This is training feedback. Neither independent development episodes nor their actual price enter that budget. Discount weights emphasize the end of one block, then the running estimator weights blocks equally irrespective of their duration. This differs from terminal success and from fitting a slope.
* L726–800. Only the current coefficient is doubled by the test. High potential delays a return, with no assurance of recovery before the cap. The direct vector expression contains log(0) for zero counts and log(K log(1)/δ) at one. Nonfinite bonuses can invalidate the max and comparison even though initial arm coverage is separately forced. ED²RB instead estimates a coefficient from a gap and clips potential growth. No smoothing repair should be presented as the original.
* L804–840 retain separate optimizer, observations, dones and simulator variables and switch the reward implementation. This supports continuing a learner within one generation. It supplies no crash-safe proof for SAC replay, host RNG or Windows. L842–908 use the incumbent curve and a peak, allow early exit before the ordinary b increment and can stop once **one** learner reaches N. The argmax of best blocks may itself be incomplete. Budget counters here cannot certify physical exposure.

## What survives transfer

Assumption 4.2 requires one consistently dominant expected cumulative learner with nondecreasing expected average performance. Other individual observed curves need not increase. Definition 4.3 supplies a simultaneous concentration event. Under these premises Lemma 4.4 and Appendix D bound learner cumulative regret via the best learner's regret coefficient, pull count and concentration term. They give no finite H safe-winner identification guarantee for correlated, repeatedly reused panels or crossover SAC curves. Even a decreasing empirical curve alone does not disprove an expectation assumption. There is no evidence here supporting it.

|Classification|Decision|
|---|---|
|EXACT_UPSTREAM_REPRODUCTION|None claimed. Driver, configuration gaps and task differences above preclude it.|
|SEMANTICALLY_EQUIVALENT_ADAPTATION|At mechanism level only, one reward owns one continuing optimizer and local age, each block charges a shared counter. Storage and units change.|
|ORSO_INSPIRED_ADAPTATION|Comparator C in 11 retains forced exploration, running block evidence, doubling and potential balancing. Bounded counts, endpoint completion, safety, ties and independent scores change its behavior.|
|NEW_CARDX_MECHANISM|D uses calibrated permission to pause, equal-age comparisons, a reserved probe and an H-only lock. It does not use a regret bound.|

The main value is the separation of per-learner progress from global scheduling. Whole-population GPU residency, online generation, winner feedback, peak maximization and padded observations would each break a CARDX constraint.
