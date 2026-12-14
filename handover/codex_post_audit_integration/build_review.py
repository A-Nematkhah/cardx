"""Reconcile local evidence and build the verified integration package."""
from dataclasses import asdict
from datetime import datetime
import csv
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np

from cardx.config import Config
from cardx.event_reward import REWARD_ABI, REFERENCE_REWARD_ID
from cardx.files import file_sha256
from cardx.run import _reward_and_identity, deterministic_cpu
from cardx.scenarios import CASE_SIZES, study_panels
from cardx.scout import BOUNDARIES, GIB, LIMITS, ScoutGuard, ScoutLimits
from cardx.transitions import iter_shards


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
AUDIT = ROOT / "handover/codex_independent_audit"
HISTORICAL = ROOT / "handover/phase_rq2/evidence"
ZIP = OUT / "CARDX_Post_Audit_Integration_Review.zip"
BOUNDARY = "WAIT_AT_POST_AUDIT_INTEGRATION_REVIEW_BOUNDARY"
NEW_SOURCE = ("src/cardx/scout.py", "tests/test_post_audit_scout.py",
              "tests/test_post_audit_shared.py", "tests/test_post_audit_publication.py")
PHYSICAL = ScoutLimits(14_400, 60, 24 * GIB, 8 * GIB, 2 * GIB, 2 * GIB, 8 * GIB)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def emit(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def history():
    originals = load(OUT / "HISTORICAL_RQ2_HASHES.json")
    seen = {e["path"] for e in originals}
    assert all(file_sha256(ROOT / e["path"]) == e["sha256"] for e in originals)
    assert seen == {p.relative_to(ROOT).as_posix() for p in HISTORICAL.rglob("*") if p.is_file()}
    run = HISTORICAL / "run_seed13"
    archive = run / "transitions"
    total, seeds, observations = 0, set(), set()
    shards = []
    for entry, batch in iter_shards(archive):
        total += len(batch["training_step"])
        seeds.update(map(int, np.unique(batch["effective_seed"])))
        for index in np.flatnonzero(batch["episode_step"] == 0):
            obs = np.asarray(batch["pre_obs"][index], dtype="<f4")
            observations.add(hashlib.sha256(obs.tobytes()).hexdigest())
        shards.append({"path": entry["file"], "bytes": (archive / entry["file"]).stat().st_size,
                       "sha256": entry["sha256"]})
    orphans = [p for p in sorted(archive.glob("shard-*.npz")) if p.name not in {s["path"] for s in shards}]
    receipt = [json.loads(row) for row in (HISTORICAL / "budget/attempts.jsonl").read_text().splitlines()][-1]
    names = {"checkpoint.json", "model.zip", "replay.pkl.gz", "state.pkl"}
    checkpoint_files = [str(p.relative_to(ROOT)) for p in HISTORICAL.parent.rglob("*") if p.name in names]
    assert total == 30_000 and len(shards) == 3 and len(orphans) == 1
    assert not checkpoint_files and file_sha256(orphans[0]) in {s["sha256"] for s in shards}
    assert (receipt["used"]["train_probe"], receipt["updates_completed"], receipt["reset_calls"],
            receipt["wall_seconds"]) == (30_000, 29_899, 281, 566.4922719000006)
    emit("HISTORICAL_RQ2_PRESERVATION.json", {
        "all_original_file_hashes_unchanged": True, "files_verified": len(seen),
        "archive_rows": total, "active_shards": shards, "unindexed_shard": orphans[0].name,
        "unindexed_sha256": file_sha256(orphans[0]), "checkpoint_files_in_historical_tree": checkpoint_files,
        "published_checkpoint_count": 0, "complete_unpublished_checkpoint_count": 0,
        "recorded_identity": load(run / "run.json")["identity"],
        "receipt": receipt, "valid_development_evaluations": 0, "nonresumable": True,
    })
    return receipt, seeds, observations


def propose(scout_seeds, scout_hashes):
    prior = load(AUDIT / "EXPERIMENT_RECOMPUTATION.json")
    archive = prior["runs"]
    historical, observations, states = set(scout_seeds), set(scout_hashes), set()
    for entry in archive.values():
        historical.update(entry["archive"]["effective_seeds"])
        observations.update(entry["archive"]["initial_observations"].values())
    for file in ("phase_02/NATIVE_EPISODE_RESULTS.csv", "phase_02a2/NATIVE_EPISODE_RESULTS.csv",
                 "phase_03c1/EPISODE_RESULTS.csv"):
        with (ROOT / "handover" / file).open(encoding="utf-8-sig", newline="") as stream:
            for record in csv.DictReader(stream):
                if record.get("effective_seed"):
                    historical.add(int(record["effective_seed"]))
                if record.get("initial_observation_sha256"):
                    observations.add(record["initial_observation_sha256"])
                if record.get("initial_state_sha256"):
                    states.add(record["initial_state_sha256"])
    spans = [[0, 100_000]]
    for seed in sorted(s for s in historical if s > 100_000):
        if spans[-1][1] == seed - 1:
            spans[-1][1] = seed
        else:
            spans.append([seed, seed])
    config = Config(seed=13_001, steps=300_000, checkpoint_every=50_000, shard_size=10_000,
                    threads=1, validation_seed=4_000_000, validation_episodes=20)
    scenario = {"outer_replicate_id": "rq2-fresh-outer", "member_id": "rq2-fresh-outer",
                "development_panel_id": "rq2-fresh-dev", "network_seed": config.seed, "learner_seed": 13_002}
    registry = {"version": 1, "historical_intervals": spans,
                "initial_observation_sha256": sorted(observations),
                "initial_state_sha256": sorted(states), "blocks": {
        "rq2-fresh-outer": {"role": "train", "reservation": {
            "phase": "train", "seed": 2_000_000, "start_case": 0, "resets": 300_001, "case_size": CASE_SIZES["train"],
        }},
        "rq2-fresh-dev": {"role": "development", "reservation": {
            "phase": "val", "seed": 4_000_000, "start_case": 0, "resets": 20, "case_size": CASE_SIZES["val"],
        }},
    }}
    emit("RQ2_FRESH_CONFIG_PROPOSAL.json", asdict(config))
    emit("RQ2_SCENARIO_REGISTRY_PROPOSAL.json", registry)
    scenario["registry_sha256"] = file_sha256(OUT / "RQ2_SCENARIO_REGISTRY_PROPOSAL.json")
    panels = study_panels(registry, scenario, config)
    with deterministic_cpu(config.threads):
        _, identity, _, _ = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID, scenario_contract=scenario,
        )
    emit("RQ2_PROPOSAL_IDENTITY.json", {
        "status": "UNAPPROVED_PROPOSAL", "scenario": scenario, "identity": identity,
        "configuration_file_sha256": file_sha256(OUT / "RQ2_FRESH_CONFIG_PROPOSAL.json"),
        "runner_sha256": file_sha256(ROOT / "scripts/run_rq2_300k_scout.py"),
        "interactions_requested": LIMITS, "resources_proposed": asdict(PHYSICAL),
    })
    emit("SCENARIO_RESERVATION_VERIFICATION.json", {
        "status": "OFFLINE_PASS", "proposal_intervals": panels.intervals,
        "historical_observation_hashes": len(observations), "historical_state_hashes": len(states),
        "recorded_outer_overlap": prior["cross_run_overlap"],
        "rq2_prior_effective_seed_overlap": {name: len(scout_seeds & set(archive[name]["archive"]["effective_seeds"]))
                                            for name in ("native_1", "native_2")},
        "tests": ["study registry overlap/wrap/matched members", "durable cross-role receipts", "separate NumPy stream"],
        "new_initial_state_observations": "NOT_VERIFIED",
    })
    return identity


