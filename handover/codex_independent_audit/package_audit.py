"""Build and verify the review ZIP without copying experimental binaries into it."""

import csv
import difflib
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
PACKAGE = OUT / "CARDX_Codex_Independent_Audit_Review.zip"
PATCHED = (
    "scripts/run_rq2_300k_scout.py",
    "src/cardx/experience/bank.py",
    "src/cardx/experience/checkpoint_ext.py",
    "src/cardx/files.py",
    "src/cardx/recording.py",
)
PHASES = ("phase_00", "phase_01", "phase_02", "phase_02a2", "phase_03b",
          "phase_03c1", "phase_rq1", "phase_rq2")
EVIDENCE = (
    "research/master_plan/PROJECT_STATE.json",
    "research/master_plan/NEXT_ACTION.md",
    "research/master_plan/DECISION_REGISTER.md",
    "research/master_plan/RESOURCE_LEDGER.jsonl",
    "research/master_plan/EXPERIMENT_REGISTER.csv",
    "configs/rq2-300k.json",
    "configs/wpa-standalone.json",
    "handover/phase_02/NATIVE_EPISODE_RESULTS.csv",
    "handover/phase_02a2/NATIVE_EPISODE_RESULTS.csv",
    "handover/phase_03c1/EPISODE_RESULTS.csv",
    "handover/phase_03c1/evidence/budget/attempts.jsonl",
    "handover/phase_03c1/PHASE_03C1_PROTOCOL_FREEZE.json",
    "handover/phase_rq1/work_package_a/evidence/budget/attempts.jsonl",
    "handover/phase_rq1/RQ1_ACCEPTANCE_CORRECTION.json",
    "handover/phase_rq2/evidence/RQ2_RAW.json",
    "handover/phase_rq2/evidence/budget/attempts.jsonl",
    "handover/phase_rq2/evidence/run_seed13/run.json",
    "handover/phase_rq2/evidence/run_seed13/transitions/manifest.json",
    "handover/phase_rq2/RQ2_PROTOCOL_FREEZE.json",
)


