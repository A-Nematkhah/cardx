# Identity and admission

- Legacy A/B/C/E + IV identities unchanged (`event_aware_reward_identity` / panel identities)
- Modular specs get new `h4_modular_v1__…` IDs with `spec_sha256` + `registry_sha256` + kernel hash
- `reject_live_launch()` raises for live/training until authorized
- Three-slot mock admission: exact digests, one repair/slot, no fourth candidate
