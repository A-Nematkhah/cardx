"""Phase 2A.2 Native seed-2 replication (thin wrapper around phase2a runner patterns)."""
from __future__ import annotations
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

# Load phase2a module as template and override module-level constants before calling functions.
spec = importlib.util.spec_from_file_location("phase2a_native", ROOT / "scripts" / "run_phase2a_native.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

mod.PHASE = ROOT / "handover" / "phase_02a2"
mod.EVIDENCE = mod.PHASE / "evidence"
mod.RUN = mod.EVIDENCE / "native_seed2"
mod.BUDGET = mod.EVIDENCE / "budget"
mod.CONFIG_PATH = ROOT / "configs" / "native-phase2a2-seed2.json"
mod.WALL_LIMIT_S = 100 * 60
mod.CONTINUATION_WALL_LIMIT_S = 100 * 60
mod.EVAL_SEGMENTS = (10000, 25000, 50000, 100000)
mod.LIMITS = {"train_probe": 100_000, "development": 16_000, "reconstruction": 2_000}


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("preflight", "execute", "all"))
    args = parser.parse_args()
    mod.EVIDENCE.mkdir(parents=True, exist_ok=True)
    report = mod.preflight()
    # Force seed-2 expectations into blockers if wrong config somehow used
    cfg_seed = report.get("config", {}).get("seed") if isinstance(report.get("config"), dict) else None
    if report.get("pass") and cfg_seed not in (None, 2):
        report["pass"] = False
        report.setdefault("blockers", []).append(f"expected seed 2, got {cfg_seed}")
    # Refuse overwrite
    if args.command != "preflight" and mod.RUN.exists():
        print(json.dumps({"preflight_pass": False, "blockers": ["native_seed2 already exists"]}, indent=2))
        raise SystemExit(2)
    print(json.dumps({"preflight_pass": report["pass"], "blockers": report.get("blockers", []), "seed": 2}, indent=2))
    if args.command == "preflight":
        raise SystemExit(0 if report["pass"] else 2)
    # Use continuation=False but patch training loop to always use EVAL_SEGMENTS via ENV flag
    # Monkeypatch execute's segment branch by temporarily setting a module flag
    original_execute = mod.execute

    def execute_seed2(preflight_report, *, continuation=False):
        # Patch: make the segment selector always active
        import types
        src = original_execute.__code__
        # Call with continuation=True to enable EVAL_SEGMENTS path AND skip freeze rewrite issues:
        # continuation=True requires checkpoint - so we need continuation=False with patched loop.
        # Instead temporarily replace EVAL loop condition by wrapping train target selection.
        # Simplest reliable approach: set continuation False and replace CHUNK loop by monkeypatching
        # the while-loop body via replacing EVAL_SEGMENTS usage: force continuation True only after first segment by custom runner below.
        return run_seed2(preflight_report)

    return execute_seed2


