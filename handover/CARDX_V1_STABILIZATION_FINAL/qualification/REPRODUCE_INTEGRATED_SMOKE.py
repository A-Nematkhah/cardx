"""Reproduce the one-generation physical qualification under a separate grant."""
import argparse
import os
from pathlib import Path

from cardx.files import file_sha256
from cardx.integrated import live_smoke
from cardx.integrated.live_driver import admit_and_seal_accepted_only, campaign_runtime_binding
from cardx.resources import AuthorizationLedger
from cardx.transitions import write_json


def prepare(root, grant_path):
    root.mkdir(parents=True, exist_ok=False)
    proposals = live_smoke.mock_proposals()
    write_json(root / "MOCK_PROPOSALS.json", {slot: spec.to_dict() for slot, spec in proposals.items()})
    admission = admit_and_seal_accepted_only(root=root, generation_id="gen1", proposals=proposals)
    if admission["admission"]["status"] != "complete":
        raise ValueError("The fixed engineering fixture did not admit all three slots")
    write_json(root / "MOCK_ADMISSION.json", admission)
    bindings = admission["sealed"]
    grant = live_smoke.build_sealed_authorization(
        run_root=root, sealed=bindings, generation_slots={"gen1": bindings},
    )
    grant.pop("authorization_sha256")
    grant.update(
        authorized=False, researcher_approved=False, independent_verification_authorized=False,
        authorization_id="cardx-v1-three-blocker-smoke-20261218", generations_authorized=1,
        interaction_limits={"train_probe": 3500, "development": 24000, "reconstruction": 800},
        committed_training_ceiling=3500, attempted_gradient_update_ceiling=3500,
        development_episode_ceiling=120, verification_episode_ceiling=100,
        runtime_binding=campaign_runtime_binding(), min_available_ram_bytes=2 << 30,
        elapsed_ceiling_seconds=3600, wall_ceiling_seconds=3000, cpu_ceiling_seconds=3000,
        issued_epoch_seconds=None, expires_epoch_seconds=None,
    )
    write_json(grant_path, grant)


def interrupt_after_settlement(root):
    original = live_smoke.SubprocessLiveBackend._run

    def controller_fault(self, command):
        original(self, command)
        path = Path(command[command.index("--receipt") + 1])
        key = path.stem
        claim, = AuthorizationLedger(root / ".dispatch" / "claims.jsonl").find(attempt_key=key)
        if "step" not in claim["metadata"]:
            raise RuntimeError("The qualification interruption must follow a training segment")
        payload = self._settled_receipt(path, key, claim["metadata"])
        # A normal worker exit means the outcome and hashed settlement are durable.
        # Terminate only the controller before it can read or advance the campaign.
        write_json(root / "FAULT_AFTER_SETTLEMENT.json", {
            "receipt": path.name, "receipt_sha256": file_sha256(path),
            "journal_sha256": file_sha256(root / "budget" / "attempts.jsonl"),
            "controller_exit_code": 79, "candidate": payload["candidate_id"],
            "step": payload["step"], "checkpoint_digest": payload["checkpoint_digest"],
        })
        os._exit(79)

    live_smoke.SubprocessLiveBackend._run = controller_fault


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--authorization", required=True, type=Path)
    parser.add_argument("--evidence", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--prepare", action="store_true")
    action.add_argument("--inject-controller-interruption", action="store_true")
    args = parser.parse_args()
    if args.prepare:
        prepare(args.run_root.resolve(), args.authorization)
        return 0
    if args.evidence is None:
        parser.error("--evidence is required for a live run")
    interrupt_after_settlement(args.run_root.resolve())
    return live_smoke.main([
        "--execute", "--run-root", str(args.run_root), "--authorization", str(args.authorization),
        "--evidence", str(args.evidence),
    ])


if __name__ == "__main__":
    raise SystemExit(main())
