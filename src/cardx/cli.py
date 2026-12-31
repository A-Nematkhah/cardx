"""Run the CARD-X pipeline from a JSON manifest."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pipeline = commands.add_parser("pipeline", help="Run the A7 pipeline from a manifest")
    pipeline.add_argument("--out", type=Path, required=True)
    pipeline.add_argument("--config", type=Path, required=True)
    pipeline.add_argument("--resume", action="store_true")
    pipeline.add_argument("--approval", type=Path, help="Independently pinned physical run authorization")
    gazebo = commands.add_parser("gazebo", help="Inspect the offline Jackal contract or create a fixture")
    gazebo.add_argument("action", choices=("smoke", "manifest", "request", "ros-probe", "preflight"))
    gazebo.add_argument("--generations", type=int, choices=(1, 2), default=2)
    gazebo.add_argument("--method", choices=("Im", "Pm"), default="Im")
    args = parser.parse_args()
    if args.command == "gazebo":
        if args.action in ("request", "preflight"):
            from cardx.g2_grant import preflight
            result = preflight()
            print(json.dumps(result if args.action == "preflight" else result["request"],
                             indent=2, allow_nan=False, ensure_ascii=True))
            return
        from cardx.gazebo_fixture import command
        print(json.dumps(command(args), indent=2, allow_nan=False))
        return
    from cardx.integrated.baseline_pipeline import run_pipeline
    from cardx.integrated.external_llm_interface import load_json_strict

    manifest = load_json_strict(args.config)
    if manifest.get("mode") == "physical":
        if "fixture_backend" in manifest:
            parser.error("An offline fixture cannot be run physically")
        from cardx.integrated.baseline_physical import run_physical

        result = run_physical(args.out, manifest, args.approval, resume=args.resume)
    else:
        if args.approval is not None:
            parser.error("--approval is only used by the physical pipeline")
        result = run_pipeline(args.out, manifest, resume=args.resume)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