def run_seed2(preflight_report):
    """Fresh seed-2 run using eval-boundary segments (copy of execute core with seed2 paths already set)."""
    from dataclasses import asdict
    import time
    from cardx.config import Config
    from cardx.resources import BudgetExceeded, BudgetJournal
    from cardx.session import LearnerSession
    from cardx.transitions import write_json, read_json
    from cardx.recording import checkpoint_link
    from cardx.checkpoint import verified_checkpoint

    if not preflight_report["pass"]:
        raise RuntimeError(preflight_report["blockers"])
    config = Config.load(mod.CONFIG_PATH)
    assert config.seed == 2
    panels = mod.build_panels(config)
    mod.RUN.parent.mkdir(parents=True, exist_ok=True)
    if mod.RUN.exists():
        raise RuntimeError("Refuse overwrite native_seed2")
    mod.BUDGET.mkdir(parents=True, exist_ok=True)
    journal = BudgetJournal(mod.BUDGET, mod.LIMITS)
    config_file = mod.EVIDENCE / "native-phase2a2-seed2.resolved.json"
    write_json(config_file, asdict(config))
    write_json(mod.EVIDENCE / "NATIVE_PROTOCOL_FREEZE.json", {
        "freeze_id": "phase-02a2-native-seed2-v1",
        "authorized_by": "user Phase 2A.2",
        "reward": "native", "environment": "CrowdNav H10", "sac_profile": "explicit-sb3-2.9",
        "training_seed": 2, "horizon": 100000, "device": "cpu", "threads": 1,
        "evaluation": {"boundaries": list(mod.EVAL_BOUNDARIES), "episodes_per_boundary": 20,
                       "panel_seed": 983117, "start_case": 0, "cases": list(range(20)),
                       "mode": "policy_only", "max_interactions": 16000},
        "limits": mod.LIMITS, "wall_seconds": mod.WALL_LIMIT_S,
        "from_scratch": True, "no_seed1_init": True, "confirmatory_thresholds_frozen": False,
    })
    session = LearnerSession(mod.RUN, config_file, panels)
    wall_started = time.perf_counter()
    learning_rows, resource_rows = [], []
    episode_fields = ["training_steps","episode_index","scenario_case","effective_seed","initial_state_sha256",
        "initial_observation_sha256","success","collision","timeout","unsafe_episode","clean_success",
        "geometric_overlap_steps","minimum_clearance_m","discomfort_seconds","normalized_goal_progress",
        "navigation_seconds","path_efficiency","steps","simulator_return"]
    curve_path = mod.PHASE / "NATIVE_LEARNING_CURVE.csv"
    episode_path = mod.PHASE / "NATIVE_EPISODE_RESULTS.csv"
    resource_path = mod.PHASE / "NATIVE_RESOURCE_PROFILE.csv"
    checkpoint_register = mod.PHASE / "CHECKPOINT_REGISTER.csv"
    events_path = mod.EVIDENCE / "eval_events.jsonl"
    stop_reason = None
    completed_boundary = 0
    resume_operations = 0
    checkpoint_publications = 0
    with journal.reserve("P02A2-native-seed2-01", maxima=mod.LIMITS, metadata={
        "device": "cpu", "seed": 2, "reward": "native", "protocol": "phase-02a2-native-seed2-v1",
        "separate_budget_from_seed1": True,
    }, scratch=None) as attempt:
        current = 0

        def run_eval(boundary: int):
            nonlocal completed_boundary
            mod.enforce_resources(wall_started=wall_started, label=f"before_eval_{boundary}")
            events = []
            result = session.evaluate_fixed(frozen=True, event_sink=lambda e: events.append(e))
            with events_path.open("a", encoding="utf-8", newline="\n") as handle:
                for event in events:
                    handle.write(json.dumps({"training_steps": boundary, **event}, allow_nan=False) + "\n")
            summary = mod.summarize_episodes(boundary, result)
            learning_rows.append(summary)
            mod.append_csv(curve_path, list(summary.keys()), summary)
            for index, row in enumerate(result["episodes"]):
                mod.append_csv(episode_path, episode_fields, {"training_steps": boundary, "episode_index": index, **row})
            policy_meta = mod.archive_policy_artifact(boundary)
            path, cursor = session.save()
            mod.retain_checkpoints()
            mod.append_csv(checkpoint_register, ["training_steps","checkpoint_dir","cursor_head","policy_model_sha256","status"], {
                "training_steps": boundary, "checkpoint_dir": path.relative_to(mod.RUN).as_posix(),
                "cursor_head": cursor["head"], "policy_model_sha256": policy_meta["model_sha256"],
                "status": "eval_boundary_verified"})
            completed_boundary = boundary
            snap = mod.enforce_resources(wall_started=wall_started, label=f"after_eval_{boundary}")
            row = {"event":"eval","training_steps":boundary,"environment_steps":result["environment_steps"],
                   "optimizer_updates":0,"checkpoint_seconds":0.0,"wall_seconds":result["wall_seconds"],
                   "cpu_seconds":result["process_cpu_seconds"],"peak_working_set_bytes":snap["peak_working_set_bytes"],
                   "working_set_bytes":snap["working_set_bytes"],"available_ram_bytes":snap["available_ram_bytes"],
                   "run_bytes":snap["run_bytes"],"free_disk_bytes":snap["free_disk_bytes"],"rss_warning":snap["rss_warning"]}
            resource_rows.append(row); mod.append_csv(resource_path, list(row.keys()), row)
            write_json(mod.EVIDENCE / f"eval_{boundary:012d}.json", {"summary": summary,
                "receipt": {k: v for k, v in result.items() if k != "episodes"}, "policy": policy_meta})

        try:
            while True:
                evaluated = {b for b in mod.EVAL_BOUNDARIES if (mod.EVIDENCE / f"eval_{b:012d}.json").is_file()}
                if current in mod.EVAL_BOUNDARIES and current not in evaluated:
                    run_eval(current)
                if current >= config.steps:
                    break
                upcoming = [b for b in mod.EVAL_BOUNDARIES if b > current]
                if not upcoming:
                    break
                target = upcoming[0]
                mod.enforce_resources(wall_started=wall_started, label=f"before_train_{target}")
                if mod.WALL_LIMIT_S - (time.perf_counter() - wall_started) < mod.WALL_MARGIN_S:
                    stop_reason = "insufficient_wall_margin_before_segment"
                    break
                if current > 0:
                    resume_operations += 1
                recon0 = attempt.used["reconstruction"]
                receipt = session.train_until(target)
                recon_delta = attempt.used["reconstruction"] - recon0
                start, end = receipt["start_step"], receipt["end_step"]
                pubs = 0
                step = start
                while step < end:
                    step = min(end, (step // config.checkpoint_every + 1) * config.checkpoint_every)
                    pubs += 1
                checkpoint_publications += pubs
                current = end
                completed_boundary = current
                mod.retain_checkpoints()
                snap = mod.enforce_resources(wall_started=wall_started, label=f"after_train_{current}")
                row = {"event":"train_segment","training_steps":current,"environment_steps":receipt["environment_steps"],
                       "optimizer_updates":receipt["optimizer_updates"],"checkpoint_seconds":receipt["checkpoint_seconds"],
                       "wall_seconds":receipt["wall_seconds"],"cpu_seconds":receipt["process_cpu_seconds"],
                       "peak_working_set_bytes":snap["peak_working_set_bytes"],"working_set_bytes":snap["working_set_bytes"],
                       "available_ram_bytes":snap["available_ram_bytes"],"run_bytes":snap["run_bytes"],
                       "free_disk_bytes":snap["free_disk_bytes"],"rss_warning":snap["rss_warning"],
                       "resume_operations_cumulative":resume_operations,"reconstruction_steps_this_resume":recon_delta,
                       "checkpoint_publications_this_segment":pubs}
                resource_rows.append(row); mod.append_csv(resource_path, list(row.keys()), row)
        except BudgetExceeded as err:
            stop_reason = str(err)
            if (mod.RUN / "checkpoint_link.json").is_file():
                path, cursor = checkpoint_link(mod.RUN)
                verified_checkpoint(path, read_json(mod.RUN / "run.json")["identity"])
                current = cursor["step"]; completed_boundary = current; mod.retain_checkpoints()

    write_json(mod.EVIDENCE / "PANEL_REGISTER.json", panels.document())
    evaluated = {b for b in mod.EVAL_BOUNDARIES if (mod.EVIDENCE / f"eval_{b:012d}.json").is_file()}
    if (mod.RUN / "checkpoint_link.json").is_file():
        completed_boundary = max(completed_boundary, checkpoint_link(mod.RUN)[1]["step"])
    outcome = {
        "phase": "2A.2", "seed": 2, "from_scratch": True,
        "status": "completed_horizon" if completed_boundary >= config.steps and stop_reason is None and set(mod.EVAL_BOUNDARIES) <= evaluated else "stopped_partial",
        "completed_training_steps": completed_boundary, "target_training_steps": config.steps,
        "stop_reason": stop_reason, "eval_boundaries_completed": sorted(evaluated),
        "learning_curve_rows": learning_rows, "budget_snapshot": journal.snapshot(),
        "host_final": mod.host_snapshot(), "active_wall_seconds": time.perf_counter() - wall_started,
        "wall_limit_seconds": mod.WALL_LIMIT_S, "resume_operations": resume_operations,
        "checkpoint_publications": checkpoint_publications, "process_restarts": 1,
        "git_head": preflight_report.get("git_head"),
        "identity": read_json(mod.RUN / "run.json")["identity"] if (mod.RUN / "run.json").is_file() else None,
    }
    write_json(mod.EVIDENCE / "EXECUTION_SUMMARY.json", outcome)
    return outcome


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("preflight", "execute", "all"))
    args = parser.parse_args()
    mod.EVIDENCE.mkdir(parents=True, exist_ok=True)
    # Patch preflight config path already set; also patch CONFIG expectations
    # Allow seed-2 config in shared preflight checks
    _orig_preflight = mod.preflight
    def _preflight_seed2():
        import torch
        from cardx.config import Config
        from cardx.run import _reward_and_identity
        from cardx.learner import resolved_sac
        from cardx.transitions import write_json
        from dataclasses import asdict
        import json, os, hashlib
        mod.block_network()
        assert torch.version.cuda is None
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        config = Config.load(mod.CONFIG_PATH)
        assert config.seed == 2 and config.steps == 100000
        assert config.validation_seed == 983117 and config.validation_episodes == 20
        assert config.sac_profile == 'explicit-sb3-2.9'
        source = mod.reconcile_source_snapshot()
        reward, identity, _, _ = _reward_and_identity(config, None)
        assert reward is None and identity['reward_sha256'] == mod.NATIVE_REWARD_SHA
        sac = resolved_sac(config)
        phase1_sac = json.loads(mod.PHASE1_SAC.read_text(encoding='utf-8'))
        def normalize(value):
            if isinstance(value, dict):
                return {k: normalize(v) for k, v in value.items()}
            if isinstance(value, (tuple, list)):
                return [normalize(v) for v in value]
            return value
        sac_ok = (sac['profile']==phase1_sac['profile'] and sac['stable_baselines3']==phase1_sac['stable_baselines3']
                  and sac['torch']==phase1_sac['torch'] and sac['device']==phase1_sac['device']
                  and normalize(sac['kwargs'])==normalize(phase1_sac['kwargs']))
        host = mod.host_snapshot()
        blockers=[]
        if not source['ok']: blockers.append('source digest mismatch')
        if not sac_ok: blockers.append('SAC mismatch')
        if host['available_ram_bytes'] is None or host['available_ram_bytes'] < mod.RAM_FREE_MIN: blockers.append('RAM')
        if host['free_disk_bytes'] < mod.DISK_FREE_MIN: blockers.append('disk')
        if mod.RUN.exists(): blockers.append('native_seed2 already exists')
        report={'phase':'2A.2','seed':2,'pass':not blockers,'blockers':blockers,'source_reconcile':source,
                'config':asdict(config),'host':host,'runtime':identity['runtime'],
                'identity_preview':{k:identity[k] for k in ('reward_sha256','configuration_sha256','scenario_manifest_sha256','runtime_source_sha256','checkpoint_implementation_sha256','rvo2_binary_sha256')},
                'git_head':os.popen(f'git -C "{mod.ROOT}" rev-parse HEAD').read().strip()}
        mod.EVIDENCE.mkdir(parents=True, exist_ok=True)
        write_json(mod.EVIDENCE/'PREFLIGHT.json', report)
        return report
    report = _preflight_seed2()
    # preflight loads CONFIG_PATH which we set to seed2
    print(json.dumps({"preflight_pass": report["pass"], "blockers": report.get("blockers", []), "seed": 2,
                      "config_seed": report.get("config", {}).get("seed")}, indent=2))
    if args.command == "preflight":
        raise SystemExit(0 if report["pass"] else 2)
    if mod.RUN.exists():
        print(json.dumps({"error": "native_seed2 exists"}, indent=2))
        raise SystemExit(2)
    outcome = run_seed2(report)
    print(json.dumps({"status": outcome["status"], "seed": 2,
                      "completed_training_steps": outcome["completed_training_steps"],
                      "eval_boundaries_completed": outcome["eval_boundaries_completed"],
                      "stop_reason": outcome["stop_reason"],
                      "active_wall_seconds": outcome["active_wall_seconds"]}, indent=2))
    raise SystemExit(0 if outcome["status"] == "completed_horizon" else 3)


if __name__ == "__main__":
    main()
