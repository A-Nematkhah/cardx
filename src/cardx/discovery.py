"""Vanilla iterative reward discovery using the existing CARD-X learner."""
import argparse
from dataclasses import asdict
import csv
from importlib.metadata import version
from inspect import signature
from io import StringIO
import json
from pathlib import Path
from time import perf_counter

from stable_baselines3 import SAC

from cardx.discovery_artifacts import Budget, BudgetError, IntegrityError, digest, load, sealed, text
from cardx.discovery_config import Experiment, feedback, selection
from cardx.files import atomic_write_text, file_sha256
from cardx.generation import extract, prompt, validate_source
from cardx.llm import Client
from cardx.scenarios import canonical_digest
from cardx.recording import checkpoint_link
from cardx.run import train, validate
from cardx.transitions import read_json, write_json, writer_lock


NATIVE = "native simulator reward"
DEV_METRICS = ("success_rate", "collision_rate", "timeout_rate")


def generate(folder, config, budget, client, previous, recent_failure):
    if config.method == "native":
        sealed(folder / "validation.json", {"status": "native", "attempts": []})
        return None
    context = {} if previous is None else dict(previous)
    if recent_failure is not None:
        context["previous_failure"] = recent_failure
    kind = "initial" if previous is None else "refine"
    value = prompt(kind, json.dumps(context, ensure_ascii=False, indent=2) if context else "")
    attempts = []
    source = None
    for index in range(config.max_repairs + 1):
        directory = folder / "requests" / f"request_{index:02d}"
        sent = value
        response = budget.ask(directory, client, kind, sent)
        try:
            source = extract(response)
            probes = validate_source(source)
        except Exception as exc:
            error = client.redact(f"{type(exc).__name__}: {exc}")[:400]
            attempts.append({"request": index, "kind": kind, "status": "invalid", "error": error})
            sealed(folder / f"validation_{index:02d}.json", attempts[-1])
            value = prompt("repair", json.dumps({"error": error, "response": response}, ensure_ascii=False))
            kind = "repair"
            source = None
            continue
        attempts.append({"request": index, "kind": kind, "status": "valid", "probes": probes,
                         "reward_sha256": digest(source)})
        sealed(folder / f"validation_{index:02d}.json", attempts[-1])
        break
    text(folder / "prompt.txt", client.redact(sent))
    text(folder / "response.txt", client.redact(response))
    sealed(folder / "validation.json", {"status": "valid" if source is not None else "invalid", "attempts": attempts})
    if source is not None:
        text(folder / "reward.py", source)
    return source


def _checkpoint(run, config, source):
    expected_sha = digest(source if source is not None else NATIVE)
    if not (run / "run.json").is_file():
        return 0, 0
    record = read_json(run / "run.json")
    if record["configuration"] != config.fields() or record["identity"]["reward_sha256"] != expected_sha:
        raise IntegrityError("Stored learner configuration or reward does not match the candidate")
    if source is not None and (run / "reward.txt").read_text(encoding="utf-8") != source:
        raise IntegrityError("Stored learner reward differs")
    if not (run / "checkpoint_link.json").exists():
        return 0, 0
    folder, cursor = checkpoint_link(run)
    record = read_json(folder / "checkpoint.json")
    if set(record["files"]) != {"model.zip", "replay.pkl.gz", "state.pkl"}:
        raise IntegrityError("Stored learner checkpoint file inventory differs")
    for name, expected in record["files"].items():
        if file_sha256(folder / name) != expected:
            raise IntegrityError("Learner checkpoint file differs")
    return cursor["step"], record["updates"]


def train_and_evaluate(folder, config, source, budget):
    reports, updates = [], 0
    for seed in config.seeds:
        run = folder / "training" / f"seed_{seed}"
        run.parent.mkdir(parents=True, exist_ok=True)
        learner = config.learner(seed)
        cfg_file = run.with_suffix(".json")
        text(cfg_file, json.dumps(learner.fields(), indent=2) + "\n")
        step, recorded_updates = _checkpoint(run, learner, source)
        if step < config.steps:
            budget.check_work("training", config.steps - step)
            if run.exists() and not (run / "run.json").is_file():
                if any(p.name not in (".writer.lock", "reward.txt") for p in run.iterdir()):
                    raise IntegrityError("Found an incomplete learner directory with unknown artifacts")
                # A pre-run interruption can leave an empty directory or the copied reward.
                for file in run.iterdir():
                    if file.name == "reward.txt" and file.read_text(encoding="utf-8") != source:
                        raise IntegrityError("Interrupted run's reward differs")
                    file.unlink()
                run.rmdir()
            if run.exists():
                receipt = train(run, resume=True)
            else:
                receipt = train(run, config_file=cfg_file, reward_file=(folder / "reward.py") if source is not None else None)
            step, recorded_updates = receipt["end_step"], _checkpoint(run, learner, source)[1]
        if step != config.steps:
            raise IntegrityError("Learner checkpoint differs from the fixed horizon")
        updates += recorded_updates
        saved = run / "evaluation.json"
        if saved.is_file():
            result = load(saved)
        else:
            receipts = sorted((run / "resources").glob("validation-*.json"))
            if len(receipts) > 1:
                raise IntegrityError("Multiple development evaluation receipts for a training seed")
            if receipts:
                result = read_json(receipts[0])
            else:
                budget.check_work("validation", 200 * config.validation_episodes)
                result = validate(run)
            sealed(saved, result)
        if (result["checkpoint_step"] != config.steps or
                len(result["episodes"]) != config.validation_episodes or
                any(row["effective_seed"] != config.validation_seed + config.validation_start_case + i
                    for i, row in enumerate(result["episodes"]))):
            raise IntegrityError("Development results differ from the configured scenario reservation")
        reports.append(result)
    return reports, updates


