"""Campaign-owned, immutable H15 replay archives composed from settled training."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from shutil import disk_usage
from tempfile import TemporaryDirectory
from time import perf_counter, process_time

import numpy as np

from cardx.environment_profile import H15, environment_contract
from cardx.files import file_sha256
from cardx.h5.contracts import H5Error
from cardx.recording import checkpoint_link
from cardx.scenarios import canonical_digest
from cardx.transitions import iter_shards, load_manifest, open_recorder, read_json, write_json

VERSION = "DEB_V1"
CAPACITY = 300_000


@dataclass(frozen=True)
class Composition:
    native_anchor_percent: int = 50
    seed: int = 0

    @classmethod
    def from_config(cls, config):
        if not isinstance(config, dict) or set(config) - set(asdict(cls())):
            raise H5Error("Invalid DEB composition")
        rule = cls(**config)
        if (type(rule.native_anchor_percent) is not int or not 1 <= rule.native_anchor_percent <= 100
                or type(rule.seed) is not int or not 0 <= rule.seed < 2**32):
            raise H5Error("Invalid DEB anchor or sampling seed")
        return rule


def _descriptor(path, root, candidate, expected_steps, *, checkpoint=None):
    if path.resolve() != path or not path.is_relative_to(root):
        raise H5Error("DEB source escaped its campaign training namespace")
    manifest, head = load_manifest(path)
    if (manifest["identity"].get("environment_contract") != environment_contract(H15)
            or head["step"] != expected_steps):
        raise H5Error("DEB source has incompatible environment or unsettled horizon")
    reward_digest = None
    if checkpoint is not None:
        directory, cursor = checkpoint_link(path.parent)
        record = read_json(directory / "checkpoint.json")
        if cursor != head or record["identity"] != manifest["identity"]:
            raise H5Error("DEB training archive differs from its settled checkpoint")
        checkpoint = file_sha256(directory / "checkpoint.json")
        reward_digest = record["identity"].get("reward_sha256")
    return {
        "path": path.relative_to(root).as_posix(), "candidate": candidate,
        "rows": expected_steps, "manifest_sha256": file_sha256(path / "manifest.json"),
        "head": head, "checkpoint_sha256": checkpoint, "reward_sha256": reward_digest,
    }


def _strata(batch):
    unsafe = batch["sim_collision"] | batch["geometric_overlap"]
    ended = batch["terminated"] | batch["truncated"]
    event = np.select([unsafe, batch["success"], ended], [0, 1, 2], default=3)
    stage = np.digitize(batch["episode_step"], [10, 40])
    return event * 3 + stage


def _sample(path, count, rng):
    buckets = [[] for _ in range(12)]
    for _, batch in iter_shards(path):
        strata = _strata(batch)
        for key in range(12):
            buckets[key].append(batch["training_step"][strata == key])
    groups = [np.concatenate(parts) for parts in buckets]
    available = np.array([len(group) for group in groups])
    quota = np.zeros(12, dtype=int)
    remaining = count
    while remaining:
        active = np.flatnonzero(quota < available)
        if not len(active):
            raise H5Error("DEB source contains fewer transitions than promised")
        share = max(1, remaining // len(active))
        for key in active:
            take = min(share, available[key] - quota[key], remaining)
            quota[key] += take
            remaining -= take
    selected = np.sort(np.concatenate([rng.choice(group, size=n, replace=False)
                                       for group, n in zip(groups, quota)]))
    return selected, quota.tolist()


def verify_publication(metadata, *, verify_filesystem):
    """Validate published identity; normal donor binding also hashes active shards."""
    version = metadata["experience_bank_version"]
    if (type(version) is not int or not 1 <= version <= 3
            or not isinstance(metadata.get("bank_version_digest"), str)
            or len(metadata["bank_version_digest"]) != 64):
        raise ValueError("Invalid experience bank version pin")
    if not verify_filesystem:
        return
    path = Path(metadata["bank_publication"])
    doc = read_json(path)
    unsigned = {key: value for key, value in doc.items() if key != "bank_version_digest"}
    if (doc["contract"] != VERSION or doc["bank_version_digest"] != canonical_digest(unsigned)
            or doc["bank_version_digest"] != metadata["bank_version_digest"]
            or doc["version"] != version
            or doc["environment_contract"] != metadata["environment_contract"]
            or doc["archive_manifest_sha256"] != metadata["manifest_sha256"]
            or doc["archive"] != metadata["path"]
            or metadata["expected_digest"] != doc["bank_version_digest"]):
        raise ValueError("Experience bank publication does not match the pin")


def publish(root, version, native, rule, *, campaign_digest, ages=None, fixture=False, smoke_grant=None):
    """Commit a directory rename under the campaign lock; an interrupted build is invisible."""
    from cardx.integrated.campaign_donor import training_archive
    from cardx.experience.bank import _reject_forbidden_path

    if not 1 <= version <= 3:
        raise H5Error("Unsupported DEB version")
    path = Path(native["path"])
    if path != training_archive(root).resolve() or path != training_archive(root):
        raise H5Error("DEB requires its own campaign native donor")
    _reject_forbidden_path(path)
    manifest_path = path / "manifest.json"
    manifest, head = load_manifest(path)
    capacity = head["step"] if fixture else CAPACITY
    if smoke_grant is not None:
        from cardx.integrated.campaign_donor import SMOKE_DONOR_STEPS
        from cardx.integrated.h15_qualification_contract import verify_smoke_authorization

        smoke_digest = verify_smoke_authorization(smoke_grant, root)
        if (fixture or not smoke_grant.get("ags_deb_qualification") or version > 2
                or native.get("smoke_authorization_sha256") != smoke_digest
                or smoke_digest != campaign_digest):
            raise H5Error("DEB qualification bank identity mismatch")
        capacity = SMOKE_DONOR_STEPS
    elif native.get("smoke_only"):
        raise H5Error("A smoke donor cannot seed a production bank")
    if (not 0 < capacity <= CAPACITY or file_sha256(manifest_path) != native["manifest_sha256"]
            or manifest["identity"].get("environment_contract") != environment_contract(H15)):
        raise H5Error("DEB native archive differs from the original pin")
    sources = [_descriptor(path, root, "native", capacity)]
    stage = root / f"g{version - 1}"
    for cid, age in sorted((ages or {}).items()):
        if not age:
            continue
        if not isinstance(cid, str) or cid not in {f"h15-gen{version - 1}_slot_{i}" for i in range(3)}:
            raise H5Error("DEB candidate is outside the previous H15 generation")
        candidate = stage / "candidates" / cid / "transitions"
        sources.append(_descriptor(candidate, root, cid, age, checkpoint=True))
    if len({source["manifest_sha256"] for source in sources}) != len(sources):
        raise H5Error("Duplicate DEB training archive identity")
    bank_root = root / "banks"
    bank_root.mkdir(exist_ok=True)
    target = bank_root / f"v{version}"
    archive = path if version == 1 else target / "transitions"
    intent = {
        "contract": VERSION, "version": version, "campaign_sha256": campaign_digest,
        "environment_contract": environment_contract(H15), "sources": sources,
        "composition": asdict(rule), "archive": str(archive), "capacity": capacity,
    }

    def pin(doc):
        result = {**native, "path": str(archive), "experience_bank_version": version,
                  "bank_publication": str(target / "BANK.json"), "bank_version_digest": doc["bank_version_digest"],
                  "manifest_sha256": doc["archive_manifest_sha256"]}
        result["expected_digest"] = doc["bank_version_digest"]
        verify_publication(result, verify_filesystem=True)
        _, output_head = load_manifest(archive)
        if file_sha256(archive / "manifest.json") != result["manifest_sha256"] or output_head["step"] != capacity:
            raise H5Error("Experience bank dataset mismatch")
        for _shard, _batch in iter_shards(archive):
            pass
        return result

    if target.exists():
        doc = read_json(target / "BANK.json")
        if any(doc.get(key) != value for key, value in intent.items()):
            raise H5Error("Experience bank recovery intent changed")
        return pin(doc)

    from cardx.resources import memory_bytes

    if not fixture:
        available, *_ = memory_bytes()
        if available is None or available < 4 * (1 << 30) or disk_usage(root).free < 70 * (1 << 30):
            raise H5Error("H15 live host resource floor failed before bank publication")
    start, cpu = perf_counter(), process_time()
    dataset_bytes_written = 0
    with TemporaryDirectory(prefix=f".v{version}-", dir=bank_root) as tmp:
        pending = Path(tmp) / "publish"
        pending.mkdir()
        counts = [{"candidate": "native", "selected": capacity}]
        output_sha = native["manifest_sha256"]
        if version == 1:
            for _shard, _batch in iter_shards(path):
                pass
        else:
            dynamic_budget = capacity * (100 - rule.native_anchor_percent) // 100
            # Fixed equal ceilings prevent a short source from transferring its quota to a rival.
            candidates = sources[1:]
            limits = [min(s["rows"], dynamic_budget // len(candidates)) for s in candidates]
            quotas = [capacity - sum(limits), *limits]
            rng = np.random.default_rng(rule.seed + version)
            counts = []
            with open_recorder(pending / "transitions", {
                "environment_contract": environment_contract(H15), "bank_intent_sha256": canonical_digest(intent),
            }, shard_size=4096) as recorder:
                for source_index, (source, quota) in enumerate(zip(sources, quotas)):
                    source_path = root / source["path"]
                    if file_sha256(source_path / "manifest.json") != source["manifest_sha256"]:
                        raise H5Error("DEB source changed during compilation")
                    selected, strata = _sample(source_path, quota, rng)
                    counts.append({"candidate": source["candidate"], "selected": quota, "strata": strata,
                                   "selection_sha256": canonical_digest(selected.tolist())})
                    for shard, batch in iter_shards(source_path):
                        begin, end = selected.searchsorted([shard["first"], shard["last"] + 1])
                        for i in selected[begin:end] - shard["first"]:
                            row = {key: column[i] for key, column in batch.items()}
                            row.update(training_step=recorder.step + 1, sac_reward=0.,
                                       episode_id=int(row["episode_id"]) + source_index * (CAPACITY + 1))
                            recorder.append(**row)
                if recorder.step != capacity:
                    raise H5Error("DEB compilation did not fill its declared capacity")
            output_sha = file_sha256(pending / "transitions" / "manifest.json")
            dataset_bytes_written = sum(p.stat().st_size for p in (pending / "transitions").iterdir()
                                        if p.is_file())
        doc = {**intent, "counts": counts, "archive_manifest_sha256": output_sha,
               "published_at": datetime.now(timezone.utc).isoformat(),
               "compilation": {"wall_seconds": perf_counter() - start, "cpu_seconds": process_time() - cpu,
                               "controller_peak_working_set_bytes": memory_bytes()[2],
                               "dataset_bytes_written": dataset_bytes_written, "simulator_interactions": 0}}
        doc["bank_version_digest"] = canonical_digest(doc)
        write_json(pending / "BANK.json", doc)
        pending.rename(target)
    return pin(doc)
