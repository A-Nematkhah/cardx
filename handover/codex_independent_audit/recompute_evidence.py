"""Reconcile archived development evidence without deserializing policy pickles."""

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

from cardx.experience.bank import ExperienceBank
from cardx.experience.relabel import RelabelCache, event_aware_reference_spec
from cardx.files import file_sha256
from cardx.reward import compile_numeric_reward
from cardx.scenarios import canonical_digest
from cardx.transitions import iter_shards


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
HANDOVER = ROOT / "handover"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def truth(value):
    return value is True or value == "True"


def metrics(rows):
    success = [truth(row["success"]) for row in rows]
    collision = [truth(row["collision"]) for row in rows]
    overlap = [int(row["geometric_overlap_steps"]) > 0 for row in rows]
    unsafe = [a or b for a, b in zip(collision, overlap)]
    clean = [a and not b for a, b in zip(success, unsafe)]
    for row, u, c in zip(rows, unsafe, clean):
        assert truth(row["unsafe_episode"]) == u and truth(row["clean_success"]) == c
    return {
        "episodes": len(rows), "steps": sum(int(row["steps"]) for row in rows),
        "success": sum(success), "collision": sum(collision), "overlap": sum(overlap),
        "timeout": sum(truth(row["timeout"]) for row in rows),
        "unsafe": sum(unsafe), "clean_success": sum(clean),
        "goal_progress": mean(float(row["normalized_goal_progress"]) for row in rows),
    }


def checkpoint(run):
    link = read(run / "checkpoint_link.json")
    path = run / link["path"]
    manifest_path = path / "checkpoint.json"
    manifest = read(manifest_path)
    identity = read(run / "run.json")["identity"]
    actual = file_sha256(manifest_path)
    assert actual == link["checkpoint_sha256"]
    assert manifest["training_steps"] == link["cursor"]["step"]
    assert manifest["identity"] == identity
    return {
        "path": str(path.relative_to(ROOT)), "steps": manifest["training_steps"],
        "updates": manifest["updates"], "checkpoint_sha256": actual,
        "identity": identity,
        "files": {
            name: {"bytes": (path / name).stat().st_size, "sha256": digest,
                   "verified": file_sha256(path / name) == digest}
            for name, digest in manifest["files"].items()
        },
        "sidecar": (path / "shared_experience.pkl").is_file(),
        "shared_marker": (path / "shared_checkpoint_complete.json").is_file(),
    }


def active_archive(run, *, capture_rows=False):
    manifest = read(run / "transitions/manifest.json")
    result = {"head_step": max(s["last"] for s in manifest["shards"] if s["active"]),
              "shard_hashes": {s["file"]: s["sha256"] for s in manifest["shards"]}}
    if capture_rows:
        rows = [batch for _, batch in iter_shards(run / "transitions")]
        result["effective_seeds"] = sorted({int(x) for batch in rows for x in batch["effective_seed"]})
        result["initial_observations"] = {
            str(int(batch["effective_seed"][i])): hashlib.sha256(
                np.asarray(batch["pre_obs"][i], dtype="<f4").tobytes(),
            ).hexdigest()
            for batch in rows for i in np.flatnonzero(batch["episode_step"] == 0)
        }
        return result, rows
    return result


def settlements(path):
    records = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    settled = [row for row in records if row["kind"] == "settle"]
    result = {kind: {k: sum(row.get(kind, {}).get(k, 0) for row in settled)
                     for k in ("train_probe", "development", "reconstruction")}
              for kind in ("used", "committed")}
    for key in ("updates_completed", "updates_started", "cpu_seconds", "wall_seconds", "reset_calls"):
        vals = [row[key] for row in settled if row.get(key) is not None]
        result[key] = sum(vals) if vals else None
    result["unsettled"] = [row["attempt_id"] for row in records if row["kind"] == "reserve"
                           and all(s["attempt_id"] != row["attempt_id"] for s in settled)]
    return result


def keys(rows, field):
    return {str(row[field]) for row in rows}


