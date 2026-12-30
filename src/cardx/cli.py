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
    pipeline.add_argument(
        "--approval", type=Path, help="Independently pinned physical baseline authorization"
    )
    args = parser.parse_args()
    from cardx.integrated.baseline_pipeline import run_pipeline
    from cardx.integrated.external_llm_interface import load_json_strict

    manifest = load_json_strict(args.config)
    if manifest.get("mode") == "physical":
        from cardx.integrated.baseline_physical import run_physical

        result = run_physical(args.out, manifest, args.approval, resume=args.resume)
    else:
        if args.approval is not None:
            parser.error("--approval is only used by the physical baseline pipeline")
        result = run_pipeline(args.out, manifest, resume=args.resume)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