def receipts(identity):
    suite = ElementTree.parse(OUT / "OFFLINE.junit.xml").getroot().find("testsuite")
    status = {key: int(suite.attrib[key]) for key in ("tests", "failures", "errors", "skipped")}
    assert status["failures"] == status["errors"] == status["skipped"] == 0
    assert sum(node.attrib["name"].startswith("test_native_windows_publication_with_concurrent_reader")
               for node in suite.iter("testcase")) == 2
    emit("RQ2_ADMISSION_VERIFICATION.json", {
        "status": "OFFLINE_PASS", "positive": ["fresh synthetic admission", "resume under same bound identity"],
        "denied": ["generic, stale, expired, identity, output, ceiling and config mismatch",
                   "duplicate fresh run", "changed stored runtime", "exhausted or unsettled budget"],
        "production_without_approval": "DENIED", "output_created": False,
        "authorized_actual_execution": False, "test_receipt": status,
    })
    emit("RUNTIME_IDENTITY_VERIFICATION.json", {
        "status": "OFFLINE_PASS", "identity": identity,
        "checks": ["effective deterministic CPU", "producer/validator comparison", "stored resume mismatch denied"],
        "runtime_same_source_continuation": "NOT_VERIFIED",
    })
    emit("WINDOWS_PUBLICATION_VERIFICATION.json", {
        "status": "NATIVE_WINDOWS_FILESYSTEM_PASS", "platform": "Windows",
        "checks": ["separate CreateFileW deny-delete reader", "transient release and persistent exhaustion",
                   "one flushed staging file", "old target preserved", "real subprocess abrupt exit and orphan",
                   "orphan shard reuse", "unrelated error fail-closed"],
        "maximum_attempts": 6, "nominal_total_delay_bound_seconds": 1.55,
        "historical_lock_holder": "UNAVAILABLE",
    })
    emit("RECOVERY_AND_EVALUATION_VERIFICATION.json", {
        "status": "SYNTHETIC_FAULT_INJECTION_PASS", "recovery_every": 10_000, "boundaries": BOUNDARIES,
        "checks": ["ordinary before/after-link interruption", "index recovery from verified link",
                   "pending policy-only evaluation", "failed physical work charged",
                   "single logical receipt", "aggregation restored without progress",
                   "latest two full bundles and scientific policy retained"],
        "hard_process_exit_with_unknown_budget": "FAIL_CLOSED_PENDING_RECONCILIATION",
        "live_policy_evaluation_or_training": "NOT_VERIFIED",
    })
    with TemporaryDirectory(prefix="cardx-probe-", dir=ROOT / ".t") as tmp:
        path = Path(tmp)
        for i in range(32):
            (path / f"{i}.fixture").write_bytes(b"synthetic")
        # Capture native measurement cost on synthetic files without opening an environment.
        guard = ScoutGuard(path, ScoutLimits(14_400, 60, 10 * GIB, 8 * GIB, 2 * GIB, 2 * GIB, 8 * GIB))
        started = perf_counter()
        for _ in range(10):
            guard(publication=True)
        heavy = (perf_counter() - started) / 10
        started = perf_counter()
        for _ in range(10_000):
            guard()
        hot = (perf_counter() - started) / 10_000
    emit("RESOURCE_GUARD_VERIFICATION.json", {
        "status": "OFFLINE_PASS", "near_step_frequency": 32, "heavy_probe_minimum_interval_seconds": 1,
        "native_synthetic_directory_files": 32, "force_probe_mean_seconds": heavy,
        "hot_guard_per_call_seconds": hot, "measurements": guard.receipt(),
        "fixtures": ["wall", "scratch", "disk", "process-tree RSS", "available RAM"],
        "retry_seconds": "subset of attempt wall", "scientific_child_processes_in_scout_contract": 0,
        "shared_historical_child_receipts": "UNAVAILABLE", "scientific_runtime_cost": "NOT_VERIFIED",
    })
    emit("SHARED_V2_VERIFICATION.json", {
        "status": "OFFLINE_AND_SYNTHETIC_PASS", "checks": [
            "real SharedReplayBuffer cache and reward round trip against synthetic base",
            "hashes, cursor, reward ABI and donor", "transplanted sidecar rejected",
            "incomplete pending rollback retains previous link, failed bundle and diagnostic",
            "immutable NumPy storage and event-aware factual identity",
        ], "production_path": "scripts/run_phase3c1_pilot.py -> recording.publish_checkpoint",
        "uninterrupted_vs_restored_shared_sac": "NOT_VERIFIED",
        "scientific_H1": "NO_GO", "historical_missing_sidecars_created": 0,
    })
    emit("MINIMUM_RUNTIME_VERIFICATION_REQUEST.json", {
        "status": "PROPOSAL_ONLY_NOT_AUTHORIZED", "requested_independent_budgets": [
            {"scope": "standalone 0→128 vs 0→112→128 and one policy-only dev episode",
             "train_probe": 256, "reconstruction": 200, "development": 200, "wall_minutes": 15},
            {"scope": "separate Shared exact-equality test at 128 per arm using a compatible approved existing donor",
             "train_probe": 256, "reconstruction": 200, "development": 0, "wall_minutes": 15},
        ],
        "basis": "100 warm-up steps, 12 updates before split, 16 updates after split; one episode-length prefix ceiling",
        "limits": ["CPU only", "no external API", "no sealed data", "no exploration claim", "no RQ-2 restart"],
    })


