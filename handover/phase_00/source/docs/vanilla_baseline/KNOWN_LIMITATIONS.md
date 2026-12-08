# Known limitations

- REAL_LLM_INTEGRATION = NOT_VERIFIED. Live availability, token framing and model-specific API behavior were outside the offline verification.
- A token reservation uses prompt UTF-8 bytes, a 256-token framing allowance and the configured output cap. It is a conservative local admission estimate, not certified provider tokenization. Reported usage above the reservation stops the run.
- Wall and disk limits are checked between phases. Training and evaluation are not preempted mid-phase. Incomplete process accounting can be unavailable after a hard crash. Retained superseded archive rows count toward transition consumption.
- Exact recovery is for the same compatible runtime, reward and training configuration. Old v0.1 runtime identities use the tagged foundation. The v0.2 checkpoint saves interleaved NumPy states because replay sampling and the simulator share global NumPy randomness.
- Two development episodes per reward establish functionality only. Collision eligibility measures outcomes in observed development cases and gives no active safety guarantee. Learned success and compute savings remain unqualified.
- The final operator command checks reservations and sealed development selection, but this task did not read or execute any final held-out data.
