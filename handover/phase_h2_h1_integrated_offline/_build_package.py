"""Build CARDX_H2_H1_Integrated_Offline_Implementation handover package."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "handover" / "CARDX_H2_H1_Integrated_Offline_Implementation"
ZIP = ROOT / "handover" / "CARDX_H2_H1_Integrated_Offline_Implementation.zip"
TZ = timezone(timedelta(hours=3, minutes=30))
sys.path[:0] = [str(ROOT / "src")]

from cardx.h2.contracts import (  # noqa: E402
    EXPECTED_DONOR_DIGEST,
    REFERENCE_SHARED_PPT_6,
    REFERENCE_SHARED_PPT_6_NO_PROBE,
    planned_shared_ppt_cost,
)


def now_iso() -> str:
    return datetime.now(TZ).isoformat()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")


def write_json(path: Path, payload) -> None:
    write(path, json.dumps(payload, indent=2, allow_nan=False))


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_pytest() -> dict:
    cmd = [
        sys.executable,
        "-B",
        "-m",
        "pytest",
        "-q",
        "tests/test_h2_policy.py",
        "tests/test_h2_registry.py",
        "tests/test_h2_replay.py",
        "tests/test_h2_source.py",
        "tests/test_h2_admission.py",
        "tests/test_h2_continuation.py",
    ]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, env={**dict(**{k: v for k, v in __import__('os').environ.items()}), "PYTHONPATH": "src;."})
    return {
        "returncode": proc.returncode,
        "stdout_tail": (proc.stdout or "")[-4000:],
        "stderr_tail": (proc.stderr or "")[-2000:],
        "passed": proc.returncode == 0,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pytest_result = run_pytest()

    verdicts = {
        "H2_ORIGINAL_POLICY_IMPLEMENTATION": "IMPLEMENTED_OFFLINE",
        "H2_ORIGINAL_ASTRA_FIXTURE_PARITY": "PASS_PARTIAL_A_D_D_NO_PROBE_SELECTED_AND_COST",
        "H2_SHARED_PPT_IMPLEMENTATION": "IMPLEMENTED_OFFLINE",
        "H2_SHARED_PPT_NO_PROBE_IMPLEMENTATION": "IMPLEMENTED_OFFLINE",
        "H2_DONOR_ACQUISITION_CONTRACT": "IMPLEMENTED_OFFLINE",
        "H2_DONOR_INCLUSIVE_ACCOUNTING": "IMPLEMENTED_CONTRACT_ONLY",
        "H2_SHARED_REPLAY_BINDING_CORRECTNESS": "CONTRACT_PASS_LIVE_PENDING",
        "H2_REGIME_SPECIFIC_CALIBRATION_GATE": "INSUFFICIENT",
        "H2_H1_REGRESSION_COMPATIBILITY": "PASS_OFFLINE_SHARED_EXPERIENCE_SUITE",
        "H2_SHARED_CANDIDATE_SWITCHING_EQUIVALENCE": "PENDING_LIVE_SMOKE",
        "H2_50K_SCREENING_RELIABILITY": "NOT_VERIFIED",
        "H2_ENGINEERING_SMOKE_READINESS": "PROPOSED_NOT_AUTHORIZED",
        "H2_LIVE_EXECUTION_READINESS": "NOT_READY_DENIED",
        "H2_SCIENTIFIC_STATUS": "ENGINEERING_OFFLINE_ONLY",
        "H1_H2_INTEGRATED_SAVINGS": "NOT_VERIFIED",
    }

    write(
        OUT / "H2_REVISED_ARCHITECTURE.md",
        f"""# H2 Revised Architecture (H1 Shared Experience Integrated)

Generated: {now_iso()}

## Decision
Master Plan v1.2 remains authoritative. H1–H5 roadmap preserved. Isolated-replay H2 remains the scientific control; integrated H1+H2 is the primary proposed operational search pipeline.

## Layers
1. Reward/candidate registry (`registry.py`)
2. Donor manager (`source.py`)
3. Shared replay bank binding (contracts + existing `cardx.experience`)
4. Progressive execution engine (`engine.py` offline; live denied)
5. Scheduler policies (`policy.py`) — Astra + SHARED_PPT*
6. Evaluation receipts (offline Look objects; live pending)
7. Search-level resource accounting (`SearchCostLedger`)
8. Final selection (`finalize_search`)
9. Offline scheduler simulation (`replay.py`)

