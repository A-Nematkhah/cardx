# Defect reproduction and correction

## A. Deep immutability
Reproduction: mutate `spec.components[0].params["clip_m"]` after `parse_modular_spec`.
Correction: `MappingProxyType` frozen params; `TermSpec`/`ModularRewardSpec.__post_init__` re-validation.
Regression: `tests/test_h4_deep_immutability.py`.

## B. Executable identity binding
Prior identity omitted `composer.py` and executable fixed_task contract; included launch flag.
Correction: `h4_modular_identity_v2` binds composer source + fixed_task contract digests (cached once/process).
Authorization metadata separated via `launch_authorization_metadata`.
Legacy reward digests unchanged. Prior v1 offline receipts preserved separately.

## C. Sealed artifact verification
Correction: atomic publish + `.complete` marker; load verifies receipt vs recomputed identity and runtime digests.
Mutation of JSON after seal rejected.

## D. Authorized H2 live path
Correction: coherent sealed contract `scope=H2_LIVE_OR_SMOKE` + nested `h4_qualification=H4_LIVE_ENGINEERING_QUALIFICATION`.
Standalone H4 scope rejected by LiveExecutionAdapter; H2-only scope rejected by modular admit.
`admit_authorized_modular_live` + `execute_shared_segment(modular_artifact=...)` + adapter wiring.
Env ABI: ModularEventAwareReward uses event_aware_v1 4-arg path; RelabelCache label_batch loads bank events for modular.

## E. Live execution isolation
Each arm segment runs in a fresh worker process so host available-RAM floor (3 GiB) remains achievable.