def iteration(folder, config, budget, client, previous, recent_failure):
    source = generate(folder, config, budget, client, previous, recent_failure)
    if source is None and config.method != "native":
        return {"status": "invalid_reward", "reason": "repair budget exhausted"}, None
    reports, updates = train_and_evaluate(folder, config, source, budget)
    sealed(folder / "evaluation.json", reports)
    report = feedback(source, config, reports, updates)
    sealed(folder / "feedback.json", report)
    return {"status": "complete", "reward_sha256": digest(source if source is not None else NATIVE),
            "metrics": report["metrics"], "gradient_updates": updates}, report


def ledger(root, history):
    rows = []
    status = {row["candidate"]: row["status"] for row in history}
    for folder in sorted((root / "iterations").glob("iteration_*")):
        candidate = folder.name
        stages = folder / "requests"
        for request in sorted(stages.glob("*/*/reservation.json")):
            response = request.with_name("response.json")
            result = load(response) if response.is_file() else {"status": "unknown", "usage": None}
            rows.append({"candidate": candidate, "phase": "llm", "request": request.parent.relative_to(folder).as_posix(),
                         "reserved_tokens": load(request)["reserved_tokens"],
                         **{key: result.get(key) for key in ("status", "usage", "wall_seconds")}})
        for file in sorted(folder.glob("training/seed_*/resources/*.json")):
            report = read_json(file)
            rows.append({"candidate": candidate, "seed": file.parent.parent.name,
                         **{key: value for key, value in report.items() if key != "episodes"}})
        for run in sorted(folder.glob("training/seed_*")):
            if not run.is_dir():
                continue
            linked = run / "checkpoint_link.json"
            manifest = run / "transitions" / "manifest.json"
            if linked.is_file() or manifest.is_file():
                shards = read_json(manifest)["shards"] if manifest.is_file() else []
                updates = read_json(checkpoint_link(run)[0] / "checkpoint.json")["updates"] if linked.is_file() else None
                rows.append({"candidate": candidate, "phase": "training_archive", "seed": run.name,
                             "checkpoint_gradient_updates": updates,
                             "recorded_steps": sum(s["last"] - s["first"] + 1 for s in shards),
                             "active_steps": sum(s["last"] - s["first"] + 1 for s in shards if s["active"])})
        rows.append({"candidate": candidate, "phase": "iteration",
                     "status": status.get(candidate, "interrupted"),
                     "wall_seconds": next((row.get("wall_seconds") for row in history
                                           if row["candidate"] == candidate), None),
                     "disk_bytes": sum(file.stat().st_size for file in folder.rglob("*") if file.is_file())})
    atomic_write_text(root / "resource_ledger.jsonl",
                      "".join(json.dumps(row, allow_nan=False, sort_keys=True) + "\n" for row in rows))
    return rows


def _publish(root, config, history, reason):
    chosen = {**selection(history, config.collision_threshold), "reason": reason}
    fields = ["candidate", "parent", "status", "reason", "reward_sha256", *DEV_METRICS]
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in history:
        extracted = {**row, **row.get("metrics", {})}
        writer.writerow({key: extracted.get(key) for key in fields})
    atomic_write_text(root / "candidate_results.csv", stream.getvalue())
    sealed(root / "final_selection.json", chosen)
    atomic_write_text(root / "summary.md", f"# Vanilla development experiment\n\nSelection: {chosen['status']}\n\n"
                      f"Candidate: {chosen['candidate']}\n\nRecorded iterations: {len(history)}.\n\n"
                      f"Stop reason: {reason or 'iteration budget finished'}.\n\n"
                      "Development evidence alone does not qualify scientific performance.\n")
    return chosen


def _evidence(folder):
    paths = [path for path in folder.iterdir() if path.is_file() and path.name != "result.json"]
    paths.extend(folder.glob("requests/*/*/*.json"))
    return {path.relative_to(folder).as_posix(): file_sha256(path) for path in sorted(paths)}