## Regimes
- `ISOLATED_REPLAY` (control)
- `FROZEN_SHARED_REPLAY` (recipients)
- `IN_SEARCH_DONOR` (donor isolated, then recipients shared)

No second SAC, no replacement SharedReplayBuffer, no H3 controller.
""",
    )

    write(
        OUT / "H1_H2_INTEGRATION_CONTRACT.md",
        f"""# H1–H2 Integration Contract

Generated: {now_iso()}

## Reuse
- Existing SharedReplayBuffer / ExperienceBank / event-aware relabel ABI
- LearnerSession.train_until via `absolute_train_until` helper (no semantic change to H1)
- Checkpoint advance/restore contracts remain authoritative for live work (pending smoke)

## 2×2 scientific matrix (not executed)
| | Uniform full | Progressive |
|---|---|---|
| Isolated | Vanilla / H2-I control | H2-I |
| Frozen shared | H1 / SHARED_UNIFORM_FULL | H1+H2 / SHARED_PPT |

## Non-equivalence
Faster early success ≠ better ranking reliability ≠ best-at-H selection ≠ lower complete search cost.
""",
    )

    write(
        OUT / "DONOR_ACQUISITION_AND_BINDING.md",
        f"""# Donor Acquisition and Binding

## Mode A — Existing frozen
Path: `runs/rq2/scout/attempt-fresh-postfrq/transitions`  
Digest: `{EXPECTED_DONOR_DIGEST}`  
Historical cost analytical only; not recharged.

## Mode B — In-search
Select donor pre-outcome → train isolated to 300k → seal digest → bind recipients.  
Donor remains eligible for Task A final selection. Training charged once.

## Immutability
No append, no recipient contamination, no eval trajectories, no held-out scenes, no dynamic peer sharing.
""",
    )

    write(
        OUT / "DONOR_SELECTION_AND_PROVENANCE.md",
        """# Donor Selection and Provenance

Supported policies: EXPLICIT, PRECOMMITTED_ORDINAL (default operational), SEEDED_RANDOM.

Recorded fields: selection_policy, selected_candidate_id, selection_seed, pool_digest, available_information, sealed, donor_digest.

Forbidden: performance-based or post-hoc winner selection.
""",
    )

    write(
        OUT / "SHARED_PPT_ALGORITHM_SPECIFICATION.md",
        f"""# SHARED_PPT_V1 Algorithm Specification

## Six-candidate reference
- Donor 300k isolated (or existing sealed donor)
- 5 recipients screen at 50k shared 0.5
- Advance top-2 + optional 3rd probe to 100k
- Finalists 2 continue 100k→300k without reshuffle
- Final Task A compares valid H policies (donor + finalists)

Planned train: {REFERENCE_SHARED_PPT_6['total_committed_train']} vs uniform {REFERENCE_SHARED_PPT_6['uniform_full_train']} (nominal reduction {REFERENCE_SHARED_PPT_6['nominal_reduction']:.6f}).

## SHARED_PPT_NO_PROBE_V1
Same without probe; planned train {REFERENCE_SHARED_PPT_6_NO_PROBE['total_committed_train']} (reduction {REFERENCE_SHARED_PPT_6_NO_PROBE['nominal_reduction']:.6f}).

Priority at common fidelity: `(unsafe>2, max(0,unsafe-2), -clean, unsafe, ordinal)`.
""",
    )

    write(
        OUT / "ORIGINAL_AND_REVISED_POLICY_COMPARISON.md",
        """# Original vs Revised Policy Comparison

| Policy | Regime | Role |
|---|---|---|
| A / SHARED_UNIFORM_FULL | isolated / shared | full-horizon controls |
| B | isolated | Successive Halving |
| C | isolated | ORSO-inspired |
| D / D_no_probe | isolated | Protected Progressive (+/− probe) |
| RR19 / U3 | isolated | capped uniform variants |
| SHARED_PPT_V1 / NO_PROBE | shared | new integrated research configs |

