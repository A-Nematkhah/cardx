"""Verify and pin a completed H15 acquisition without simulator or provider work."""
import argparse
from pathlib import Path

from cardx.environment_profile import H15, environment_contract
from cardx.experience.bank import ExperienceBank
from cardx.files import file_sha256
from cardx.h2.contracts import H
from cardx.h2.source import bind_campaign_donor
from cardx.transitions import load_manifest, read_json
from cardx.integrated.xai_generation import immutable_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    root = args.run_root.resolve()
    archive = root / "transitions"
    run = read_json(root / "run.json")
    manifest, head = load_manifest(archive)
    contract = environment_contract(H15)
    if (run["identity"] != manifest["identity"] or run["identity"].get("environment_contract") != contract
            or run["configuration"].get("environment_profile") != H15
            or run["configuration"]["steps"] != H or head["step"] != H):
        raise ValueError("Expected a complete 300k H15 training acquisition with a matching archive identity")
    bank = ExperienceBank.from_transition_archive(
        archive, bank_id="h15-randomized-v1-frozen-donor", replicate_id="h15-donor",
        capacity=H, env_contract=contract, experiment_id="h15-randomized-v1-donor",
        partition="training", ingestion_policy="complete", expected_source_identity=run["identity"],
    )
    pin = {
        "path": str(archive),
        "environment_contract": contract,
        "manifest_sha256": file_sha256(archive / "manifest.json"),
        "expected_digest": bank.identity.content_digest,
    }
    bind_campaign_donor(pin, verify_filesystem=True)
    immutable_json(args.out, pin)


if __name__ == "__main__":
    main()
