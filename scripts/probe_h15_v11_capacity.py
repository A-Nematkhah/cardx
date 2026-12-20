"""Offline production-size bank/replay probe. No simulator or learner is constructed."""
import argparse
import gc
import gzip
from io import BufferedReader, BufferedWriter
import os
from pathlib import Path
import pickle
from threading import Event, Thread
from time import perf_counter

import numpy as np
from gymnasium.spaces import Box

from cardx.checkpoint import SCHEMA_VERSION
from cardx.environment_profile import H15, environment_contract
from cardx.experience.checkpoint_ext import publish_shared_sidecar, restore_shared_sidecar, verify_shared_checkpoint
from cardx.experience.relabel import RelabelCache, event_aware_reference_spec
from cardx.experience.sb3_adapter import SharedReplayBuffer
from cardx.files import file_sha256
from cardx.h2.live_train import load_h15_campaign_bank
from cardx.integrated.campaign_donor import materialize_bank, training_archive
from cardx.integrated.dynamic_bank import Composition, publish
from cardx.scenarios import canonical_digest
from cardx.transitions import SCHEMA, open_recorder, write_json
from scripts.probe_h15_replay_capacity import GIB, guard, memory_sample

CONTRACT = environment_contract(H15)
ROWS = 300_000
BUFFER = 1_000_000
ONLINE_BYTES = BUFFER * (2 * 116 + 2 + 3) * 4


def make_archive(path, size, source):
    identity = {"environment_contract": CONTRACT, "synthetic_capacity_source": source}
    row = {name: np.zeros(shape, dtype=dtype) for name, (dtype, shape) in SCHEMA.items()}
    row["minimum_clearance"] = .25
    with open_recorder(path, identity, shard_size=4096) as recorder:
        for index in range(size):
            row["pre_obs"][0] = (index % 97) / 97
            row["next_obs"][0] = (index % 97 + 1) / 97
            row.update(training_step=index + 1, episode_step=index % 50, episode_id=index // 50,
                       terminated=index % 50 == 49, sim_collision=index % 150 == 49,
                       success=index % 150 == 99)
            recorder.append(**row)
        cursor = recorder.flush()
    return identity, cursor