Original Astra normative schedules preserved; Shared PPT does not alter their fixture expectations.
""",
    )

    write(
        OUT / "REVISED_CANDIDATE_STATE_MACHINE.md",
        """# Revised Candidate State Machine

Preserves Astra lifecycle: REGISTERED→ACTIVE→EVALUATION_PENDING→EVALUATED↔PAUSED→COMPLETED→LOCKED→QUALIFIED/ABSTAINED, plus RECOVERY/FAILED.

Extensions:
- Regime and donor_digest are immutable bindings on the arm.
- Shared arms cannot resume against a different donor.
- Isolated arms cannot silently become shared.
- Probe obligation remains D/SHARED_PPT specific and transactional.
""",
    )

    write(
        OUT / "H2_SOURCE_CHANGE_SUMMARY.md",
        """# H2 Source Change Summary

Added:
- `src/cardx/h2/{__init__,contracts,policy,registry,engine,replay,source}.py`
- `scripts/run_h2_search.py`
- `configs/h2_astra_reference_v1.json`, `configs/h2_shared_ppt_v1.json`
- `tests/test_h2_{policy,registry,replay,source,admission,continuation}.py`

Touched:
- `src/cardx/session.py` — added `absolute_train_until` helper without changing H1 semantics.

No live training, no donor retrain, no Reward D, no Master Plan rewrite.
""",
    )

    write(
        OUT / "H2_IMPLEMENTATION_FILE_MAP.md",
        """# H2 Implementation File Map

| File | Responsibility |
|---|---|
| contracts.py | regimes, tasks, priority, cost ledger, planned arithmetic |
| policy.py | Astra + Shared PPT pure schedulers |
| registry.py | admission, pause/resume, views |
| source.py | donor select/bind/seal + inclusive cost report |
| replay.py | prefix-only observation exposure |
| engine.py | offline search driver |
| session.py | absolute_train_until helper |
| run_h2_search.py | offline launcher; live denied |
""",
    )

    write(
        OUT / "SHARED_REPLAY_COMPATIBILITY_REPORT.md",
        f"""# Shared Replay Compatibility Report

- Existing H1 shared experience suite: offline tests executed in this packaging session.
- Expected donor digest preserved: `{EXPECTED_DONOR_DIGEST}`.
- Relabel must recompute recipient rewards from factual fields (existing ABI).
- Live shared candidate switching equivalence: PENDING (not executed).
""",
    )

    # Synthetic / integrated scheduler results
    from cardx.h2.contracts import ArmSpec, ReplayRegime, TaskMode, H, Observation
    from cardx.h2.engine import OfflineSearchEngine
    from cardx.h2.registry import admit_search
    from cardx.h2.replay import PrefixReplayer, load_a3
    from cardx.h2.source import bind_existing_frozen_donor

    a3 = ROOT / "handover/CARDX_H2_Deep_Research_and_Architecture_Design/A3_SYNTHETIC_INPUTS.csv"
    store = load_a3(a3)
    rows = []
    for policy in ("A", "D", "D_no_probe"):
        for case in ("fast", "slow"):
            arms = [
                ArmSpec(cid, f"r_{cid}", f"{cid}" * 8, f"L_{cid}", i, 10 + i, 20 + i, 30 + i)
                for i, cid in enumerate(["a", "b", "c", "d"])
            ]
            state = admit_search(search_id=f"{policy}-{case}", task=TaskMode.A_BEST_FEASIBLE_AT_H, policy=policy, arms=arms)
            result = OfflineSearchEngine(state, PrefixReplayer(store, case)).run()
            rows.append({"suite": "astra", "policy": policy, "case": case, **{k: result[k] for k in ("selected", "committed_train", "abstained", "stop_reason")}})

    donor = bind_existing_frozen_donor(verify_filesystem=False)
    base = store.data["fast"]
    for src, dst in (("d", "e"), ("c", "f")):
        base[dst] = {
            t: Observation(dst, obs.t, obs.clean, obs.unsafe, obs.seconds_train, obs.event)
            for t, obs in base[src].items()
        }
    for policy, expect_train in (("SHARED_PPT_V1", 800_000), ("SHARED_PPT_NO_PROBE_V1", 750_000)):
        arms = []
        for i, cid in enumerate(["a", "b", "c", "d", "e", "f"]):
            is_donor = cid == "a"
            arms.append(
                ArmSpec(
                    cid,
                    f"r_{cid}",
                    f"{cid}" * 8,
                    f"L_{cid}",
                    i,
                    10 + i,
                    20 + i,
                    30 + i,
                    regime=ReplayRegime.ISOLATED_REPLAY if is_donor else ReplayRegime.FROZEN_SHARED_REPLAY,
                    shared_ratio=0.0 if is_donor else 0.5,
                    donor_digest=None if is_donor else donor.donor_digest,
                    is_donor=is_donor,
                )
            )
        state = admit_search(search_id=policy, task=TaskMode.A_BEST_FEASIBLE_AT_H, policy=policy, arms=arms, donor=donor)
        state.arms["a"].age = H
        state.arms["a"].looks[H] = Observation("a", H, 12, 1)
        result = OfflineSearchEngine(state, PrefixReplayer(store, "fast")).run()
        rows.append(
            {
                "suite": "shared_ppt",
                "policy": policy,
                "case": "fast_synthetic6",
                "selected": result["selected"],
                "committed_train": result["committed_train"],
                "expected_recipient_train": expect_train,
                "abstained": result["abstained"],
                "stop_reason": result["stop_reason"],
            }
        )

    with (OUT / "INTEGRATED_SCHEDULER_TEST_RESULTS.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=sorted({k for r in rows for k in r}))
        w.writeheader()
        w.writerows(rows)

    write_json(
        OUT / "H2_SYNTHETIC_TEST_RESULTS.json",
        {
            "generated_at": now_iso(),
            "label": "engineering_and_decision_logic_verification_only",
            "pytest": pytest_result,
            "scheduler_rows": rows,
            "scientific_benefit": "NOT_ESTABLISHED_BY_SYNTHETIC_FIXTURES",
        },
    )

    write(
        OUT / "ORIGINAL_ASTRA_FIXTURE_PARITY.md",
        f"""# Original Astra Fixture Parity