def reconcile_experiments():
    panels = {}
    archived = {}
    case_fields = ("effective_seed", "initial_state_sha256", "initial_observation_sha256")
    for number, stage in [(1, "phase_02"), (2, "phase_02a2")]:
        folder = HANDOVER / stage
        run = folder / f"evidence/native_seed{number}"
        with (folder / "NATIVE_EPISODE_RESULTS.csv").open(newline="", encoding="utf-8-sig") as file:
            groups = defaultdict(list)
            for row in csv.DictReader(file):
                groups[int(row["training_steps"])].append(row)
        archive, _ = active_archive(run, capture_rows=True)
        archived[f"native_{number}"] = {"curves": {k: metrics(v) for k, v in groups.items()},
                                        "checkpoint": checkpoint(run), "archive": archive,
                                        "journal": settlements(folder / "evidence/budget/attempts.jsonl")}
        panels.update({f"native_{number}_{k}": {f: keys(v, f) for f in case_fields} for k, v in groups.items()})

    phase = HANDOVER / "phase_03c1/evidence"
    for arm in ("donor", "goal_A", "goal_B", "safety_A", "safety_B"):
        run = phase / arm
        archive, _ = active_archive(run, capture_rows=True)
        archived[arm] = {"checkpoint": checkpoint(run), "archive": archive,
                         "curves": {}, "training": read(run / "final_train_summary.json")}
        for boundary in (10_000, 25_000):
            path = run / f"eval_{boundary:012}.json"
            if not path.is_file():
                continue
            data = read(path)
            details = metrics(data["episodes"])
            assert details["steps"] == data["aggregate"]["environment_steps"]
            archived[arm]["curves"][boundary] = details
            panels[f"{arm}_{boundary}"] = {f: keys(data["episodes"], f) for f in case_fields}
        if arm == "safety_B":
            _, factual = active_archive(run, capture_rows=True)
            pre = np.concatenate([batch["pre_obs"] for batch in factual])
            nxt = np.concatenate([batch["next_obs"] for batch in factual])
            movement = np.linalg.norm(nxt[:, :2] - pre[:, :2], axis=1)
            archived[arm]["training_motion"] = {
                "rows": len(movement), "moved_steps": int((movement > 1e-6).sum()),
                "mean_displacement_m_per_step": float(movement.mean()),
                "total_displacement_m": float(movement.sum(dtype=np.float64)),
            }
    for info in archived.values():
        assert all(i["verified"] for i in info["checkpoint"]["files"].values())
    dev_seeds = set().union(*(set(map(int, p["effective_seed"])) for p in panels.values()))
    intersections = {
        name: sorted(set(entry["archive"]["effective_seeds"]) & dev_seeds)
        for name, entry in archived.items()
    }
    panel_reference = panels["native_1_10000"]
    seeds = {name: set(info["archive"]["effective_seeds"]) for name, info in archived.items()}
    overlap = {}
    for left, right in [("native_1", "native_2"), ("donor", "goal_A"), ("donor", "goal_B"),
                        ("donor", "safety_A"), ("donor", "safety_B"), ("goal_A", "goal_B"),
                        ("safety_A", "safety_B"), ("goal_A", "safety_A")]:
        shared = seeds[left] & seeds[right]
        a = archived[left]["archive"]["initial_observations"]
        b = archived[right]["archive"]["initial_observations"]
        overlap[f"{left}/{right}"] = {
            "counts": [len(seeds[left]), len(seeds[right])],
            "shared_effective_seeds": len(shared),
            "shared_seed_range": [min(shared), max(shared)] if shared else [],
            "equal_initial_observation_at_shared_seed": sum(a.get(str(seed)) == b.get(str(seed))
                                                            for seed in shared if str(seed) in a and str(seed) in b),
            "shared_initial_observation_hashes": len(set(a.values()) & set(b.values())),
        }
    write("EXPERIMENT_RECOMPUTATION.json", {
        "runs": archived, "pilot_journal": settlements(phase / "budget/attempts.jsonl"),
        "panel_identity_agreement": {k: {field: len(v[field] & panel_reference[field])
                                        for field in case_fields} for k, v in panels.items()},
        "train_dev_seed_intersections": intersections,
        "train_dev_initial_observation_intersections": {
            name: len(set(info["archive"]["initial_observations"].values())
                      & set().union(*(p["initial_observation_sha256"] for p in panels.values())))
            for name, info in archived.items()
        },
        "cross_run_overlap": overlap,
        "pilot_initialization_receipt": read(phase / "INIT_PARAM_EQUALITY.json"),
    })


