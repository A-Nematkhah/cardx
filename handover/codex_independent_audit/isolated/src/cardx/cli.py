"""CARD-X recorded H10 command line."""
import argparse
import json
from pathlib import Path

from cardx.run import train, validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    learning = commands.add_parser("train", help="Train or resume one recorded SAC run")
    learning.add_argument("--out", type=Path, required=True)
    learning.add_argument("--config", type=Path)
    learning.add_argument("--reward-file", type=Path)
    learning.add_argument("--reward-mode", choices=("native", "numeric", "event_aware_v1"))
    learning.add_argument("--reward-id", type=str, default=None)
    learning.add_argument("--until", type=int)
    learning.add_argument("--resume", action="store_true")
    validation = commands.add_parser("validate", help="Evaluate a trusted run on separate development cases")
    validation.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "train":
        result = train(
            args.out,
            config_file=args.config,
            reward_file=args.reward_file,
            until=args.until,
            resume=args.resume,
            reward_mode=args.reward_mode,
            reward_id=args.reward_id,
        )
    else:
        result = validate(args.out)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