def reconcile_canonical(receipt):
    master = ROOT / "research/master_plan"
    ledger, register, state_path, next_action = (master / name for name in (
        "RESOURCE_LEDGER.jsonl", "EXPERIMENT_REGISTER.csv", "PROJECT_STATE.json", "NEXT_ACTION.md",
    ))
    for path in (ledger, register, state_path, next_action):
        assert path.read_bytes() == (OUT / "before" / path.relative_to(ROOT)).read_bytes(), path
    duplicate = "P02A2-native-seed2-01"
    positions = [i for i, line in enumerate(ledger.read_text().splitlines(), 1)
                 if line.strip() and json.loads(line)["attempt_id"] == duplicate]
    assert positions == [22, 23]
    with ledger.open("a", encoding="utf-8", newline="\n") as stream:
        for event in (
            {"kind": "reconcile", "attempt_id": "CARDX-POSTAUDIT-NATIVE2-LEDGER",
             "duplicate_attempt_id": duplicate, "historical_lines": positions, "count_settlement_once": True,
             "source": "handover/phase_02a2/evidence/budget/attempts.jsonl"},
            {"kind": "reconcile", "attempt_id": "CARDX-POSTAUDIT-RQ2-HISTORY",
             "historical_attempt_id": receipt["attempt_id"], "attempted_physical": receipt["used"],
             "committed_learner": receipt["committed"], "gradient_updates": receipt["updates_completed"],
             "resets": receipt["reset_calls"], "attempt_wall_s": receipt["wall_seconds"],
             "valid_evaluations": 0, "resumable_checkpoints": 0, "historical_unused_train": 270_000,
             "remaining_active_authorization": 0, "source": "handover/phase_rq2/evidence/budget/attempts.jsonl"},
        ):
            stream.write(json.dumps(event, sort_keys=True) + "\n")
    with register.open("a", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["P03C1-DONOR-RECONCILED", "Historical blocker superseded by P03C1-BLOCK1",
                         "Ledger reconciliation", "historical", "41001", "CrowdNav H10", "", "", "",
                         "Donor complete and pilot complete; count prior settlement only", "H1_NOT_VERIFIED",
                         "../../handover/codex_post_audit_integration/CANONICAL_LEDGER_RECONCILIATION.md"])
        writer.writerow(["RQ2-300K-INCOMPLETE-RECONCILED", "Failed infrastructure attempt",
                         "Standalone SAC", REFERENCE_REWARD_ID, 13, "CrowdNav H10", "", 300000, 24000,
                         "30000 attempted; 0 committed learner; 0 evaluations; authorization closed", "NO_GO",
                         "../../handover/codex_post_audit_integration/HISTORICAL_RQ2_PRESERVATION.json"])
    state = load(state_path)
    state["updated_at"] = datetime.now().astimezone().isoformat()
    state["next_action"] = BOUNDARY
    state["phase_status"] = "POST_AUDIT_INTEGRATION_AWAITING_REVIEW"
    state["active_rq2_execution"] = {"status": "closed_for_review"}
    state["post_audit_integration"] = {
        "production_integration": "OFFLINE_AND_SYNTHETIC_PASS_RUNTIME_NOT_VERIFIED",
        "rq2": "NO_GO", "h1": "NO_GO", "new_interactions_authorized": 0,
        "historical_rq2_cost_reference": "CARDX-POSTAUDIT-RQ2-HISTORY",
        "report": "handover/codex_post_audit_integration/INTEGRATION_REPORT_FA.md",
    }
    state["blockers"] = [
        "RQ-2 historical attempt closed: 30000 steps, zero valid checkpoints or development evaluations",
        "RQ-2 fresh execution requires a new bound approval; old residual allowance is inactive",
        "Post-audit standalone runtime verification NOT_VERIFIED",
        "H1_BLOCK Shared v2 exact real continuation and full historical child costs NOT_VERIFIED",
        "Historical Shared scientific sidecars unavailable; pre-RQ0 provenance unresolved",
        "Scientific H1 and computational savings NOT_VERIFIED",
    ]
    state["recommended_next"] = "Review production integration and separately consider bounded runtime verification"
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with next_action.open("a", encoding="utf-8") as stream:
        stream.write("\n## مرز جاری پس از ادغام\n\n"
                     "**WAIT_AT_POST_AUDIT_INTEGRATION_REVIEW_BOUNDARY**\n\n"
                     "مرز بالا وضعیت تاریخی تلاش ناقص را حفظ می‌کند. مسیر یکپارچه منتظر بازبینی است. "
                     "RQ‑2 و H1 هر دو NO_GO و هر تعامل تازه نیازمند مجوز جداگانه است. "
                     "[گزارش ادغام](../../handover/codex_post_audit_integration/INTEGRATION_REPORT_FA.md)\n")


