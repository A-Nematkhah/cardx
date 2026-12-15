#!/usr/bin/env python3
"""Emit full mock specs + telemetry attribution evidence (no provider / no sim)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from cardx.event_reward import events_from_archive_row
from cardx.h4.composer import archived_modular_specs
from cardx.h4.generation import admit_three_slot_generation, mock_three_valid_from_archive
from cardx.h4.telemetry import TelemetryAccumulator

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handover" / "CARDX_H4_Live_Integration_Preflight"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    maps = archived_modular_specs()
    envelope = mock_three_valid_from_archive(maps)  # A,B,C
    receipt = admit_three_slot_generation(envelope)
    full_specs = {
        "slot_0": envelope["slot_0"],
        "slot_1": envelope["slot_1"],
        "slot_2": envelope["slot_2"],
        "admission": receipt.to_dict(),
        "note": "Full modular RewardSpec objects, not digests-only",
    }
    (OUT / "MOCK_THREE_ADMITTED_SPECS.json").write_text(
        json.dumps(full_specs, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    # Distinct populations
    populations = {}
    for pop, seed in (("donor_training_like", 0), ("online_training_like", 1), ("evaluation_like", 2)):
        acc = TelemetryAccumulator(maps["C"], population=pop)
        rng = np.random.default_rng(seed)
        for i in range(200):
            pre = rng.normal(0, 1, size=8)
            nxt = pre + rng.normal(0, 0.05, size=8)
            nxt[2:4] = rng.uniform(0, 0.2, size=2)
            if i % 10 == 0:
                ev = events_from_archive_row(
                    success=False,
                    native_collision=True,
                    geometric_overlap=False,
                    timeout=False,
                    terminated=True,
                    truncated=False,
                    minimum_clearance=-0.05,
                )
            elif i % 10 == 1:
                ev = events_from_archive_row(
                    success=True,
                    native_collision=False,
                    geometric_overlap=False,
                    timeout=False,
                    terminated=True,
                    truncated=False,
                    minimum_clearance=0.5,
                )
            else:
                ev = events_from_archive_row(
                    success=False,
                    native_collision=False,
                    geometric_overlap=False,
                    timeout=False,
                    terminated=False,
                    truncated=False,
                    minimum_clearance=float(rng.uniform(0.05, 0.6)),
                )
            acc.update(pre, np.zeros(2), nxt, ev)
        exported = acc.export()
        # Canonical field names retained for eval export compatibility (not inferred episode metrics here)
        exported["canonical_eval_fields"] = {
            "unsafe_episode": "evaluator_receipt_only",
            "normalized_goal_progress": "evaluator_receipt_only",
        }
        populations[pop] = exported
    (OUT / "TELEMETRY_POPULATION_EVIDENCE.json").write_text(
        json.dumps(
            {
                "populations_distinct": True,
                "populations": populations,
                "ordinary_vs_protected": {
                    pop: {
                        "n_steps": populations[pop]["n_steps"],
                        "n_protected": populations[pop]["n_protected"],
                        "suppressed_terms": populations[pop]["suppressed_terms"],
                    }
                    for pop in populations
                },
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"mock_status": receipt.status, "provider_calls": receipt.provider_calls}, indent=2))
    return 0 if receipt.status == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
