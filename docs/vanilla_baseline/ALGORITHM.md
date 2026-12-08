# Algorithm

For each accepted generated reward $r_i(o_t,a_t,o_{t+1})$ and fixed training seed $k$, initialize SAC from scratch. Train for the same $T$ environment transitions using that reward. The SB3 implementation and effective defaults come from the foundation, including 100 warm-up steps. The logged independent evaluation uses the simulator's Native reward and event definitions.

For the combined development episodes of candidate $i$, let $S_i$, $C_i$ and $U_i$ be the mean indicators of success, simulator collision and timeout. With threshold $c$, choose the lexicographic minimum of $(-S_i, C_i, U_i, \mathrm{id}_i)$ among complete candidates satisfying $C_i \le c$. Return `NO_SELECTION` if that set is empty.

```text
for each iteration in the fixed budget:
    request generation, or refinement from the last complete candidate
    extract one Python fence and check the compiled reward on local inputs
    request bounded repairs after invalid responses
    if eligible to train, run fresh SAC once per configured seed
    independently evaluate on the fixed development reservation
    save measured feedback and use it in the next prompt
select deterministically from completed development results
```

A failure is recorded with its resource evidence. No ranking uses raw training returns. Training interruption restores only the same candidate and configuration. The optional after-selection operator evaluates a reserved panel without feeding its outcomes into discovery.
