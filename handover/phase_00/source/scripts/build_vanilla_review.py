"""Create and hash-verify a review ZIP from a committed tree and bounded evidence."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile


SECRET = re.compile(rb"(?i)\b(?:sk-(?:proj-)?|xai-|gh[pousr]_)[a-z0-9_-]{16,}")


def git(*args):
    return subprocess.check_output(["git", *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--diagnostic", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    revision = git("rev-parse", "HEAD").decode().strip()
    files = {
        name: git("show", f"{revision}:{name}")
        for name in git("ls-tree", "-r", "--name-only", "-z", revision).decode().split("\0") if name
    }
    if any(name.startswith(("handover/", "runs/", ".t/", ".venv")) for name in files):
        raise ValueError("Generated or local-only material found in the committed source set")
    runs = [(args.run, "mock")]
    if args.diagnostic:
        runs.append((args.diagnostic, "checkpoint-diagnostic"))
    for root, label in runs:
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(root)
            forbidden = {"checkpoints", "transitions", "replay"}
            if (forbidden.intersection(relative.parts) or path.name.startswith(".")
                    or path.suffix not in {".json", ".jsonl", ".txt", ".py", ".csv", ".md"}):
                continue
            files[f"evidence/{label}/{relative.as_posix()}"] = path.read_bytes()
    files["GIT_INFO.json"] = (json.dumps({
        "cardx_commit": revision,
        "branch": git("branch", "--show-current").decode().strip(),
        "foundation_tag": git("rev-parse", "foundation-v0.1").decode().strip(),
        "cardpp_reference": "3dc38509a2ffd752aa7d9ed98cc9193a4825c697",
        "real_llm_integration": "NOT_VERIFIED",
    }, indent=2) + "\n").encode()
    for name, data in files.items():
        parts = PurePosixPath(name).parts
        if not parts or parts[0] in ("/", "..") or ".." in parts or ":" in parts[0] or SECRET.search(data):
            raise ValueError(f"Review package contains a restricted path or credential-shaped value: {name}")
    manifest = {name: sha256(data).hexdigest() for name, data in sorted(files.items())}
    files["SHA256_MANIFEST.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    provisional = args.out.with_suffix(".partial")
    with ZipFile(provisional, "x", compression=ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            archive.writestr(name, data)
    try:
        Path(".t").mkdir(exist_ok=True)
        with ZipFile(provisional) as archive, tempfile.TemporaryDirectory(dir=".t") as check:
            assert archive.testzip() is None and set(archive.namelist()) == set(files)
            archive.extractall(check)
            check = Path(check)
            actual = json.loads((check / "SHA256_MANIFEST.json").read_text(encoding="utf-8"))
            assert actual == manifest
            assert all(sha256((check / name).read_bytes()).hexdigest() == value for name, value in actual.items())
    except BaseException:
        provisional.unlink(missing_ok=True)
        raise
    provisional.rename(args.out)
    print(json.dumps({"files": len(files), "bytes": args.out.stat().st_size,
                      "sha256": sha256(args.out.read_bytes()).hexdigest(), "commit": revision}))


if __name__ == "__main__":
    main()