def reconcile_reward():
    run = HANDOVER / "phase_rq1/evidence/event_aware_online"
    archive, shards = active_archive(run, capture_rows=True)
    n = sum(len(batch["sac_reward"]) for batch in shards)
    bank = ExperienceBank.from_transition_archive(
        run / "transitions", bank_id="rq1-audit", replicate_id="rq1-audit",
        capacity=n, env_contract="crowdnav-h10-obs116-act2", ingestion_policy="complete",
        exclude_incomplete_episodes=False,
    )
    index = np.arange(n)
    actual = RelabelCache(event_aware_reference_spec()).label_batch(bank, index)
    archive_rows = {name: np.concatenate([batch[name] for batch in shards]) for name in (
        "pre_obs", "next_obs", "sac_reward", "sim_collision", "geometric_overlap",
        "success", "truncated", "terminated", "timeout",
    )}
    unsafe = archive_rows["sim_collision"] | archive_rows["geometric_overlap"]
    pre, nxt = (archive_rows[name].astype(np.float64) for name in ("pre_obs", "next_obs"))
    progress = 2 * np.clip(
        np.linalg.norm(pre[:, :2] - pre[:, 4:6], axis=1)
        - np.linalg.norm(nxt[:, :2] - nxt[:, 4:6], axis=1), -.25, .25,
    )
    formula = np.where(unsafe, -20.0, np.where(archive_rows["success"], 10.0, progress)).astype(np.float32)
    stored = archive_rows["sac_reward"]
    mismatches = lambda left, right: int(np.count_nonzero(left.view(np.uint32) != right.view(np.uint32)))
    assert n == 256 and mismatches(actual, stored) == mismatches(formula, stored) == 0
    write("REWARD_AND_REPLAY_VERIFICATION.json", {
        "archive": archive, "source_run_identity": read(run / "run.json")["identity"],
        "transitions": n, "bitwise_float32_mismatches_cache": mismatches(actual, stored),
        "bitwise_float32_mismatches_independent_oracle": mismatches(formula, stored),
        "unsafe": int(unsafe.sum()), "success": int(archive_rows["success"].sum()),
        "terminated": int(archive_rows["terminated"].sum()),
        "truncated": int(archive_rows["truncated"].sum()),
        "geo_only_unsafe_timeout": int((archive_rows["geometric_overlap"] & ~archive_rows["sim_collision"]
                                        & archive_rows["truncated"]).sum()),
        "sb3_version": "2.9.0",
        "target_probe": {"test": "test_installed_sac_critic_target_before_any_update",
                         "geo_only_unsafe_timeout": -15.05, "native_collision_plus_timeout": -20.0},
    })


def reconcile_continuation():
    base = HANDOVER / "phase_rq1/work_package_a/evidence"
    runs = ("a1_continuous", "a2_interrupted")
    snapshots = [read(base / name) for name in ("snapshot_a1.json", "snapshot_a2.json")]
    results = {field: snapshots[0][field] == snapshots[1][field] for field in snapshots[0]}
    archives = [[shard for _, shard in iter_shards(base / run / "transitions")] for run in runs]
    columns = {name: np.concatenate([shard[name] for shard in archives[0]]).tobytes() ==
               np.concatenate([shard[name] for shard in archives[1]]).tobytes()
               for name in archives[0][0]}
    assert all(columns.values()) and all(results.values())
    write("CONTINUATION_RECOMPUTATION.json", {
        "snapshots_equal": results, "fact_archive_bytewise_equal": columns,
        "checkpoints": {name: checkpoint(base / name) for name in runs},
        "journal": settlements(base / "budget/attempts.jsonl"),
    })


