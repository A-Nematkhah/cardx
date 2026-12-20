"""Disposable H15 checkpoint publication faults. No simulator or learner advancement."""
import argparse
import gc
import gzip
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

from stable_baselines3 import SAC

from cardx import checkpoint, recording
from cardx.files import file_sha256, publish_path
from cardx.resources import AuthorizationLedger, BudgetJournal
from cardx.transitions import load_manifest, read_json, write_json

LIMITS = {"train_probe": 5, "development": 0, "reconstruction": 0}
INTERRUPTED = 73


def crash(root, bundle, mode):
    identity = read_json(bundle / "checkpoint.json")["identity"]
    _, cursor = load_manifest(root / "transitions")
    recorder = SimpleNamespace(flush=lambda: cursor)
    if mode == "during":
        def partial_write(path):
            with path.open("wb") as file:
                file.write(b"injected interrupted model serialization")
                file.flush()
                os.fsync(file.fileno())
            os._exit(INTERRUPTED)

        model = SimpleNamespace(num_timesteps=cursor["step"], replay_buffer=SimpleNamespace(), _last_obs=[],
                                save=partial_write)
        space = SimpleNamespace(_np_random=None)
        model.action_space = model.observation_space = space
        sim = SimpleNamespace(thisSeed=0, rand_seed=0, case_counter={})
        inner = SimpleNamespace(sim=sim, action_space=space, observation_space=space)
        env = SimpleNamespace(environment_profile="H15_RANDOMIZED_V1", start_case=0, prefix=[], prefix_numpy_rng=[],
                              _np_random=None, _np_random_seed=None, action_space=space, observation_space=space, env=inner)
        monitor = SimpleNamespace(**dict.fromkeys(checkpoint.MONITOR_FIELDS))
        monitor.needs_reset = False
        vec = SimpleNamespace(**dict.fromkeys(checkpoint.VEC_FIELDS))
        checkpoint.components = lambda _model: (vec, monitor, env)
        checkpoint.simulator_fingerprint = lambda _env: "fault-fixture-no-simulator"
    else:
        def staged(_model, path, _identity):
            staging = path.with_suffix(".partial-copy")
            shutil.copytree(bundle, staging)
            if mode == "corrupt":
                (staging / "replay.pkl.gz").write_bytes(b"invalid archive")
            publish_path(staging, path, replace=os.rename)
            os._exit(INTERRUPTED)

        recording.save_checkpoint = staged
        model = SimpleNamespace(num_timesteps=cursor["step"], replay_buffer=None)
    journal = BudgetJournal(root / "budget", LIMITS, create=True)
    with journal.reserve("fault", maxima=LIMITS, metadata={"purpose": "disposable no-step publication probe"},
                         durable_progress=True):
        recording.publish_checkpoint(model, root, identity, recorder)
    raise AssertionError("fault did not interrupt")


def validate_payload(bundle, identity):
    manifest = checkpoint.verified_checkpoint(bundle, identity)
    model = SAC.load(bundle / "model.zip", device="cpu")
    assert model.num_timesteps == manifest["training_steps"] and model._n_updates == manifest["updates"]
    parameters = model.get_parameters()
    assert any("optimizer" in key and parameters[key]["state"] for key in parameters)
    replay_payload = sha256()
    with gzip.open(bundle / "replay.pkl.gz", "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            replay_payload.update(chunk)
    evidence = {"training_steps": model.num_timesteps, "updates": model._n_updates,
                "decompressed_replay_payload_sha256": replay_payload.hexdigest(),
                "parameters_and_optimizer_fingerprint": checkpoint.fingerprint(parameters)}
    del model, parameters
    gc.collect()
    return evidence


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--donor-run", required=True, type=Path)
    p.add_argument("--child", choices=("during", "complete", "corrupt"))
    args = p.parse_args()
    current, _ = recording.checkpoint_link(args.donor_run)
    if args.child:
        crash(args.out, current, args.child)
        return
    donor = args.donor_run.resolve()
    original = {f.name: file_sha256(f) for f in current.iterdir() if f.is_file()}
    identity = read_json(current / "checkpoint.json")["identity"]
    source_prior, = [f for f in (donor / "checkpoints").iterdir()
                     if f != current and (f / "checkpoint.json").exists()]
    args.out.mkdir(exist_ok=False, parents=True)
    cases = {}
    for mode in ("during", "complete", "corrupt"):
        root = (args.out / mode).resolve()
        root.mkdir()
        prior = root / "checkpoints/prior"
        shutil.copytree(source_prior, prior)
        shutil.copytree(donor / "transitions", root / "transitions")
        # The previous checkpoint binds the 400-step recorded prefix.
        index, _ = load_manifest(root / "transitions")
        old_shard = next(shard for shard in index["shards"] if shard["last"] == 400)
        old_cursor = {"step": 400, "head": old_shard["head"]}
        recording._link(root, prior, old_cursor)
        prior_link_hash = file_sha256(root / "checkpoint_link.json")
        owner = AuthorizationLedger(root / "authorization.jsonl")
        owner.seal_open(authorization_sha256="disposable-" + mode, attempt_key=mode, interactions={})
        process = subprocess.run([sys.executable, "-B", "-m", "scripts.probe_checkpoint_interrupt",
                                  "--out", str(root), "--donor-run", str(donor), "--child", mode],
                                 timeout=60, check=False)
        assert process.returncode == INTERRUPTED
        assert file_sha256(root / "checkpoint_link.json") == prior_link_hash
        pending = read_json(root / "checkpoint_pending.json")
        if mode == "during":
            assert list((root / "checkpoints").glob("*.partial"))
            assert not (root / pending["path"]).exists()
        journal = BudgetJournal(root / "budget", LIMITS, create=False)
        assert journal.snapshot()["unknown_reserved"]["fault"] == LIMITS
        try:
            owner.require_unused(authorization_sha256="disposable-" + mode, attempt_key=mode)
        except PermissionError:
            pass
        else:
            raise AssertionError("one-use authorization admitted repeat")
        settled = journal.reconcile_interrupted("fault")
        assert not settled["unknown_reserved"] and not any(settled["attempted"].values())
        try:
            result = recording.recover_checkpoint_publication(root, identity)
        except (ValueError, FileNotFoundError):
            if mode != "corrupt":
                raise
            result = "integrity_error_prior_kept"
        expected = {"during": "unpublished_bundle_retained_for_diagnostics",
                    "complete": "promoted_verified_bundle", "corrupt": "integrity_error_prior_kept"}
        assert result == expected[mode]
        bundle, cursor = recording.checkpoint_link(root)
        assert cursor["step"] == (800 if mode == "complete" else 400)
        prior_evidence = validate_payload(bundle, identity)
        expected_evidence = validate_payload(current if mode == "complete" else source_prior, identity)
        assert prior_evidence == expected_evidence
        cases[mode] = {"disposition": result, "cursor": cursor["step"], "serialization_and_optimizer": prior_evidence,
                       "reconciled_physical": settled["attempted"], "child_returncode": process.returncode}
    assert all(file_sha256(current / f) == h for f, h in original.items())
    write_json(args.out / "RESULT.json", {"cases": cases, "original_preserved": True,
                                         "simulator_interactions": 0, "scope": "disposable_h15_donor_checkpoint"})


if __name__ == "__main__":
    main()