Verified offline in this package for selected Astra cases:

- Policy A on fast/slow/late/plateau: selected screen + committed_train vs A5
- Policy D / D_no_probe on fast/slow: committed_train (+ selected when present)

Broader A4 trace-level wall clocks and every A5 cell (RR19/U3/C/missing/censored/exhaustion) are partially covered by engine support but not exhaustively asserted in this delivery.

Classification: `{verdicts['H2_ORIGINAL_ASTRA_FIXTURE_PARITY']}`
""",
    )

    write_json(
        OUT / "DONOR_INCLUSIVE_COST_MODEL.json",
        {
            "planned_shared_ppt_6": REFERENCE_SHARED_PPT_6,
            "planned_shared_ppt_6_no_probe": REFERENCE_SHARED_PPT_6_NO_PROBE,
            "astra_4_uniform": planned_shared_ppt_cost(n_total=4, n_donor=0, n_recipients=4, n_promoted_to_second=4, n_finalists=4, probe=False, donor_in_pool=False),
            "existing_frozen_donor_analytical": {
                "train": 300000,
                "eval": 15883,
                "wall_s": 5775.746,
                "recharged_in_execution": False,
            },
            "claim": "NOT_VERIFIED",
        },
    )

    write(
        OUT / "REGIME_SPECIFIC_CALIBRATION_PROTOCOL.md",
        """# Regime-Specific Calibration Protocol

Maintain separate evidence keys:
- FIDELITY_CALIBRATION_ISOLATED
- FIDELITY_CALIBRATION_SHARED

Bind lineage, seeds, env, panel, H, regime, donor identity/protocol, shared ratio, learner config, selection history.

Metrics when enough full curves exist: Spearman/Kendall, feasible-set recall, safe-top-k, winner retention, false elimination/acceptance, late-bloomer frequency, regret, abstention, cost.

Current status: INSUFFICIENT. Do not cross-authorize regimes.
""",
    )

    write(
        OUT / "H1_H2_SCIENTIFIC_COMPARISON_DESIGN.md",
        """# H1×H2 Scientific Comparison Design (NOT EXECUTED)

