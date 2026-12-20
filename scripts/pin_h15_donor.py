"""Verify and pin a completed H15 acquisition without simulator or provider work."""
import argparse
from pathlib import Path

from cardx.integrated.campaign_donor import pin_completed_donor
from cardx.integrated.xai_generation import immutable_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    immutable_json(args.out, pin_completed_donor(args.run_root))


if __name__ == "__main__":
    main()
