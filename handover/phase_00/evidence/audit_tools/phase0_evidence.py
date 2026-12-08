from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter, process_time
from zipfile import ZipFile

import cardx
import numpy as np
import rvo2
from cardx.checkpoint import resolve_identity
from cardx.discovery_artifacts import load
from cardx.discovery_config import Experiment, feedback, selection
from cardx.generation import extract, prompt, validate_source
from cardx.recording import checkpoint_link
from cardx.scenarios import canonical_digest
from cardx.transitions import iter_shards, load_manifest, relabel_shards

root = Path.cwd()
target = root / "handover/phase_00/evidence"
started, cpu = perf_counter(), process_time()


def raw(path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else sha(stream.read())


def git(*args):
    return subprocess.check_output(["git", *args], cwd=root)


head = git("rev-parse", "HEAD").decode().strip()
tracked = git("ls-tree", "-r", "--name-only", "-z", head).decode().strip("\0").split("\0")
with ZipFile(root / ".t/wheels/cardx-0.2.0-py3-none-any.whl") as wheel:
    module_root = Path(cardx.__file__).parent
    installed = {p: (module_root / p.removeprefix("src/cardx/")).read_bytes() for p in tracked if p.startswith("src/cardx/")}
    assert all(installed[p] == wheel.read(p.removeprefix("src/")) == (root / p).read_bytes() for p in installed)
    blobs = {p: git("show", f"{head}:{p}") for p in installed}
    byte_differences = []
    for p, data in installed.items():
        if data == blobs[p]:
            continue
        assert data.replace(b"\r\n", b"\n") == blobs[p].replace(b"\r\n", b"\n")
        byte_differences.append({"path": p, "installed_and_checkout_sha256": sha(data), "git_sha256": sha(blobs[p])})
        overlay = target / "runtime_checkout_eol" / p
        overlay.parent.mkdir(parents=True, exist_ok=True)
        overlay.write_bytes(data)
assert "card-v1.0" not in str(sys.path).lower()
assert not any(re.search(rb"\b(?:from|import)\s+(?:card_plus|code_generation|research)\b", data)
               for name, data in installed.items() if name.endswith(".py"))

prior_zip = root / "handover/CARDX_Vanilla_Baseline_Review_v0.2.zip"
with ZipFile(prior_zip) as z:
    assert z.testzip() is None
    checks = json.loads(z.read("SHA256_MANIFEST.json"))
    assert set(checks) | {"SHA256_MANIFEST.json"} == set(z.namelist())
    assert all(sha(z.read(p)) == h for p, h in checks.items())
    assert all(sha(git("show", f"{head}:{p}")) == checks[p] for p in tracked)
    assert json.loads(z.read("GIT_INFO.json"))["cardx_commit"] == head
    # Explicit allowance for the development selection receipt. It contains no final scenario data.
    protocol = {
        "manifest.json", "resolved_config.json", "experiment_state.json", "final_selection.json",
        "candidate_results.csv", "resource_ledger.jsonl", "summary.md",
    }
    for p in checks:
        if not p.startswith(("evidence/mock/", "evidence/checkpoint-diagnostic/")):
            continue
        parts = Path(p).parts[2:]
        if len(parts) == 1:
            assert parts[0] in protocol
        else:
            assert re.fullmatch(r"iteration_00[01]", parts[1]) and parts[0] == "iterations"
            assert "final" not in Path(p).name and not any("holdout" in item for item in parts)
        out = target / ("release_mock" if p.startswith("evidence/mock/") else "release_diagnostic") / Path(*parts)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(z.read(p))


def execution(row, config, source):
    return {"status": row["status"], "reward_sha256": sha(source.encode()), "metrics": row["metrics"],
            "parent": row["parent"], "gradient_updates": row["gradient_updates"],
            "episodes_per_seed": config.validation_episodes}


def read_release(run):
    envelope = load(run / "manifest.json")
    config = Experiment.from_dict(envelope["configuration"])
    source_directory = run / "iterations"
    candidates = []
    prior = None
    for i in range(2):
        folder = source_directory / f"iteration_{i:03d}"
        row = load(folder / "result.json")
        assert all(file_sha(folder / p) == expected for p, expected in row["evidence"].items())
        request = folder / "requests/request_00/attempt_00"
        charge, response = (load(request / k) for k in ("reservation.json", "response.json"))
        assert charge["prompt_sha256"] == response["prompt_sha256"] == sha(charge["prompt"].encode())
        assert charge["prompt"] == (folder / "prompt.txt").read_text(encoding="utf-8")
        assert response["content"] == (folder / "response.txt").read_text(encoding="utf-8")
        assert config.llm.provider == "mock" and response["usage"] is None
        expected_kind = "refine" if i else "initial"
        assert charge["kind"] == expected_kind
        assert charge["prompt"] == prompt(expected_kind, json.dumps(prior, ensure_ascii=False, indent=2) if i else "")
        source = (folder / "reward.py").read_text(encoding="utf-8")
        assert extract(response["content"]) == source
        probes = validate_source(source)
        valid = load(folder / "validation.json")
        assert valid["status"] == "valid" and valid["attempts"][0]["probes"] == probes
        reports = load(folder / "evaluation.json")
        assert all([r["effective_seed"] for r in report["episodes"]] == [980017, 980018] for report in reports)
        prior = feedback(source, config, reports, row["gradient_updates"])
        assert load(folder / "feedback.json") == prior and row["reward_sha256"] == sha(source.encode())
        candidates.append({**execution(row, config, source), "candidate": row["candidate"],
                           "development_cases": reports[0]["episodes"], "probe_results": probes})
    assert candidates[0]["reward_sha256"] != candidates[1]["reward_sha256"]
    expected = selection(candidates, config.collision_threshold)
    chosen = load(run / "final_selection.json")
    assert {k: chosen[k] for k in expected} == expected and chosen["status"] == "NO_SELECTION"
    return candidates, canonical_digest(asdict(config)), chosen


def costs(run):
    ledger = [json.loads(line) for line in (run / "resource_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    by = {phase: [row for row in ledger if row["phase"] == phase] for phase in
          ("training", "validation", "llm", "training_archive", "iteration")}
    return {
        "training_receipted_steps": sum(r["environment_steps"] for r in by["training"]),
        "training_archive_attempted_steps": sum(r["recorded_steps"] for r in by["training_archive"]) if by["training_archive"] else None,
        "training_archive_active_steps": sum(r["active_steps"] for r in by["training_archive"]) if by["training_archive"] else None,
        "development_evaluation_receipted_steps": sum(r["environment_steps"] for r in by["validation"]),
        "learner_optimizer_iterations": sum(r["optimizer_updates"] for r in by["training"]),
        "process_cpu_seconds_successful_train_eval": sum(r["process_cpu_seconds"] for r in by["training"]+by["validation"]),
        "train_eval_wall_seconds_successful_receipts": sum(r["wall_seconds"] for r in by["training"]+by["validation"]),
        "published_checkpoint_seconds_subset_of_training": sum(r.get("checkpoint_seconds", 0) for r in by["training"]),
        "checkpoint_time_receipts_available": bool(by["training"]) and all("checkpoint_seconds" in r for r in by["training"]),
        "experiment_wall_seconds_cumulative_includes_resumes_if_present": load(run / "experiment_state.json")["wall_seconds"],
        "mock_requests": len(by["llm"]), "reserved_token_proxy": sum(r["reserved_tokens"] for r in by["llm"]),
        "paid_provider_requests": 0, "provider_tokens": None, "usd": 0, "peak_rss_bytes": None,
        "iteration_disk_bytes": sum(r["disk_bytes"] for r in by["iteration"]),
    }


release, config_sha, chosen = read_release(target / "release_mock")
local = root / "runs/vanilla-v02-verified"
local_evidence, local_sha, _ = read_release(local)
assert local_evidence == release and local_sha == config_sha
ver = raw(root / "docs/vanilla_baseline/VERIFICATION.json")
releases = costs(target / "release_mock")
assert releases["training_receipted_steps"] == ver["train_steps"]
assert releases["development_evaluation_receipted_steps"] == ver["evaluation_steps"]
assert abs(releases["published_checkpoint_seconds_subset_of_training"] - ver["checkpoint_seconds"]) < 1e-8
assert releases["process_cpu_seconds_successful_train_eval"] == ver["process_cpu_seconds"]
assert releases["iteration_disk_bytes"] == ver["iteration_file_bytes"]

checkpoint_evidence = []
excluded = []
for label, path in (("workspace_complete", local), ("workspace_diagnostic", root / "runs/vanilla-v02-smoke")):
    for i in range(2):
        folder = path / "iterations" / f"iteration_{i:03d}"
        learner = folder / "training/seed_1"
        source = (folder / "reward.py").read_text(encoding="utf-8")
        manifest, cursor = load_manifest(learner / "transitions")
        cp, link = checkpoint_link(learner)
        checkpoint = raw(cp / "checkpoint.json")
        assert checkpoint["training_steps"] == cursor["step"] == link["step"] == 256
        assert checkpoint["identity"] == raw(learner / "run.json")["identity"] == manifest["identity"]
        assert checkpoint["identity"]["reward_sha256"] == sha(source.encode())
        files = []
        for name, expected in checkpoint["files"].items():
            item = cp / name
            assert file_sha(item) == expected
            files.append(name)
        for shard, _ in iter_shards(learner / "transitions", include_superseded=True):
            assert shard["active"]
        label_mismatch = sum(int(np.count_nonzero(values.astype(np.float32) != batch["sac_reward"]))
                             for batch, values in relabel_shards(learner / "transitions", source))
        assert not label_mismatch
        checkpoint_evidence.append({"run": label, "candidate": folder.name, "checkpoint": cp.name,
                                    "checkpoint_file_hashes": checkpoint["files"], "verified_payloads": files,
                                    "active_steps": cursor["step"], "optimizer_iterations": checkpoint["updates"],
                                    "online_offline_float32_mismatches": label_mismatch,
                                    "archived_result": load(folder / "result.json")["status"]})
        for item in sorted(learner.rglob("*")):
            if item.is_file() and item.name.endswith((".pkl", ".pkl.gz", ".npz", ".zip")):
                excluded.append({"path": item.relative_to(root).as_posix(), "bytes": item.stat().st_size,
                                 "sha256": file_sha(item), "reason": "large or trusted binary; payload checks packaged",
                                 "recovery": "available locally; model/replay/state require matching trusted runtime"})
        # Store compact identity/link manifests for cargo-free validation.
        small = target / label / folder.name
        for name, item in (("checkpoint.json", cp/"checkpoint.json"), ("checkpoint_link.json", learner/"checkpoint_link.json"),
                           ("transitions_manifest.json", learner/"transitions/manifest.json"), ("run.json", learner/"run.json")):
            dump(small / name, raw(item))

test_root = root / ".t/p0t"
test_coverage = Counter()
for p in sorted({p.resolve() for p in test_root.glob("test_*/**/transitions/manifest.json")}):
    manifest, cursor = load_manifest(p.parent)
    test_coverage["active_learner_archive_steps"] += cursor["step"]
    test_coverage["recorded_learner_archive_steps"] += sum(s["last"] - s["first"] + 1 for s in manifest["shards"])
installed_identity = resolve_identity("discovery", "configuration bound below", "development")
installed_identity["runtime"].update(threads=1, deterministic_algorithms=True)
identity = {}
for label, run in (("release_mock", target / "release_mock"), ("workspace_complete", local),
                   ("release_diagnostic", target / "release_diagnostic")):
    ref = load(run / "manifest.json")["runtime_identity"]
    identity[label] = {"runtime_source_sha256": ref["runtime_source_sha256"],
                       "differences_from_current_installation": sorted(k for k in installed_identity if installed_identity[k] != ref[k])}
assert not identity["release_mock"]["differences_from_current_installation"]

dump(target / "PHASE0_EVIDENCE_CHECKS.json", {
    "commit": head, "tracked_git_files_verified": len(tracked), "installed_files_match_wheel_and_checkout_bytes": len(installed),
    "installed_files_match_git_after_end_of_line_normalization": len(installed),
    "installed_working_copy_git_byte_differences": byte_differences,
    "rvo2_binary_sha256": file_sha(Path(rvo2.__file__)), "original_repo_import_seen": False,
    "prior_v02_archive": {"sha256": file_sha(prior_zip), "size_bytes": prior_zip.stat().st_size,
                          "manifest_payload_files_verified": len(checks)},
    "config_sha256_canonical": config_sha, "candidates": release, "selection": chosen,
    "release_resource_totals": releases, "same_outcome_workspace_resource_totals": costs(local),
    "diagnostic_resource_totals": costs(target / "release_diagnostic"),
    "workspace_diagnostic_resource_totals": costs(root / "runs/vanilla-v02-smoke"),
    "checkpoint_and_archive_checks": checkpoint_evidence, "current_test_archive_totals": test_coverage,
    "runtime_comparisons": identity, "current_discovery_identity": installed_identity,
    "archive_audit_wall_seconds": perf_counter()-started, "archive_audit_cpu_seconds": process_time()-cpu,
})
dump(target / "EXCLUDED_EVIDENCE.json", excluded)
