# Prompt specification

The packaged [task context](../../src/cardx/prompts/task.txt) is prefixed to each request. It defines the 116-element previous and successor states, the 2-element commanded action, the allowed calls and the absence of terminal flags in the reward API.

- [Initial](../../src/cardx/prompts/initial.txt) requests one fenced executable function.
- [Refinement](../../src/cardx/prompts/refine.txt) receives previous source, measured metrics and any previous failure.
- [Repair](../../src/cardx/prompts/repair.txt) receives the rejected response and measured compiler or execution error.

The archived prompts from both turns are in the review ZIP. In the second turn the Mock parses the feedback JSON, verifies the preceding reward, rates and positive update count, then returns the clearance-penalized variant. No prompt receives a final scenario reservation or final outcomes.