def package():
    before = OUT / "before"
    files = sorted({p.relative_to(before).as_posix() for p in before.rglob("*") if p.is_file()} | set(NEW_SOURCE))
    audited = {row["path"]: row for row in load(AUDIT / "SOURCE_CHANGE_MANIFEST.json")["audit_source_changes"]}
    changes, patches = [], []
    for relative in files:
        after, original = ROOT / relative, before / relative
        dest = OUT / "integrated" / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(after, dest)
        current_hash = file_sha256(after)
        old_hash = file_sha256(original) if original.exists() else None
        if old_hash != current_hash:
            old_lines = original.read_text(encoding="utf-8").splitlines(keepends=True) if original.exists() else []
            new_lines = after.read_text(encoding="utf-8").splitlines(keepends=True)
            patches.extend([f"diff --git a/{relative} b/{relative}\n", *difflib.unified_diff(
                old_lines, new_lines, f"a/{relative}" if original.exists() else "/dev/null", f"b/{relative}",
            )])
        changes.append({"path": relative, "before_sha256": old_hash, "integrated_sha256": current_hash,
                        **({"audit_reference": audited[relative]} if relative in audited else {})})
    (OUT / "INTEGRATION_DIFF.patch").write_bytes("".join(patches).encode("utf-8"))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    assert head == (OUT / "INITIAL_HEAD.txt").read_text(encoding="utf-8-sig").strip()
    emit("SOURCE_CHANGE_MANIFEST.json", {
        "git_head": head, "audit_three_way_compare": changes, "close_boundary": BOUNDARY,
        "historical_source_identity_rewritten": False,
    })
    (OUT / "FINAL_GIT_STATUS.txt").write_text(subprocess.check_output(
        ["git", "status", "--short", "--branch"], cwd=ROOT, text=True,
    ), encoding="utf-8")
    excluded = {ZIP.name, "SHA256_MANIFEST.json", "ZIP_VERIFICATION.json"}
    payload = {p.relative_to(OUT).as_posix(): {"bytes": p.stat().st_size, "sha256": file_sha256(p)}
               for p in sorted(OUT.rglob("*")) if p.is_file() and p.name not in excluded
               and "__pycache__" not in p.parts}
    manifest = OUT / "SHA256_MANIFEST.json"
    emit(manifest.name, payload)
    with ZipFile(ZIP, "w", ZIP_DEFLATED) as archive:
        for name in (*payload, manifest.name):
            archive.write(OUT / name, name)
    with ZipFile(ZIP) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == set(payload) | {manifest.name}
        assert json.loads(archive.read(manifest.name)) == payload
        for name, info in payload.items():
            contents = archive.read(name)
            assert len(contents) == info["bytes"] and hashlib.sha256(contents).hexdigest() == info["sha256"]
    emit("ZIP_VERIFICATION.json", {"sha256": file_sha256(ZIP), "archive_members": len(payload) + 1,
                                   "crc_and_sha256": "PASS"})


if __name__ == "__main__":
    receipt, seeds, hashes = history()
    receipts(propose(seeds, hashes))
    if load(ROOT / "research/master_plan/PROJECT_STATE.json")["next_action"] != BOUNDARY:
        reconcile_canonical(receipt)
    package()