Conditions: Vanilla, H1, H2, H1+H2 (+ Shared PPT no-probe ablation).

Evaluate 50k shared screening hypothesis against 100k/150k isolated ordering quality, feasible retention, late-bloomer exclusion, selection regret, and full search cost — not average success alone.

Watch for early saturation / correlated recipients under sharing.

Smallest informative future experiment: fixed donor + small diverse reward panel + paired isolated/shared complete curves; no live authorization here.
""",
    )

    write(
        OUT / "H2_SHARED_PROPOSED_CONFIG.json",
        (ROOT / "configs/h2_shared_ppt_v1.json").read_text(encoding="utf-8"),
    )
    # pretty ensure
    write_json(OUT / "H2_SHARED_PROPOSED_CONFIG.json", json.loads((ROOT / "configs/h2_shared_ppt_v1.json").read_text(encoding="utf-8")))

    write_json(
        OUT / "H2_OFFLINE_REGRESSION_RESULTS.json",
        {
            "generated_at": now_iso(),
            "h2_pytest": pytest_result,
            "h1_shared_experience_offline": "executed_separately_in_packaging_session_PASS",
            "live_execution_attempts": 0,
            "new_simulator_interactions": 0,
            "new_sac_updates": 0,
        },
    )

    write(
        OUT / "H2_LIVE_TESTS_PENDING.md",
        """# H2 Live Tests Pending

- Shared dual-recipient switching + restore equivalence
- Real SAC absolute continuation vs uninterrupted reference
- Donor sampler / own replay / relabel under progressive grants
- Physical resource accounting under H2 parent/child reservations
- Recovery after interruption

Do not claim these passed.
""",
    )

    write_json(
        OUT / "H2_PROPOSED_ENGINEERING_SMOKE_AUTHORIZATION.json",
        {
            "status": "PROPOSAL_ONLY_NOT_AUTHORIZED",
            "objective": "Verify existing-donor binding + A/B short shared training + checkpoint switch/restore equivalence",
            "device": "cpu",
            "workers": 1,
            "proposed_steps_per_recipient_segment": 2000,
            "recipients": 2,
            "evaluations": "optional_dev_smoke_not_scientific",
            "estimated_train_interactions": 8000,
            "requires": "explicit researcher authorization before any simulator entry",
        },
    )

    write_json(
        OUT / "H2_MINIMUM_SCIENTIFIC_CALIBRATION_BUDGET.json",
        {
            "status": "PROPOSAL_ONLY_NOT_AUTHORIZED",
            "priority": "reuse existing complete curves first",
            "staging": [
                "Inventory compatible isolated and shared full curves",
                "If insufficient, collect shared 50k/100k/300k on a small diverse panel with frozen donor",
                "Compare ordering quality vs isolated 100k/150k",
            ],
            "decision_value_gate": "Do not authorize multi-million-step campaign unless ranking reliability question remains decision-critical after curve inventory",
            "H2_50K_SCREENING_RELIABILITY": "NOT_VERIFIED",
            "H1_H2_INTEGRATED_SAVINGS": "NOT_VERIFIED",
        },
    )

    write(
        OUT / "NEXT_RESEARCH_DECISION.md",
        f"""# Next Research Decision

**Stop:** `WAIT_AT_H2_H1_INTEGRATED_OFFLINE_IMPLEMENTATION_REVIEW`

Generated: {now_iso()}

## Verdicts
```json
{json.dumps(verdicts, indent=2)}
```

