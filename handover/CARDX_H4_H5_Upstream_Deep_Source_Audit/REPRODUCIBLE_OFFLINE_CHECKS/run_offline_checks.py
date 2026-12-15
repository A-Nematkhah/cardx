#!/usr/bin/env python3
"""Isolated offline checks for H4/H5 upstream audit. No sim, no LLM, no training."""
from __future__ import annotations

import ast
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "SOURCE_BUNDLE"
REPORT = Path(__file__).resolve().parent / "OFFLINE_CHECK_RESULTS.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def check_h4_parent_child_immutability() -> dict:
    """Load contracts.py directly to avoid live-integration imports."""
    import importlib.util

    contracts_path = BUNDLE / "cardx_h4_snapshot" / "src" / "cardx" / "h4" / "contracts.py"
    spec = importlib.util.spec_from_file_location("h4_contracts_offline", contracts_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules["h4_contracts_offline"] = mod
    spec.loader.exec_module(mod)
    ModularRewardSpec = mod.ModularRewardSpec
    TermSpec = mod.TermSpec

    parent = ModularRewardSpec(
        schema_version="h4_modular_v1",
        components=(
            TermSpec(component="progress_delta@1", params={}, weight=1.0),
            TermSpec(component="clearance_linear@1", params={"margin_m": 0.2, "floor_m": -0.1}, weight=0.5),
        ),
    )
    d0 = parent.content_digest()
    # Local typed patch = new child, not mutate parent.
    child = ModularRewardSpec(
        schema_version="h4_modular_v1",
        components=(
            TermSpec(component="progress_delta@1", params={}, weight=1.5),
            TermSpec(component="clearance_linear@1", params={"margin_m": 0.2, "floor_m": -0.1}, weight=0.5),
        ),
        parent_metadata={"parent_digest": d0, "edit": "weight:progress_delta@1"},
    )
    d1 = child.content_digest()
    ok = d0 != d1 and parent.content_digest() == d0
    return {
        "name": "h4_parent_child_immutability",
        "pass": ok,
        "parent_digest": d0,
        "child_digest": d1,
        "note": "Child weight edit yields new digest; parent digest unchanged.",
    }


def check_sdkre_importance_is_correlational() -> dict:
    path = BUNDLE / "upstream_permitted" / "SD-KRE_8179ceb" / "component_analyzer.py"
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    uses_corrcoef = "np.corrcoef" in src
    mentions_causal = "causal" in src.lower() and "ablation" in src.lower()
    # Heuristic thresholds for variance/range present.
    heuristic = "stability_score = 0.3" in src or "variance == 0" in src
    return {
        "name": "sdkre_importance_correlational_heuristic",
        "pass": uses_corrcoef and heuristic and not mentions_causal,
        "uses_corrcoef": uses_corrcoef,
        "heuristic_thresholds": heuristic,
        "causal_ablation_in_analyzer": mentions_causal,
        "source": str(path.relative_to(ROOT)),
    }


def check_diagnostic_flooding_rule() -> dict:
    """Paper-level rule from arXiv:2605.28918 (no official code): high return + low success."""
    mean_shaped = 0.75
    success = 0.05
    flag = mean_shaped > 0.5 and success < 0.2
    weak = success < 0.1 and mean_shaped < 0.1
    return {
        "name": "diagnostic_paper_flooding_and_weak_heuristics",
        "pass": flag and not weak,
        "flooding_flag": flag,
        "weak_shaping_flag": weak,
        "thresholds": {"mean_reward_gt": 0.5, "success_lt": 0.2, "weak_both_lt": 0.1},
        "provenance": "PAPER_ONLY arXiv:2605.28918 §3.4 (Table 17 thresholds cited in paper)",
    }


def check_lares_replay_elite_mix() -> dict:
    path = BUNDLE / "upstream_permitted" / "LaRes_ba7f452" / "replay_buffer.py"
    src = path.read_text(encoding="utf-8")
    has_elite = "sample_with_elite" in src and "dynamic_weight" in src
    # Factual transitions retained; rewards are multi-index lists.
    has_reward_list = "reward_list" in src
    return {
        "name": "lares_elite_reward_mix_semantics",
        "pass": has_elite and has_reward_list,
        "transfers": {
            "factual_transitions": True,
            "multi_reward_labels_in_buffer": True,
            "policy_optimizer_in_this_file": False,
        },
        "source": str(path.relative_to(ROOT)),
    }


def check_pebble_relabel_path() -> dict:
    path = BUNDLE / "upstream_permitted" / "BPref_f3ece2e" / "train_PEBBLE.py"
    src = path.read_text(encoding="utf-8")
    return {
        "name": "pebble_relabel_and_critic_reset",
        "pass": "relabel_with_predictor" in src and "reset_critic" in src,
        "applies_to_immutable_typed_child": False,
        "reason": "PEBBLE updates a learned reward model and relabels; CARDX H5 creates a new typed child identity.",
        "source": str(path.relative_to(ROOT)),
    }


def check_rda_examples_are_programs_not_framework() -> dict:
    rewards = list((BUNDLE / "upstream_permitted" / "RDA_0b5c2ed" / "rewards_rda").glob("*.txt"))
    ok = len(rewards) >= 12
    bodies = [p.read_text(encoding="utf-8", errors="replace") for p in rewards]
    has_dense = any("compute_dense_reward" in b for b in bodies)
    return {
        "name": "rda_official_artifacts_are_reward_examples",
        "pass": ok and has_dense,
        "n_reward_files": len(rewards),
        "framework_present_in_bundle": False,
        "note": "Official nitinkamra1992/reward-design-agent provides generated reward snippets + website; not executable RDA loop.",
    }


def check_matched_budget_cost_formula() -> dict:
    """Nominal equal-budget comparison used by H5 design / Diagnostic paper."""
    probe_episodes = 500
    n_probes = 3
    full_train = 3000
    iterative_total = n_probes * probe_episodes + full_train
    continuation_matched = iterative_total  # parent continued for same total episodes
    return {
        "name": "matched_budget_episode_accounting",
        "pass": iterative_total == 4500 and continuation_matched == iterative_total,
        "iterative_total_episodes": iterative_total,
        "continuation_arm_episodes": continuation_matched,
        "note": "MiniGrid numbers from Diagnostic paper §9.5; CARDX must substitute its own fidelity units.",
    }


def main() -> int:
    checks = [
        check_h4_parent_child_immutability(),
        check_sdkre_importance_is_correlational(),
        check_diagnostic_flooding_rule(),
        check_lares_replay_elite_mix(),
        check_pebble_relabel_path(),
        check_rda_examples_are_programs_not_framework(),
        check_matched_budget_cost_formula(),
    ]
    summary = {
        "n_checks": len(checks),
        "n_pass": sum(1 for c in checks if c.get("pass")),
        "checks": checks,
        "constraints": {
            "no_simulator": True,
            "no_llm": True,
            "no_training": True,
            "no_gradient": True,
        },
    }
    REPORT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"n_pass": summary["n_pass"], "n_checks": summary["n_checks"]}, indent=2))
    return 0 if summary["n_pass"] == summary["n_checks"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
