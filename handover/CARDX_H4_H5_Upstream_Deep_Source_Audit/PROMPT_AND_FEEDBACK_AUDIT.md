# Prompt and feedback audit

Bundled MIT Eureka prompts: `SOURCE_BUNDLE/upstream_permitted/Eureka_9eee428/prompts/`.

## Eureka (code defaults vs paper)

| Item | Default `cfg/config.yaml` | Paper / BIRD annotation |
|---|---|---|
| model | gpt-4-0314 | GPT-4 |
| temperature | 1.0 | (code; paper silent) |
| iteration | **1** | **5** |
| sample | **3** | **16** |
| max_iterations | 3000 | env-dependent PPO length |
| num_eval | 5 | 5 seeds final |

Prompt roles:

- `initial_system.txt` — reward engineer + TorchScript constraints.
- `policy_feedback.txt` — success/component max/mean/min after epoch subsampling.
- `code_feedback.txt` — rewrite / rescale / discard tips.
- `execution_error_feedback.txt` — traceback repair.

**No continue-training prompt.** Feedback always requests a new improved reward.

## CARD (REFERENCE_ONLY; do not redistribute)

`benchmark_prompt/common_prompt.py` `self_reflection_prompt`: analyze feedback; enhance sample efficiency; near-zero success ⇒ rewrite; flat components ⇒ rescale/rewrite/discard; magnitude ⇒ rescale; comment reasons; no invented variables.

Optional preference path can be excluded via CLI.

## SD-KRE

Iteration-phased modular instructions embedded in `sd_kre.py` (basic → refined → full modularity) plus `component_history_context` injection from DB.

## RDA

Official repo lacks prompt templates. Paper/project describe subtask decomposition + VLM analysis reports. BIRD `configs/methods/rda.yaml` is an **unofficial** reconstruction — cite separately.

## Diagnostic paper (PAPER_ONLY)

Appendix D claimed to contain exact templates (basic vs informed; taxonomy tags). **Not retrieved** (supplement URL missing). Recorded as gap.

## CARDX H4

Strict JSON modular envelope; mock/archived adapter; at most one repair per slot; no live provider required for offline path. Real provider availability remains **NOT_VERIFIED** for scientific runs (PROJECT_STATE).
