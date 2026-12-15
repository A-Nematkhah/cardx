import json
import shutil
import subprocess
from pathlib import Path

import psutil

from cardx.auth_seal import open_sealed_budget_journal, verify_authorization_digest
from cardx.independent_panel_rewards import independent_panel_reward_identity

ROOT = Path(".").resolve()
RUN = ROOT / "runs/h2/independent_validation/h2-independent-validation-v1"
EV = ROOT / "handover/phase_h2_independent_validation"

EXPECTED = {
    "event_aware_v1__iv_a_ctrl_dense_progress_v0": "43b88a4c05dc88aca7c3974e5a88864638ea01b926aae4ae836d95e8e14521fa",
    "event_aware_v1__iv_b_ctrl_goal_oriented_v0": "3be2bc1aeccce1a694d77ce3f6a90ab3b79e9d86f9efefab513b8ccdf09c01a2",
    "event_aware_v1__iv_c_ctrl_safety_oriented_v0": "79e05c13b54a1077a56519d5b673ebb2496c90e5d557ba4e4f667a46c69af3e5",
    "event_aware_v1__iv_d_hist_llm_r94a8d024_v0": "2a1e9ce96c07719a17ad8aa2b1800ae8ee0ab4a766c8e02833c9396aabdd19e7",
}
EXPECTED_DONOR = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"


def competing() -> int:
    """Count actual learner/supervisor python processes (exclude detection shells)."""
    cmd = (
        "$procs = Get-CimInstance Win32_Process | Where-Object { "
        "$_.Name -match 'python' -and $_.CommandLine -match "
        "'scripts\\\\run_h2_independent_validation\\.py|scripts\\\\run_h2_shared|scripts\\\\supervise_h2' "
        "}; "
        "($procs | Measure-Object).Count"
    )
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", cmd],
        capture_output=True,
        text=True,
        check=False,
    )
    s = (out.stdout or "").strip()
    return int(s) if s.isdigit() else -1


def main() -> None:
    blockers = []
    auth = json.loads((RUN / "EXECUTION_AUTHORIZATION.json").read_text(encoding="utf-8"))
    verify_authorization_digest(auth)
    sealed = json.loads((EV / "SEALED_EXECUTION_AUTHORIZATION.json").read_text(encoding="utf-8"))
    if sealed.get("authorization_sha256") != auth["authorization_sha256"]:
        blockers.append("SEALED_AUTH_MISMATCH")
    prog = json.loads((RUN / "VALIDATION_PROGRESS.json").read_text(encoding="utf-8"))
    steps = {}
    for cid in ("IV_A", "IV_B", "IV_C", "IV_D"):
        link = RUN / "candidates" / cid / "checkpoint_link.json"
        steps[cid] = (
            int(json.loads(link.read_text(encoding="utf-8"))["cursor"]["step"])
            if link.is_file()
            else None
        )
    snap = open_sealed_budget_journal(RUN / "budget", auth, create=False).snapshot()
    free = shutil.disk_usage("D:/").free
    avail = psutil.virtual_memory().available
    if free < 50 * (1 << 30):
        blockers.append(f"INSUFFICIENT_FREE_DISK:{free}")
    if avail < 3221225472:
        blockers.append(f"INSUFFICIENT_AVAILABLE_RAM:{avail}")
    failed = int(prog.get("failed_train_attempts") or 0)
    if failed >= int(auth.get("max_failed_train_attempts") or 24):
        blockers.append("MAX_FAILED_TRAIN_ATTEMPTS")
    remain = snap["remaining"]
    # need roughly 850k more train if at 9/24 with 450k committed -> remaining ~750k physical budget should cover
    if remain["train_probe"] < 50_000:
        blockers.append("TRAIN_PROBE_NEAR_EXHAUSTED")
    n_comp = competing()
    if n_comp > 0:
        blockers.append(f"COMPETING_LEARNER:{n_comp}")
    hash_ok = True
    for rid, h in EXPECTED.items():
        got = independent_panel_reward_identity(rid)["composer_sha256"]
        hash_ok = hash_ok and got == h
    if not hash_ok:
        blockers.append("REWARD_HASH_MISMATCH")
    donor_path = Path(auth["donor"]["path"])
    if not donor_path.is_dir():
        blockers.append("DONOR_MISSING")
    if auth["donor"].get("expected_digest") != EXPECTED_DONOR:
        blockers.append("DONOR_DIGEST_AUTH_MISMATCH")
    stop = None
    stop_path = EV / "SAFE_OPERATOR_STOP.json"
    if stop_path.is_file():
        stop = json.loads(stop_path.read_text(encoding="utf-8"))

    out = {
        "authorization_sha256": auth["authorization_sha256"],
        "sealed_match": sealed.get("authorization_sha256") == auth["authorization_sha256"],
        "completed": prog.get("completed"),
        "n_completed": len(prog.get("completed") or []),
        "failed_train_attempts": failed,
        "checkpoint_steps": steps,
        "committed": snap["committed"],
        "remaining": remain,
        "unknown_reserved": snap.get("unknown_reserved"),
        "free_disk_gib": free / (1 << 30),
        "avail_ram_gib": avail / (1 << 30),
        "competing_learners": n_comp,
        "reward_hashes_ok": hash_ok,
        "donor_exists": donor_path.is_dir(),
        "safe_stop": stop,
        "seeds": auth.get("seeds"),
        "continuation_permitted": len(blockers) == 0,
        "blockers": blockers,
    }
    (EV / "RESUME_PREFLIGHT.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