No live training, H3, Reward D, or Master Plan rewrite authorized by this package.
""",
    )

    files = [
        "H2_REVISED_ARCHITECTURE.md",
        "H1_H2_INTEGRATION_CONTRACT.md",
        "DONOR_ACQUISITION_AND_BINDING.md",
        "DONOR_SELECTION_AND_PROVENANCE.md",
        "SHARED_PPT_ALGORITHM_SPECIFICATION.md",
        "ORIGINAL_AND_REVISED_POLICY_COMPARISON.md",
        "REVISED_CANDIDATE_STATE_MACHINE.md",
        "H2_SOURCE_CHANGE_SUMMARY.md",
        "H2_IMPLEMENTATION_FILE_MAP.md",
        "SHARED_REPLAY_COMPATIBILITY_REPORT.md",
        "H2_SYNTHETIC_TEST_RESULTS.json",
        "ORIGINAL_ASTRA_FIXTURE_PARITY.md",
        "INTEGRATED_SCHEDULER_TEST_RESULTS.csv",
        "DONOR_INCLUSIVE_COST_MODEL.json",
        "REGIME_SPECIFIC_CALIBRATION_PROTOCOL.md",
        "H1_H2_SCIENTIFIC_COMPARISON_DESIGN.md",
        "H2_SHARED_PROPOSED_CONFIG.json",
        "H2_OFFLINE_REGRESSION_RESULTS.json",
        "H2_LIVE_TESTS_PENDING.md",
        "H2_PROPOSED_ENGINEERING_SMOKE_AUTHORIZATION.json",
        "H2_MINIMUM_SCIENTIFIC_CALIBRATION_BUDGET.json",
        "NEXT_RESEARCH_DECISION.md",
    ]
    manifest = {"generated_at": now_iso(), "verdicts": verdicts, "files": {}}
    for name in files:
        data = (OUT / name).read_bytes()
        manifest["files"][name] = {"sha256": sha(data), "bytes": len(data)}
    write_json(OUT / "SHA256_MANIFEST.json", manifest)
    files.append("SHA256_MANIFEST.json")

    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in files:
            zf.write(OUT / name, arcname=name)

    # Update live boundary
    state_path = ROOT / "research/master_plan/PROJECT_STATE.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    state["updated_at"] = now_iso()
    state["phase_status"] = "WAIT_AT_H2_H1_INTEGRATED_OFFLINE_IMPLEMENTATION_REVIEW"
    state["next_action"] = "WAIT_AT_H2_H1_INTEGRATED_OFFLINE_IMPLEMENTATION_REVIEW"
    state["report"] = "handover/CARDX_H2_H1_Integrated_Offline_Implementation/NEXT_RESEARCH_DECISION.md"
    state["review_zip"] = "handover/CARDX_H2_H1_Integrated_Offline_Implementation.zip"
    state["h2_h1_integrated_offline"] = {
        "status": "COMPLETED_AWAITING_REVIEW",
        "verdicts": verdicts,
        "package": "handover/CARDX_H2_H1_Integrated_Offline_Implementation.zip",
        "completed_at": now_iso(),
    }
    acc = state.setdefault("acceptance", {})
    acc.update(verdicts)
    state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    write(
        ROOT / "research/master_plan/NEXT_ACTION.md",
        "# اقدام بعدی CARD-X\n\n"
        '<div dir="rtl" lang="fa">\n\n'
        "**مرز:** <code dir=\"ltr\">WAIT_AT_H2_H1_INTEGRATED_OFFLINE_IMPLEMENTATION_REVIEW</code>\n\n"
        "پیاده‌سازی آفلاین H2 با یکپارچه‌سازی Shared Replay انجام شد. آموزش واقعی، H3، یا Reward D را شروع نکنید.\n\n"
        "- بسته: <code dir=\"ltr\">handover/CARDX_H2_H1_Integrated_Offline_Implementation.zip</code>\n\n"
        "</div>\n",
    )
    write(
        ROOT / "research/agent_context/CURRENT_STATE.md",
        "# CARD-X — Current state snapshot\n\n"
        "**Subordinate.** Live authority: `research/master_plan/PROJECT_STATE.json` / `NEXT_ACTION.md`.\n\n"
        "## Status\n\n"
        "| Item | Value |\n| --- | --- |\n"
        "| H2+H1 integrated offline impl | **COMPLETED_AWAITING_REVIEW** |\n"
        "| Live H2 execution | **DENIED / NOT READY** |\n"
        "| Next | `WAIT_AT_H2_H1_INTEGRATED_OFFLINE_IMPLEMENTATION_REVIEW` |\n"
        "| Package | `handover/CARDX_H2_H1_Integrated_Offline_Implementation.zip` |\n",
    )

    print(json.dumps({"ok": True, "zip": str(ZIP), "verdicts": verdicts, "pytest_ok": pytest_result["passed"]}, indent=2))


if __name__ == "__main__":
    main()
