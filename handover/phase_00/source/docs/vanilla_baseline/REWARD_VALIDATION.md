# Reward validation

Require a single nonempty Python fence. Compile via the foundation's numeric AST subset and check directly indexed literal accesses to observations and commands. Execute twice on five deterministic arrays and require finite scalar totals and finite optional components.

The inputs cover an ordinary step, near-goal position, positive tight clearance, geometric overlap and stationary behavior as a timeout proxy. They are contract probes. Terminal status and elapsed time are unavailable to this reward interface. The AST restricts syntax and operation count, and the probes detect failures on the sampled branches. They do not measure policy quality or guarantee totality on other states.

Failed attempts retain structured validation errors. Only the fixed configurable repair count is allowed. Training rejects a runtime reward failure independently.
