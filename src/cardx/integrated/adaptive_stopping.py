"""Deterministic H15 generation control over settled development evidence."""
from dataclasses import asdict, dataclass
from math import sqrt

from cardx.h2.contracts import feasible_task_a
from cardx.h5.contracts import H5Error
from cardx.scenarios import canonical_digest

VERSION = "AGS_V1"


@dataclass(frozen=True)
class StoppingThresholds:
    min_clean_lower: float = 0.80
    max_unsafe_upper: float = 0.12
    max_clean_change: float = 0.05
    meaningful_clean_gain: float = 0.15

    @classmethod
    def from_config(cls, config):
        if not isinstance(config, dict) or set(config) - set(asdict(cls())):
            raise H5Error("Invalid AGS thresholds")
        policy = cls(**config)
        if any(type(x) not in (int, float) or not 0 < x <= 1 for x in asdict(policy).values()):
            raise H5Error("AGS thresholds must be probabilities in (0, 1]")
        return policy


def bounds(count, total):
    """One-sided 95% Wilson screening bounds, using each panel separately."""
    p = count / total
    z = 1.6448536269514722
    divisor = 1 + z * z / total
    center = (p + z * z / (2 * total)) / divisor
    radius = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / divisor
    return max(0., center - radius), min(1., center + radius)


def decide(generation, looks, eligible_proposals, remaining, policy, *, maximum=3):
    """Receipt references are carried in looks; independent evaluation has no input."""
    from cardx.h2.contracts import DEV_EPISODES, H, THIN3_PROMOTE, THIN3_SCREEN

    return _decide(generation, looks, eligible_proposals, remaining, policy, maximum,
                   (THIN3_SCREEN, THIN3_PROMOTE, H), DEV_EPISODES)


def decide_qualification_smoke(generation, looks, eligible_proposals, remaining, policy):
    """Diagnostic decisions on the frozen reduced smoke schedule and actual one-episode looks."""
    from cardx.h2.contracts import THIN3_SMOKE_SCREEN, THIN3_SMOKE_PROMOTE, THIN3_SMOKE_FULL

    return _decide(generation, looks, eligible_proposals, remaining, policy, 2,
                   (THIN3_SMOKE_SCREEN, THIN3_SMOKE_PROMOTE, THIN3_SMOKE_FULL), 1)


def _decide(generation, looks, eligible_proposals, remaining, policy, maximum, milestones, episodes):
    from cardx.h2.contracts import TASK_A_MAX_UNSAFE, TASK_A_MIN_CLEAN

    _, promote, full_age = milestones
    if not 1 <= generation <= maximum <= 3:
        raise H5Error("Invalid AGS generation boundary")
    evidence = sorted(looks, key=lambda row: (row["generation"], row["candidate_id"], row["age"]))
    by_generation = {}
    seen = set()
    for row in evidence:
        key = (row["generation"], row["candidate_id"], row["age"])
        n, clean, unsafe = (row[k] for k in ("episode_count", "clean_success", "unsafe_episodes"))
        if (row["source_role"] != "development" or not 1 <= key[0] <= generation or key in seen
                or key[2] not in milestones or n != episodes
                or any(type(x) is not int or not 0 <= x <= n for x in (clean, unsafe))
                or clean + unsafe > n):
            raise H5Error("AGS received incompatible development evidence")
        seen.add(key)
        by_generation.setdefault(key[0], {}).setdefault(key[1], {})[key[2]] = row

    candidates = {}
    for cid, panels in by_generation.get(generation, {}).items():
        full = panels.get(full_age)
        eligible = full is not None and feasible_task_a(full["clean_success"], full["unsafe_episodes"])
        windows = [panels.get(age) for age in (promote, full_age)]
        target = eligible and all(
            row is not None and row["unsafe_episodes"] == 0
            and bounds(row["unsafe_episodes"], episodes)[1] <= policy.max_unsafe_upper
            and bounds(row["clean_success"], episodes)[0] >= policy.min_clean_lower
            for row in windows
        ) and abs(windows[0]["clean_success"] - windows[1]["clean_success"]) / episodes <= policy.max_clean_change
        candidates[cid] = {"h2_eligible": eligible, "development_target": target}

    def safe_finalists(index):
        return [
            panels[full_age]["clean_success"]
            for panels in by_generation.get(index, {}).values()
            if full_age in panels and panels[full_age]["unsafe_episodes"] == 0
            and feasible_task_a(panels[full_age]["clean_success"], 0)
        ]

    prior, current = safe_finalists(generation - 1), safe_finalists(generation)
    gain_upper = bounds(max(current), episodes)[1] - bounds(max(prior), episodes)[0] if prior and current else None
    if not eligible_proposals:
        reason = "NO_ADMISSIBLE_PROPOSALS"
    elif set(eligible_proposals) != set(candidates):
        reason = "MISSING_DEVELOPMENT_EVIDENCE"
    elif any(c["development_target"] for c in candidates.values()):
        reason = "DEVELOPMENT_TARGET_ATTAINED"
    elif generation == maximum:
        reason = "GENERATION_LIMIT"
    elif not remaining["can_dispatch"]:
        reason = "RESOURCE_EXHAUSTED"
    elif gain_upper is not None and gain_upper < policy.meaningful_clean_gain:
        reason = "STAGNATION"
    else:
        reason = "CONTINUE"
    decision = {
        "controller_version": VERSION, "generation": generation, "maximum_generations": maximum,
        "state": "CONTINUE" if reason == "CONTINUE" else "TERMINAL",
        "reason": reason, "evidence": evidence, "thresholds": asdict(policy),
        "h2_task_a": {"min_clean": TASK_A_MIN_CLEAN, "max_unsafe": TASK_A_MAX_UNSAFE},
        "remaining_resources": remaining, "candidate_eligibility": candidates,
        "admitted_candidates": sorted(eligible_proposals), "adjacent_gain_upper": gain_upper,
    }
    if episodes != 20:
        decision.update(qualification_only=True, panel_size=episodes, milestones=list(milestones))
    return {**decision, "decision_digest": canonical_digest(decision)}
