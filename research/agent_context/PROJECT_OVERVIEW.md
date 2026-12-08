# CARD-X — Project overview

## Research objective

CARD-X investigates **computationally efficient LLM-based reward discovery** for reinforcement learning in mobile robot navigation, starting with CrowdNav H10 and Soft Actor-Critic on a single host CPU.

Primary constraint: reduce total RL computation while preserving task quality and independently measured safety. Hypotheses (shared experience, relabeling, progressive training, risk-aware allocation, modular rewards, selective refinement) are **open proposals**, not proven innovations.

## Why CARD-X exists

CARD++ (`D:\Thesis\Implementation\card-v1.0`) explored offline Gate-1 style reward screening, counterfactual preference scoring, learnability proxies and LLM judges. Several selector paths recorded **NO-GO**. CARD-X is an **independent** package that:

- vendors the H10 CrowdNav/SAC foundation without a CARD++ runtime dependency;
- provides recorded Native training and a Mock Vanilla discovery loop;
- stages research modules only after engineering contracts and Native qualification.

Historical CARD++ metrics must not be transferred as CARD-X scientific evidence.

## Hardware / engineering scope

- Target: serial deterministic CPU SAC; documented host class i7-11700H, 16 GB RAM (GPU not required for the MVP contract).
- Python 3.10, SB3 2.9.0, Torch CPU build as pinned in `pyproject.toml` / Windows constraint file.
- One active learner process; bounded budgets per authorized phase.

## Intended scientific contributions (candidate)

Primary candidate novelty: **risk-aware joint compute allocation** for constrained reward discovery (H3), with enabling hypotheses H1–H2 and H4–H5. See [RESEARCH_MAP.md](RESEARCH_MAP.md) and `research/master_plan/NOVELTY_REGISTER.md`. Novelty is **not claimed** until matched controls and literature verification complete.

## Document roles

| Kind | Location |
| --- | --- |
| Live authorization | `research/master_plan/PROJECT_STATE.json` |
| Staged plan | `research/master_plan/MASTER_IMPLEMENTATION_PLAN.md` |
| Phase evidence | `handover/phase_00/`, `handover/phase_01/` |
| Thesis Chapter 1 (outside repo) | `D:\Thesis\Chapter_01_v1.0.pdf` / `.docx` |
| Literature matrix | `research/master_plan/references/CARDX_Literature_Architecture_Decision_Matrix.md` |
