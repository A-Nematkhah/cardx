# Engineering Limitations

1. This smoke does **not** establish H2 50k screening reliability.
2. This smoke does **not** establish H1+H2 integrated computational savings.
3. Mode B (in-search donor acquisition) was **not** live-executed; only Mode A existing-frozen-donor switching was qualified.
4. Config.validation_episodes=1 is required by Config construction; **zero** evaluation interactions were authorized or spent.
5. SB3 schedule_horizon (_total_timesteps) is compared and matched under identical 1000-step recovery cadence; it is a bookkeeping field from the last dvance call.
6. Parent BudgetJournal wall excludes some worker-local overhead; worker accounting is attached in RESOURCE_RECONCILIATION.json.
7. Large checkpoints and the full donor archive are referenced by path/digest and are **not** duplicated in this handover zip.
