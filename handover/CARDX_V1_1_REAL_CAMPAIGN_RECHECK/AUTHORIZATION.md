# CARD-X V1.1 — Real Production Campaign Authorization

Continue from:

`WAIT_AT_CARDX_V1_1_PRODUCTION_AUTHORIZATION`

Branch: `feature/cardx-v1.1-ags-deb`

Latest qualified commit: `d0679c6`

## Objective

I authorize the final provider qualification, production preflight and first complete real CARD-X V1.1 campaign with AGS and DEB enabled.

Proceed automatically from successful qualification to production execution without requesting another researcher confirmation.

## 1. Final provider qualification

Use the existing secure xAI API key.

- Provider: xAI.
- Model: grok-4.3.
- Reasoning disabled.
- Automatic retries: zero.
- Execute the two previously frozen E1.1 requests.
- Maximum E1.1 expenditure: USD 0.05.
- Qualify the compact H15 Evolution V2 request and response format using at most one additional request, with a separate USD 0.025 ceiling.
- Maximum input: 10,000 tokens per request.
- Maximum output: 2,048 tokens per request.

Freeze the additional H15 qualification payload and its criteria before sending it. Use explicitly identified fixtures or existing eligible development evidence.

Preserve previous HTTP 402 receipts and unresolved reservations separately.

If another HTTP 402, quota failure or material provider qualification failure occurs, stop before production training.

Do not weaken the existing Evolution V2 acceptance criteria.

## 2. Final production preflight

Verify:

- Qualified source and runtime identities.
- H15 environment fingerprint.
- Valid production-capacity receipt.
- RAM and system commit headroom under the existing resource contract.
- Stable resource availability for 60 seconds.
- Required initial disk capacity of 108.75 GiB.
- No conflicting active CARD-X workers.
- Detached Windows execution readiness.
- Checkpoint recovery.
- API access and verified pricing.
- All production authorization and resource reservations.

If any mandatory guard fails, report the exact blocker.

Do not bypass resource guards.

## 3. Authorized production configuration

Launch a fresh self-contained campaign using:

- Environment: H15_RANDOMIZED_V1.
- 15 randomized ORCA pedestrians.
- Workspace: 12 × 12 meters.
- Robot sensing range: 5 meters.
- Native SAC donor acquisition: 300,000 steps.
- Dynamic Experience Bank: ENABLED.
- Bank capacity: 300,000 transitions.
- Qualified 50/50 bank composition contract.
- H1 shared replay ratio: 0.5.
- H2 Thin-3: ENABLED.
- H4 modular rewards: ENABLED.
- Evolution V2: ENABLED.
- Adaptive Generation Stopping: ENABLED.
- Minimum generations: 1.
- Maximum generations: 3.
- Three candidate slots per generation.
- H3: DISABLED.
- H5: DISABLED.
- TAP: DISABLED.
- WRA: DISABLED.
- Concurrent physical workers: 1.

Start from an empty campaign-owned experience bank.

Do not reuse historical H10 donors or smoke-test artifacts.

Preserve all frozen scientific contracts and thresholds.

## 4. Production resource authorization

- Native donor training: maximum 300,000 steps.
- Candidate committed training: maximum 1,350,000 steps.
- Total committed training: maximum 1,650,000 steps.
- Charged training: maximum 1,830,000 steps.
- Charged evaluation interactions: maximum 132,000.
- Reconstruction interactions: maximum 7,200.
- Production LLM requests: maximum 3.
- Production API expenditure: maximum USD 0.10.
- Automatic provider retries: zero.
- Paid repair requests: zero.
- Maximum production authorization window: 21 hours.

The production API budget is separate from the provider qualification budgets.

Persist the execution authorization and resource reservations before launching.

## 5. Launch and monitoring

After all mandatory qualification and preflight checks pass:

1. Issue the production execution grant.
2. Launch the actual campaign through the qualified detached Windows launcher.
3. Ensure it continues independently of the Codex session.
4. Verify the persisted launcher receipt, campaign identity, PID and initial execution state.
5. Monitor training progress, resource usage, checkpoint publication, donor acquisition and provider activity.
6. Preserve logs and resource receipts throughout execution.

Use the existing verified PowerShell commands from the latest runbook.

Do not invent an alternative training implementation.

Do not terminate or restart a healthy campaign unnecessarily.

## 6. Evolutionary execution

Allow Evolution V2 to generate rewards from cumulative development-only evidence.

Validate all proposals through canonical H4 and Evolution V2 admission.

Train and evaluate candidates through H1 and H2.

Execute AGS after each completed generation.

If AGS authorizes continuation, publish the next immutable DEB version before launching the next generation.

If AGS decides to stop, respect the decision and do not issue additional provider requests.

Preserve independent verification isolation.

Do not force selection when no candidate is eligible.

## 7. Completion

Produce a comprehensive campaign report containing:

- Actual generated RewardSpecs.
- Parent-child reward lineage and semantic changes.
- Development results at each checkpoint.
- Independent verification results.
- AGS decisions and stopping reason.
- DEB composition and version history.
- Actual learning curves.
- Safety and timeout metrics.
- Donor-inclusive resource accounting.
- Actual API expenditure.
- Runtime and memory measurements.
- Recovery events and engineering failures.
- Final checkpoint identities.
- Scientific limitations.

Do not access the final held-out dataset.

Do not publish policies, push or merge.

Continue execution until the campaign completes, AGS stops it, or a genuine resource or integrity blocker requires stopping.

Final review boundary:

`WAIT_AT_CARDX_V1_1_REAL_CAMPAIGN_REVIEW`

Provide a Persian summary and preserve the complete evidence package.