def _saved_iteration(folder, config):
    row = load(folder / "result.json")
    if _evidence(folder) != row["evidence"]:
        raise IntegrityError("Iteration evidence differs")
    if row["status"] != "complete":
        return row, None
    saved = load(folder / "feedback.json")
    source = saved["reward"]
    if source is not None:
        text(folder / "reward.py", source)
    if row["reward_sha256"] != digest(source if source is not None else NATIVE):
        raise IntegrityError("Completed iteration reward hash differs")
    verified_reports = []
    for seed in config.seeds:
        run = folder / "training" / f"seed_{seed}"
        step, _ = _checkpoint(run, config.learner(seed), source)
        if step != config.steps:
            raise IntegrityError("Completed run has the wrong checkpoint boundary")
        verified_reports.append(load(run / "evaluation.json"))
    if load(folder / "evaluation.json") != verified_reports:
        raise IntegrityError("Completed evaluation artifacts differ")
    if saved != feedback(source, config, verified_reports, row["gradient_updates"]):
        raise IntegrityError("Completed feedback differs")
    return row, saved


def discover(root, config_path=None, *, resume=False, authorized=False):
    started = perf_counter()
    if resume:
        if config_path is not None:
            raise ValueError("Resume uses the saved experiment configuration")
        envelope = load(root / "manifest.json")
        config = Experiment.from_dict(envelope["configuration"])
    else:
        if config_path is None:
            raise ValueError("A new experiment requires --config")
        config = Experiment.from_dict(read_json(config_path))
    client = Client(config.llm, authorized) if config.method == "vanilla" else None
    if not resume:
        root.mkdir(parents=True, exist_ok=False)
    with writer_lock(root):
        from cardx.checkpoint import resolve_identity
        defaults = {p.name: repr(p.default) for p in signature(SAC.__init__).parameters.values()
                    if p.default is not p.empty}
        runtime_identity = resolve_identity("discovery", "configuration bound below", "development")
        # The launcher controls SAC threads inside the learner; capture only effective run fields.
        runtime_identity["runtime"]["threads"] = config.threads
        runtime_identity["runtime"]["deterministic_algorithms"] = True
        manifest = {"configuration": asdict(config), "versions": {
            name: version(name) for name in ("stable-baselines3", "torch", "numpy", "gym", "gymnasium")
        }, "runtime_identity": runtime_identity, "sac_defaults": defaults, "policy": "MlpPolicy", "device": "cpu",
                    "prompt_sha256": {name: digest(prompt(name)) for name in ("initial", "refine", "repair")}}
        sealed(root / "manifest.json", manifest)
        text(root / "resolved_config.json", json.dumps(asdict(config), indent=2) + "\n")
        state = root / "experiment_state.json"
        prior = load(state)["wall_seconds"] if state.is_file() else 0.0
        budget = Budget(root, config, started, prior)
        return _drive(root, config, budget, client, state)


def _drive(root, config, budget, client, state):
    history = []
    parent, previous, recent_failure, reason = None, None, None, None
    (root / "iterations").mkdir(exist_ok=True)
    try:
        for index in range(config.iterations):
            folder = root / "iterations" / f"iteration_{index:03d}"
            final = folder / "result.json"
            if final.is_file():
                row, report = _saved_iteration(folder, config)
                if row["parent"] != parent:
                    raise IntegrityError("Candidate parent differs")
            else:
                iteration_started = perf_counter()
                try:
                    budget.check()
                    folder.mkdir(exist_ok=True)
                    row, report = iteration(folder, config, budget, client, previous, recent_failure)
                except BudgetError as exc:
                    reason = str(exc)
                    row, report = {"status": "budget_exhausted", "reason": reason}, None
                except IntegrityError:
                    raise
                except Exception as exc:
                    message = f"{type(exc).__name__}: {exc}"
                    message = client.redact(message) if client else message
                    row, report = {"status": "failed", "reason": message[:400]}, None
                row.update(candidate=folder.name, parent=parent, wall_seconds=perf_counter() - iteration_started)
                folder.mkdir(exist_ok=True)
                row["evidence"] = _evidence(folder)
                sealed(final, row)
            history.append(row)
            if report is not None:
                parent, previous, recent_failure = row["candidate"], report, None
            else:
                recent_failure = {"status": row["status"], "reason": row.get("reason")}
            if row["status"] == "budget_exhausted":
                reason = row["reason"]
                break
            ledger(root, history)
            _save_state(state, budget, history, "running")
        return _publish(root, config, history, reason)
    finally:
        _save_state(state, budget, history, "complete" if (root / "final_selection.json").exists() else "interrupted")
        ledger(root, history)


def _save_state(path, budget, history, status):
    doc = {"status": status, "wall_seconds": budget.wall_seconds(), "iterations": len(history)}
    write_json(path, {"data": doc, "sha256": canonical_digest(doc)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--authorize-paid-api", action="store_true")
    args = parser.parse_args()
    result = discover(args.out, args.config, resume=args.resume, authorized=args.authorize_paid_api)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
