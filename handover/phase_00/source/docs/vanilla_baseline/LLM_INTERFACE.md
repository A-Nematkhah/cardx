# LLM interface

Mock requests are deterministic local fixtures. The initial response uses position progress and refinement adds a clearance term only after the fixture parses the actual preceding reward and validates the measured evaluation fields. The alternate mock profiles exercise repaired or rejected source.

The real adapter uses fixed xAI or OpenAI HTTPS endpoints via the standard library. The configuration fixes provider, model, temperature, completion-token limit, timeout and retry count. Credentials are read from `XAI_API_KEY` or `OPENAI_API_KEY` after explicit `--authorize-paid-api`. The flag is required independently of whether a credential is already configured. Transport status is recorded without exception bodies or HTTP headers. Exact matching secrets and known token patterns are removed from prompt, response and error text.

Before every send, a write-once receipt commits the prompt digest and a token reservation. An HTTP 429 can be retried within both limits. Timeout, ambiguous provider completion, or a pending receipt from a real request blocks automatic resubmission. Reported token counts are recorded separately from reservations. Redirects are rejected. The real provider was not contacted during verification.