def reconcile_phase0_and_catalog():
    catalog = []
    with (HANDOVER / "phase_02b/REWARD_CATALOG.csv").open(newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            origin = row["source_provenance"].split(" (")[0]
            path = Path(origin)
            if origin.startswith("cardx/"):
                path = ROOT / origin.removeprefix("cardx/")
            elif not path.is_absolute():
                path = ROOT / path
            digest = None
            output = None
            if path.is_file():
                source = path.read_text(encoding="utf-8")
                digest = hashlib.sha256(source.encode()).hexdigest()
                if row["reward_id"] != "native_reference":
                    probe = np.zeros(116, dtype=np.float32)
                    output = compile_numeric_reward(source)(probe, np.zeros(2, np.float32), probe)
            catalog.append({"id": row["reward_id"], "ref": origin, "expected": row["source_code_hash"],
                            "normalized_text_sha256": digest, "hash_matches": digest == row["source_code_hash"],
                            "numeric_probe": output})
    phase0 = HANDOVER / "phase_00/evidence"
    source_checks = read(phase0 / "PHASE0_EVIDENCE_CHECKS.json")
    release = phase0 / "release_mock"
    diagnostic = phase0 / "release_diagnostic"
    write("PHASE0_AND_CATALOG_RECOMPUTATION.json", {
        "catalog": catalog,
        "mock_final_selection": read(release / "final_selection.json") if (release / "final_selection.json").exists() else None,
        "diagnostic_final_selection": read(diagnostic / "final_selection.json"),
        "verified_phase0_source_receipt_sha256": file_sha256(phase0 / "PHASE0_EVIDENCE_CHECKS.json"),
        "phase0_receipt_fields": list(source_checks),
    })


def reconcile_rq2():
    phase = HANDOVER / "phase_rq2"
    evidence = phase / "evidence"
    run = evidence / "run_seed13"
    archive_path = run / "transitions"
    manifest = read(archive_path / "manifest.json")
    hashes = {p.name: file_sha256(p) for p in sorted(archive_path.glob("shard-*.npz"))}
    indexed = {s["file"]: {"sha256": s["sha256"], "active": s["active"],
                          "hash_verified": hashes[s["file"]] == s["sha256"]}
               for s in manifest["shards"]}
    batches = [batch for _, batch in iter_shards(archive_path)]
    source_files = {
        p.relative_to(ROOT / "src/cardx").as_posix():
        hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for p in (ROOT / "src/cardx").rglob("*")
        if p.is_file() and (p.suffix == ".py" or (p.parent.name == "prompts" and p.suffix == ".txt"))
    }
    initial_files = {r["path"]: r["sha256"] for r in read(OUT / "INITIAL_SOURCE_HASHES.json")}
    source_files["files.py"] = hashlib.sha256(
        (OUT / "baseline/src/cardx/files.py").read_bytes().replace(b"\r\n", b"\n"),
    ).hexdigest()
    status = read(evidence / "RQ2_RAW.json")
    scouts_seeds = {int(seed) for batch in batches for seed in batch["effective_seed"]}
    prior = read(OUT / "EXPERIMENT_RECOMPUTATION.json")
    write("RQ2_RECOMPUTATION.json", {
        "settlements": settlements(evidence / "budget/attempts.jsonl"),
        "archive_rows": sum(len(b["sac_reward"]) for b in batches),
        "overlap_with_native_training_seeds": {
            run: len(scouts_seeds & set(prior["runs"][run]["archive"]["effective_seeds"]))
            for run in ("native_1", "native_2")
        },
        "active_unsafe": sum(int((b["sim_collision"] | b["geometric_overlap"]).sum()) for b in batches),
        "archive_index": indexed, "unindexed_preserved_shards": {k: v for k, v in hashes.items() if k not in indexed},
        "has_checkpoint_link": (run / "checkpoint_link.json").is_file(),
        "has_pending_checkpoint": (run / "checkpoint_pending.json").is_file(),
        "archived_identity": manifest["identity"],
        "initial_package_digest_with_pre_failure_files_module": canonical_digest(source_files),
        "initial_files_py_sha256": initial_files["src/cardx/files.py"],
        "runner_effective_threads": status.get("torch_num_threads_effective"),
        "runner_deterministic_algorithms": status.get("deterministic_algorithms"),
        "runner_error": status.get("fatal"),
        "freeze_sha256": file_sha256(phase / "RQ2_PROTOCOL_FREEZE.json"),
    })


if __name__ == "__main__":
    reconcile_reward()
    reconcile_continuation()
    reconcile_experiments()
    reconcile_phase0_and_catalog()
    reconcile_rq2()