def run(root, stage):
    native = training_archive(root)
    stage("synthetic_source_archives", 128 << 20)
    native_id, _ = make_archive(native, ROWS, 0)
    cid = "h15-gen1_slot_0"
    candidate = root / "g1/candidates" / cid
    identity, cursor = make_archive(candidate / "transitions", 50_000, 1)
    checkpoint = candidate / "checkpoints/capacity/checkpoint.json"
    checkpoint.parent.mkdir(parents=True)
    write_json(checkpoint, {"identity": identity, "training_steps": cursor["step"]})
    write_json(candidate / "checkpoint_link.json", {"version": 1, "path": "checkpoints/capacity",
               "cursor": cursor, "checkpoint_sha256": file_sha256(checkpoint)})

    stage("native_bank_load", 2 * GIB)
    original = materialize_bank(native, ROWS, CONTRACT, native_id)
    pin = {"path": str(native), "environment_contract": CONTRACT, "partition": "training",
           "manifest_sha256": file_sha256(native / "manifest.json"),
           "expected_digest": original.identity.content_digest}
    assert len(original) == ROWS
    del original
    gc.collect()

    stage("dynamic_compile_and_publish", 256 << 20)
    campaign = canonical_digest({"root": str(root), "scope": "SYNTHETIC_OFFLINE_CAPACITY"})
    publish(root, 1, pin, Composition(), campaign_digest=campaign)
    updated = publish(root, 2, pin, Composition(), campaign_digest=campaign, ages={cid: 50_000})
    assert updated == publish(root, 2, pin, Composition(), campaign_digest=campaign, ages={cid: 50_000})

    stage("dynamic_bank_load", 2 * GIB)
    bank = load_h15_campaign_bank(updated)
    assert len(bank) == ROWS and bank.identity.content_digest == updated["expected_digest"]
    spec = event_aware_reference_spec()
    stage("shared_replay_allocation", ONLINE_BYTES + (128 << 20))
    replay = SharedReplayBuffer(
        BUFFER, Box(-np.inf, np.inf, shape=(116,), dtype=np.float32),
        Box(-1, 1, shape=(2,), dtype=np.float32), device="cpu",
        shared_ratio=.5, shared_bank=bank, relabel_cache=RelabelCache(spec), env_contract=CONTRACT,
    )
    for array in vars(replay).values():
        if isinstance(array, np.ndarray):
            array.fill(0.25)
    replay.full = True
    assert sum(array.nbytes for array in vars(replay).values() if isinstance(array, np.ndarray)) == ONLINE_BYTES
    stage("replay_checkpoint_publication", 128 << 20)
    pending = root / ".checkpoint.pending"
    pending.mkdir()
    with gzip.open(pending / "replay.pkl.gz", "wb", compresslevel=1) as stream:
        with BufferedWriter(stream) as buffered:
            pickle.dump(replay, buffered, protocol=pickle.HIGHEST_PROTOCOL)
    for name in ("model.zip", "state.pkl"):
        (pending / name).write_bytes(b"synthetic capacity placeholder")
    write_json(pending / "checkpoint.json", {
        "identity": {"reward_sha256": spec.source_sha256, "scope": "NO_MODEL_SYNTHETIC_CAPACITY"},
        "version": SCHEMA_VERSION, "training_steps": BUFFER, "updates": 0,
        "files": {name: file_sha256(pending / name) for name in ("model.zip", "replay.pkl.gz", "state.pkl")},
    })
    publish_shared_sidecar(pending, replay)
    checkpoint_dir = pending.rename(root / "checkpoint")
    del replay
    gc.collect()

    stage("replay_checkpoint_restoration", ONLINE_BYTES + (128 << 20))
    marker = verify_shared_checkpoint(checkpoint_dir)
    with gzip.open(checkpoint_dir / "replay.pkl.gz", "rb") as stream:
        with BufferedReader(stream) as buffered:
            restored = pickle.load(buffered)
    assert restored.shared_bank is None and restored.full
    restored.rebind_donor(bank, relabel_cache=RelabelCache(spec))
    restore_shared_sidecar(checkpoint_dir, restored, reward_spec=spec)
    assert marker["bank_content_digest"] == restored.shared_bank.identity.content_digest
    assert restored.shared_ratio == 0.5 and restored.observations[-1, 0, 0] == 0.25
    return {"bank_version": updated["experience_bank_version"], "bank_digest": updated["expected_digest"],
            "shared_ratio": restored.shared_ratio, "online_replay_bytes": ONLINE_BYTES, "bank_rows": len(bank),
            "checkpoint_bytes": sum(file.stat().st_size for file in checkpoint_dir.iterdir())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    root = parser.parse_args().out.resolve()
    if os.environ.get("CARDX_EXECUTION_SCOPE") != "offline":
        raise RuntimeError("Capacity probe requires offline-only authorization")
    root.mkdir(exist_ok=False, parents=True)
    phase = "preflight"
    stop = Event()
    samples = {}
    timings = {}
    started = perf_counter()
    phase_started = started
    info = {"completed": False, "simulator": 0, "optimizer_updates": 0, "provider_requests": 0,
            "initial_bytes": memory_sample()}

    def observe():
        while not stop.wait(.1):
            values = memory_sample()
            samples.setdefault(phase, []).append(values)

    def stage(next_phase, projected):
        nonlocal phase, phase_started
        if perf_counter() - started > 900:
            raise TimeoutError("Capacity probe reached its elapsed ceiling")
        now = perf_counter()
        timings[phase] = now - phase_started
        values = guard(root, projected)
        phase, phase_started = next_phase, now
        samples.setdefault(phase, []).append(values)

    monitor = Thread(target=observe, daemon=True)
    try:
        # Use the existing capacity preflight projection even though this probe releases replay before reload.
        info["preflight_projection_bytes"] = 2 * ONLINE_BYTES + ROWS * (2 * 116 + 2) * 4
        stage("admitted", info["preflight_projection_bytes"])
        monitor.start()
        info.update(run(root, stage))
        stage("completed", 0)
        info["completed"] = True
    except Exception as exc:
        info["error"] = str(exc)
        raise
    finally:
        stop.set()
        if monitor.ident is not None:
            monitor.join()
        info["phase_seconds"] = timings
        info["disk_bytes"] = sum(file.stat().st_size for file in root.rglob("*") if file.is_file())
        info["phase_memory"] = {
            label: {"samples": len(rows),
                    "peak_working_set_bytes": max(r["peak_working_set"] for r in rows),
                    "peak_private_commit_bytes": max(r["private_commit"] for r in rows),
                    "minimum_available_ram_bytes": min(r["host_available"] for r in rows),
                    "minimum_system_commit_headroom_bytes": min(r["host_commit_headroom"] for r in rows)}
            for label, rows in samples.items()
        }
        write_json(root / "MEASUREMENTS.json", info)


if __name__ == "__main__":
    main()