def digest(path):
    with path.open("rb") as file:
        result = hashlib.sha256()
        for block in iter(lambda: file.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def write_json(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def exact_baselines(initial):
    # Reconstruct the historical, untracked runner by undoing only this audit's own changes.
    # Digest equality with the initial prereview inventory is mandatory.
    path = PATCHED[0]
    corrected = (OUT / "isolated" / path).read_text(encoding="utf-8")
    old = corrected.replace('"""RQ-2 300k exploratory', '"""RQ-2 authorized 300k exploratory', 1)
    start = old.index("def require_authorization():\n")
    end = old.index("def preflight() -> dict:", start)
    old = old[:start] + old[end:]
    old = old.replace("def main():\n    require_authorization()\n", "def main():\n", 1)
    original = """        reward, identity, kind, meta = _reward_and_identity(
            config, None, reward_mode=REWARD_ABI, reward_id=REFERENCE_REWARD_ID,
        )
"""
    wrapped = "        with deterministic_cpu(config.threads):\n" + "".join(
        "    " + line for line in original.splitlines(keepends=True)
    )
    assert old.count(wrapped) == 1
    old = old.replace(wrapped, original)
    (OUT / "baseline" / path).write_bytes(old.encode("utf-8"))
    for path in PATCHED:
        baseline = OUT / "baseline" / path
        raw = baseline.read_bytes().replace(b"\r\n", b"\n")
        for data in (raw, raw.replace(b"\n", b"\r\n")):
            if hashlib.sha256(data).hexdigest() == initial[path]:
                baseline.write_bytes(data)
                break
        else:
            raise RuntimeError(f"No bytes matching the original SHA-256 for {path}")


def record_changes():
    initial = {row["path"]: row["sha256"]
               for row in json.loads((OUT / "INITIAL_SOURCE_HASHES.json").read_text(encoding="utf-8-sig"))}
    exact_baselines(initial)
    changes, patches = [], []
    for path in PATCHED:
        before, after = OUT / "baseline" / path, OUT / "isolated" / path
        old = before.read_text(encoding="utf-8").splitlines(keepends=True)
        new = after.read_text(encoding="utf-8").splitlines(keepends=True)
        patches.extend([f"diff --git a/{path} b/{path}\n",
                        *difflib.unified_diff(old, new, f"a/{path}", f"b/{path}")])
        changes.append({
            "path": path, "before_sha256": digest(before), "isolated_after_sha256": digest(after),
            "main_workspace_sha256_at_packaging": digest(ROOT / path),
        })
    patch = OUT / "ISOLATED_CORRECTIONS.patch"
    patch.write_bytes("".join(patches).encode("utf-8"))
    check = subprocess.run(
        ["git", "apply", "--check", "--ignore-space-change",
         f"--directory={str((OUT / 'baseline').relative_to(ROOT)).replace(chr(92), '/')}", str(patch)],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    status = subprocess.check_output(["git", "status", "--porcelain=v1", "-uall"], cwd=ROOT, text=True)
    (OUT / "FINAL_GIT_STATUS.txt").write_text(status, encoding="utf-8")
    write_json("SOURCE_CHANGE_MANIFEST.json", {
        "original_head": (OUT / "INITIAL_HEAD.txt").read_text(encoding="utf-8-sig").strip(),
        "final_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "handover_vanilla_baseline": "654444deed367eb210d9f5d6c185aa745d1b80a3",
        "phase1_baseline": "dab22545b2a6da12923f89c75d1ae71a94d19df1",
        "audit_source_changes": changes,
        "comparison_base": "exact prereview bytes verified against INITIAL_SOURCE_HASHES.json",
        "diff_check_exit_code": check.returncode,
        "concurrent_changes_to_initial_source_detected_at_packaging": [
            {"path": path, "initial_sha256": expected,
             "observed_sha256": digest(ROOT / path) if (ROOT / path).is_file() else None}
            for path, expected in initial.items()
            if not (ROOT / path).is_file() or digest(ROOT / path) != expected
        ],
        "audit_deployed_to_experiment_source": False,
        "tests": ["TEST_BEFORE.txt", "WINDOWS_TEST_BEFORE.txt", "BANK_TEST_BEFORE.txt",
                  "TEST_AFTER.txt", "TEST_FOCUSED_FINAL.txt"],
    })


def inventory_evidence():
    with (OUT / "EXCLUDED_LARGE_ARTIFACTS.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["path", "bytes", "sha256"])
        for phase in PHASES:
            for path in sorted((ROOT / "handover" / phase).rglob("*")):
                if path.suffix in {".zip", ".npz", ".pkl", ".gz", ".pt"} and path.is_file():
                    writer.writerow([path.relative_to(ROOT).as_posix(), path.stat().st_size, digest(path)])
    for relative in EVIDENCE:
        dest = OUT / "evidence_refs" / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, dest)


def package():
    record_changes()
    inventory_evidence()
    excluded = {PACKAGE.name, "SHA256_MANIFEST.json", "ZIP_VERIFICATION.json"}
    files = [p for p in sorted(OUT.rglob("*")) if p.is_file() and p.name not in excluded
             and "__pycache__" not in p.parts]
    manifest = {p.relative_to(OUT).as_posix(): {"bytes": p.stat().st_size, "sha256": digest(p)}
                for p in files}
    write_json("SHA256_MANIFEST.json", manifest)
    temp = PACKAGE.with_suffix(".tmp")
    with ZipFile(temp, "w", ZIP_DEFLATED) as archive:
        for path in [*files, OUT / "SHA256_MANIFEST.json"]:
            archive.write(path, path.relative_to(OUT).as_posix())
    with ZipFile(temp) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == set(manifest) | {"SHA256_MANIFEST.json"}
        assert json.loads(archive.read("SHA256_MANIFEST.json")) == manifest
        for path, identity in manifest.items():
            contents = archive.read(path)
            assert len(contents) == identity["bytes"]
            assert hashlib.sha256(contents).hexdigest() == identity["sha256"]
    temp.replace(PACKAGE)
    write_json("ZIP_VERIFICATION.json", {
        "path": PACKAGE.name, "sha256": digest(PACKAGE),
        "verified_members_excluding_manifest": len(manifest), "zip_crc_test": "PASS",
        "member_sha256_test": "PASS",
    })


if __name__ == "__main__":
    package()
