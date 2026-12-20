"""Immutable factual experience bank built from verified training transition archives."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Iterable, Literal, Mapping

import numpy as np

from cardx.scenarios import canonical_digest
from cardx.environment_profile import H15, environment_contract
from cardx.transitions import SCHEMA, iter_shards, load_manifest


class BankIngestError(ValueError):
    """Rejected donor archive, partition, schema, or replicate isolation violation."""


IngestionPolicy = Literal["complete", "prefix", "stride", "uniform_deterministic"]

_FORBIDDEN_PATH_MARKERS = (
    "/eval/", "\\eval\\", "/final/", "\\final\\",
    "/calibration/", "\\calibration\\",
    "/held_out/", "\\held_out\\", "/held-out/", "\\held-out\\",
    "eval_events", "FINAL_HELD",
)

ENV_CONTRACT_H10 = "crowdnav-h10-obs116-act2"
REQUIRED_COLLISION = "crowdnav-pre-integration-v1"


@dataclass(frozen=True)
class DonorProvenance:
    """Scientific donor binding — not path-name isolation alone."""

    experiment_id: str
    archive_root: str
    archive_manifest_sha256: str
    partition: str
    env_contract: str
    collision_semantics: str
    schema_version: int
    source_identity: Mapping[str, Any]
    scenario_reservation: Mapping[str, Any]
    ingestion_policy: str
    ingestion_seed: int | None
    capacity: int
    exclude_incomplete_episodes: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "archive_root": self.archive_root,
            "archive_manifest_sha256": self.archive_manifest_sha256,
            "partition": self.partition,
            "env_contract": self.env_contract,
            "collision_semantics": self.collision_semantics,
            "schema_version": self.schema_version,
            "source_identity": dict(self.source_identity),
            "scenario_reservation": dict(self.scenario_reservation),
            "ingestion_policy": self.ingestion_policy,
            "ingestion_seed": self.ingestion_seed,
            "capacity": self.capacity,
            "exclude_incomplete_episodes": self.exclude_incomplete_episodes,
        }


@dataclass(frozen=True)
class BankIdentity:
    bank_id: str
    replicate_id: str
    partition: str
    env_contract: str
    obs_dim: int
    action_dim: int
    capacity: int
    count: int
    schema_version: int
    collision_semantics: str
    content_digest: str
    provenance: Mapping[str, Any]
    # Legacy aliases for older callers/tests
    donor_archive: str = ""
    donor_archive_sha256: str = ""
    source_identity: Mapping[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "bank_id": self.bank_id,
            "replicate_id": self.replicate_id,
            "partition": self.partition,
            "env_contract": self.env_contract,
            "obs_dim": self.obs_dim,
            "action_dim": self.action_dim,
            "capacity": self.capacity,
            "count": self.count,
            "schema_version": self.schema_version,
            "collision_semantics": self.collision_semantics,
            "content_digest": self.content_digest,
            "provenance": dict(self.provenance),
            "donor_archive": self.donor_archive,
            "donor_archive_sha256": self.donor_archive_sha256,
            "source_identity": dict(self.source_identity or {}),
        }


def _posix(path: Path) -> str:
    return path.resolve().as_posix()


def _reject_forbidden_path(path: Path) -> None:
    text = _posix(path).lower()
    for marker in _FORBIDDEN_PATH_MARKERS:
        if marker.lower() in text:
            raise BankIngestError(f"Refusing non-training donor path marker {marker!r}: {path}")


def _archive_manifest_digest(root: Path) -> str:
    manifest, _ = load_manifest(root)
    return sha256(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _content_fingerprint(pre_obs, action, next_obs, terminated, truncated, timeout) -> str:
    payload = (
        np.ascontiguousarray(pre_obs, dtype=np.float32).tobytes()
        + np.ascontiguousarray(action, dtype=np.float32).tobytes()
        + np.ascontiguousarray(next_obs, dtype=np.float32).tobytes()
        + bytes([bool(terminated), bool(truncated), bool(timeout)])
    )
    return sha256(payload).hexdigest()


def _freeze_array(array: np.ndarray) -> np.ndarray:
    return np.frombuffer(array.tobytes(order="C"), dtype=array.dtype).reshape(array.shape)


def _select_indices(n_total: int, capacity: int, policy: IngestionPolicy, seed: int | None) -> np.ndarray:
    if capacity < 1:
        raise BankIngestError("Capacity must be positive")
    if n_total < 1:
        raise BankIngestError("Archive has no transitions")
    if policy == "complete":
        if n_total > capacity:
            raise BankIngestError(
                f"complete ingestion requires capacity>={n_total}, got capacity={capacity}"
            )
        return np.arange(n_total, dtype=np.int64)
    take = min(capacity, n_total)
    if policy == "prefix":
        return np.arange(take, dtype=np.int64)
    if policy == "stride":
        # Evenly spaced indices across the full archive (deterministic, not earliest-only).
        if take == n_total:
            return np.arange(n_total, dtype=np.int64)
        return np.unique(np.linspace(0, n_total - 1, num=take, dtype=np.int64))
    if policy == "uniform_deterministic":
        if seed is None:
            raise BankIngestError("uniform_deterministic ingestion requires ingestion_seed")
        rng = np.random.RandomState(int(seed))
        return np.sort(rng.choice(n_total, size=take, replace=False).astype(np.int64))
    raise BankIngestError(f"Unknown ingestion_policy: {policy}")


class ExperienceBank:
    """Bounded, write-protected, memory-resident factual transitions for shared sampling."""

    def __init__(
        self,
        *,
        identity: BankIdentity,
        pre_obs: np.ndarray,
        actions: np.ndarray,
        next_obs: np.ndarray,
        terminated: np.ndarray,
        truncated: np.ndarray,
        timeout: np.ndarray,
        original_sac_reward: np.ndarray,
        simulator_reward: np.ndarray,
        training_step: np.ndarray,
        episode_id: np.ndarray,
        fingerprints: list[str],
        record_keys: list[str] | None = None,
        success: np.ndarray | None = None,
        sim_collision: np.ndarray | None = None,
        geometric_overlap: np.ndarray | None = None,
        minimum_clearance: np.ndarray | None = None,
    ):
        n = identity.count
        if n == 0:
            raise BankIngestError("Experience bank is empty")
        self.identity = identity
        self.pre_obs = _freeze_array(np.asarray(pre_obs, dtype=np.float32))
        self.actions = _freeze_array(np.asarray(actions, dtype=np.float32))
        self.next_obs = _freeze_array(np.asarray(next_obs, dtype=np.float32))
        self.terminated = _freeze_array(np.asarray(terminated, dtype=np.bool_))
        self.truncated = _freeze_array(np.asarray(truncated, dtype=np.bool_))
        self.timeout = _freeze_array(np.asarray(timeout, dtype=np.bool_))
        self.original_sac_reward = _freeze_array(np.asarray(original_sac_reward, dtype=np.float32))
        self.simulator_reward = _freeze_array(np.asarray(simulator_reward, dtype=np.float64))
        self.training_step = _freeze_array(np.asarray(training_step, dtype=np.int64))
        self.episode_id = _freeze_array(np.asarray(episode_id, dtype=np.int64))
        self.fingerprints = tuple(fingerprints)
        self.record_keys = tuple(record_keys) if record_keys is not None else tuple(
            f"step:{int(self.training_step[i])}" for i in range(n)
        )
        self.success = None if success is None else _freeze_array(np.asarray(success, dtype=np.bool_))
        self.sim_collision = None if sim_collision is None else _freeze_array(np.asarray(sim_collision, dtype=np.bool_))
        self.geometric_overlap = (
            None if geometric_overlap is None
            else _freeze_array(np.asarray(geometric_overlap, dtype=np.bool_))
        )
        self.minimum_clearance = (
            None if minimum_clearance is None
            else _freeze_array(np.asarray(minimum_clearance, dtype=np.float64))
        )
        self._id_prefix = identity.bank_id
        self._done_mask = _freeze_array(np.logical_or(self.terminated, self.truncated))
        self._validate_shapes(n)

    def _validate_shapes(self, n: int) -> None:
        if self.pre_obs.shape != (n, self.identity.obs_dim):
            raise BankIngestError("pre_obs shape mismatch")
        if self.actions.shape != (n, self.identity.action_dim):
            raise BankIngestError("action shape mismatch")
        if self.next_obs.shape != (n, self.identity.obs_dim):
            raise BankIngestError("next_obs shape mismatch")
        for name in (
            "terminated", "truncated", "timeout", "original_sac_reward",
            "simulator_reward", "training_step", "episode_id",
        ):
            if len(getattr(self, name)) != n:
                raise BankIngestError(f"{name} length mismatch")
        if len(self.fingerprints) != n or len(self.record_keys) != n:
            raise BankIngestError("fingerprint/record_key length mismatch")
        for name in ("success", "sim_collision", "geometric_overlap", "minimum_clearance"):
            value = getattr(self, name)
            if value is not None and len(value) != n:
                raise BankIngestError(f"{name} length mismatch")

    def __len__(self) -> int:
        return self.identity.count

    def transition_id(self, index: int) -> str:
        if not 0 <= index < len(self):
            raise IndexError(index)
        # Include archive record key so content-equal repeats remain distinct identities.
        return f"{self._id_prefix}:{self.record_keys[index]}:{self.fingerprints[index][:16]}"

    def dones(self) -> np.ndarray:
        return self._done_mask

    def has_event_columns(self) -> bool:
        return all(
            getattr(self, name) is not None
            for name in ("success", "sim_collision", "geometric_overlap", "minimum_clearance")
        )

    def canonical_events(self, index: int) -> dict[str, Any]:
        if not self.has_event_columns():
            raise BankIngestError("Bank lacks event columns required for event_aware_v1")
        return {
            "success": bool(self.success[index]),
            "native_collision": bool(self.sim_collision[index]),
            "geometric_overlap": bool(self.geometric_overlap[index]),
            "timeout": bool(self.timeout[index]),
            "terminated": bool(self.terminated[index]),
            "truncated": bool(self.truncated[index]),
            "minimum_clearance": float(self.minimum_clearance[index]),
        }

    def assert_compatible(
        self,
        *,
        obs_dim: int,
        action_dim: int,
        env_contract: str,
        allowed_replicate_ids: Iterable[str] | None = None,
        consumer_replicate_id: str | None = None,
        scientific: bool = False,
        require_collision_semantics: str = REQUIRED_COLLISION,
        require_schema_version: int = 1,
    ) -> None:
        if self.identity.partition != "training":
            raise BankIngestError("Bank partition is not training")
        if self.identity.obs_dim != obs_dim or self.identity.action_dim != action_dim:
            raise BankIngestError("Observation/action schema incompatible with consumer")
        if self.identity.env_contract != env_contract:
            raise BankIngestError("Environment contract incompatible with consumer")
        if self.identity.collision_semantics != require_collision_semantics:
            raise BankIngestError("Collision semantics incompatible with consumer")
        if int(self.identity.schema_version) != int(require_schema_version):
            raise BankIngestError("Transition schema version incompatible with consumer")
        if scientific or allowed_replicate_ids is not None:
            if allowed_replicate_ids is None:
                raise BankIngestError("Scientific runs require an explicit replicate allow-list")
            allowed = set(allowed_replicate_ids)
            if self.identity.replicate_id not in allowed:
                raise BankIngestError("Cross-replicate leakage rejected")
        _ = consumer_replicate_id  # documented for callers; allow-list is authoritative

    def export_sidecar(self) -> dict[str, Any]:
        return {"identity": self.identity.to_dict()}

    @classmethod
    def from_arrays(
        cls,
        *,
        bank_id: str,
        replicate_id: str,
        partition: str,
        env_contract: str,
        pre_obs: np.ndarray,
        actions: np.ndarray,
        next_obs: np.ndarray,
        terminated: np.ndarray,
        truncated: np.ndarray,
        timeout: np.ndarray,
        original_sac_reward: np.ndarray | None = None,
        simulator_reward: np.ndarray | None = None,
        training_step: np.ndarray | None = None,
        episode_id: np.ndarray | None = None,
        capacity: int | None = None,
        source_identity: Mapping[str, Any] | None = None,
        donor_archive: str = "synthetic",
        donor_archive_sha256: str = "",
        schema_version: int = 1,
        collision_semantics: str = REQUIRED_COLLISION,
        allow_content_duplicates: bool = True,
        provenance: Mapping[str, Any] | None = None,
        success: np.ndarray | None = None,
        sim_collision: np.ndarray | None = None,
        geometric_overlap: np.ndarray | None = None,
        minimum_clearance: np.ndarray | None = None,
    ) -> "ExperienceBank":
        if partition != "training":
            raise BankIngestError("Only training partition banks are authorized")
        n = len(pre_obs)
        if capacity is not None and n > capacity:
            raise BankIngestError("Array length exceeds capacity")
        capacity = n if capacity is None else capacity
        steps = (
            np.asarray(training_step, dtype=np.int64)
            if training_step is not None else np.arange(1, n + 1, dtype=np.int64)
        )
        record_keys = [f"step:{int(steps[i])}" for i in range(n)]
        if len(set(record_keys)) != n:
            raise BankIngestError("Duplicate archive record keys (training_step) detected")
        fingerprints = [
            _content_fingerprint(pre_obs[i], actions[i], next_obs[i], terminated[i], truncated[i], timeout[i])
            for i in range(n)
        ]
        if not allow_content_duplicates and len(set(fingerprints)) != n:
            raise BankIngestError("Duplicate factual transition content detected")
        fact_columns = (
            (success, "?"), (sim_collision, "?"), (geometric_overlap, "?"),
            (minimum_clearance, "<f8"), (original_sac_reward, "<f4"),
            (simulator_reward, "<f8"), (episode_id, "<i8"),
        )
        content_digest = canonical_digest({
            "fingerprints": fingerprints, "record_keys": record_keys, "n": n,
            "extra_facts": [
                None if values is None else sha256(np.asarray(values, dtype=dtype).tobytes()).hexdigest()
                for values, dtype in fact_columns
            ],
        })
        prov = dict(provenance or {
            "experiment_id": bank_id,
            "archive_root": donor_archive,
            "archive_manifest_sha256": donor_archive_sha256 or sha256(content_digest.encode()).hexdigest(),
            "partition": partition,
            "env_contract": env_contract,
            "collision_semantics": collision_semantics,
            "schema_version": schema_version,
            "source_identity": dict(source_identity or {}),
            "scenario_reservation": {},
            "ingestion_policy": "from_arrays",
            "ingestion_seed": None,
            "capacity": capacity,
            "exclude_incomplete_episodes": False,
        })
        identity = BankIdentity(
            bank_id=bank_id,
            replicate_id=replicate_id,
            partition=partition,
            env_contract=env_contract,
            obs_dim=int(pre_obs.shape[1]),
            action_dim=int(actions.shape[1]),
            capacity=capacity,
            count=n,
            schema_version=schema_version,
            collision_semantics=collision_semantics,
            content_digest=content_digest,
            provenance=prov,
            donor_archive=str(prov.get("archive_root", donor_archive)),
            donor_archive_sha256=str(prov.get("archive_manifest_sha256", donor_archive_sha256)),
            source_identity=dict(prov.get("source_identity") or source_identity or {}),
        )
        zeros_f32 = np.zeros(n, dtype=np.float32)
        zeros_f64 = np.zeros(n, dtype=np.float64)
        zeros_i64 = np.zeros(n, dtype=np.int64)
        return cls(
            identity=identity,
            pre_obs=pre_obs,
            actions=actions,
            next_obs=next_obs,
            terminated=terminated,
            truncated=truncated,
            timeout=timeout,
            original_sac_reward=original_sac_reward if original_sac_reward is not None else zeros_f32,
            simulator_reward=simulator_reward if simulator_reward is not None else zeros_f64,
            training_step=steps,
            episode_id=episode_id if episode_id is not None else zeros_i64,
            fingerprints=fingerprints,
            record_keys=record_keys,
            success=success,
            sim_collision=sim_collision,
            geometric_overlap=geometric_overlap,
            minimum_clearance=minimum_clearance,
        )

    @classmethod
    def from_transition_archive(
        cls,
        root: Path | str,
        *,
        bank_id: str,
        replicate_id: str,
        capacity: int,
        env_contract: str = ENV_CONTRACT_H10,
        partition: str = "training",
        experiment_id: str | None = None,
        scenario_reservation: Mapping[str, Any] | None = None,
        ingestion_policy: IngestionPolicy = "stride",
        ingestion_seed: int | None = None,
        exclude_incomplete_episodes: bool = False,
        expected_source_identity: Mapping[str, Any] | None = None,
    ) -> "ExperienceBank":
        """
        Build a bank from a verified training archive.

        ingestion_policy:
          - complete: require capacity >= archive length; take all active rows
          - prefix: earliest `capacity` rows (engineering convenience only)
          - stride: evenly spaced rows across the full active history (default scientific)
          - uniform_deterministic: seeded sample without replacement across full history

        exclude_incomplete_episodes:
          When True, only keep transitions belonging to episodes that contain at least one
          terminated|truncated row in the *full* active archive (open final episode dropped).
        """
        root = Path(root)
        _reject_forbidden_path(root)
        if partition != "training":
            raise BankIngestError("Evaluation/calibration/final partitions cannot be ingested")
        manifest, head = load_manifest(root)
        if head["step"] < 1:
            raise BankIngestError("Donor archive has no active transitions")
        if str(manifest.get("collision_semantics")) != REQUIRED_COLLISION:
            raise BankIngestError("Archive collision semantics are incompatible")
        if int(manifest.get("schema_version", -1)) != 1:
            raise BankIngestError("Archive schema version is incompatible")
        source_identity = dict(manifest.get("identity", {}))
        source_contract = source_identity.get("environment_contract")
        if (source_contract is not None or env_contract == environment_contract(H15)) and source_contract != env_contract:
            raise BankIngestError("Archive environment identity does not match the replay contract")
        if expected_source_identity is not None and dict(expected_source_identity) != source_identity:
            raise BankIngestError("Archive source identity does not match expected experiment manifest")
        digest = _archive_manifest_digest(root)

        # Materialize active columns once (streamed shard-by-shard into lists then stack).
        buckets = {key: [] for key in (
            "pre_obs", "action", "next_obs", "terminated", "truncated", "timeout",
            "sac_reward", "simulator_reward", "training_step", "episode_id",
            "success", "sim_collision", "geometric_overlap", "minimum_clearance",
        )}
        for _, batch in iter_shards(root):
            size = len(batch["training_step"])
            for i in range(size):
                for key in buckets:
                    buckets[key].append(batch[key][i])
        n_total = len(buckets["training_step"])
        if n_total < 1:
            raise BankIngestError("No transitions ingested")

        training_step = np.asarray(buckets["training_step"], dtype=np.int64)
        if len(np.unique(training_step)) != n_total:
            raise BankIngestError("Duplicate training_step records in active archive history")

        episode_id = np.asarray(buckets["episode_id"], dtype=np.int64)
        terminated = np.asarray(buckets["terminated"], dtype=np.bool_)
        truncated = np.asarray(buckets["truncated"], dtype=np.bool_)
        done = np.logical_or(terminated, truncated)

        eligible = np.ones(n_total, dtype=np.bool_)
        if exclude_incomplete_episodes:
            complete_episodes = set(int(episode_id[i]) for i in np.flatnonzero(done))
            eligible = np.array([int(episode_id[i]) in complete_episodes for i in range(n_total)], dtype=np.bool_)
            if not eligible.any():
                raise BankIngestError("No complete episodes available under exclude_incomplete_episodes")

        eligible_idx = np.flatnonzero(eligible)
        # Map selection over eligible rows, then gather.
        local = _select_indices(len(eligible_idx), capacity, ingestion_policy, ingestion_seed)
        chosen = eligible_idx[local]

        pre_obs = np.stack([buckets["pre_obs"][i] for i in chosen]).astype(np.float32, copy=False)
        actions = np.stack([buckets["action"][i] for i in chosen]).astype(np.float32, copy=False)
        next_obs = np.stack([buckets["next_obs"][i] for i in chosen]).astype(np.float32, copy=False)
        if pre_obs.shape[1] != 116 or actions.shape[1] != 2:
            raise BankIngestError("Unexpected observation/action dimensions in archive")

        fingerprints = [
            _content_fingerprint(
                pre_obs[j], actions[j], next_obs[j],
                terminated[chosen[j]], truncated[chosen[j]], buckets["timeout"][chosen[j]],
            )
            for j in range(len(chosen))
        ]
        record_keys = [f"step:{int(training_step[i])}" for i in chosen]
        content_digest = canonical_digest({
            "fingerprints": fingerprints,
            "record_keys": record_keys,
            "n": len(chosen),
            "manifest": digest,
            "ingestion_policy": ingestion_policy,
            "ingestion_seed": ingestion_seed,
            "exclude_incomplete_episodes": exclude_incomplete_episodes,
        })
        provenance = DonorProvenance(
            experiment_id=experiment_id or bank_id,
            archive_root=_posix(root),
            archive_manifest_sha256=digest,
            partition=partition,
            env_contract=env_contract,
            collision_semantics=str(manifest["collision_semantics"]),
            schema_version=int(manifest["schema_version"]),
            source_identity=source_identity,
            scenario_reservation=dict(scenario_reservation or {}),
            ingestion_policy=ingestion_policy,
            ingestion_seed=ingestion_seed,
            capacity=capacity,
            exclude_incomplete_episodes=exclude_incomplete_episodes,
        ).to_dict()
        identity = BankIdentity(
            bank_id=bank_id,
            replicate_id=replicate_id,
            partition=partition,
            env_contract=env_contract,
            obs_dim=116,
            action_dim=2,
            capacity=capacity,
            count=len(chosen),
            schema_version=int(manifest["schema_version"]),
            collision_semantics=str(manifest["collision_semantics"]),
            content_digest=content_digest,
            provenance=provenance,
            donor_archive=_posix(root),
            donor_archive_sha256=digest,
            source_identity=source_identity,
        )
        _ = SCHEMA
        return cls(
            identity=identity,
            pre_obs=pre_obs,
            actions=actions,
            next_obs=next_obs,
            terminated=terminated[chosen],
            truncated=truncated[chosen],
            timeout=np.asarray([buckets["timeout"][i] for i in chosen], dtype=np.bool_),
            original_sac_reward=np.asarray([buckets["sac_reward"][i] for i in chosen], dtype=np.float32),
            simulator_reward=np.asarray([buckets["simulator_reward"][i] for i in chosen], dtype=np.float64),
            training_step=training_step[chosen],
            episode_id=episode_id[chosen],
            fingerprints=fingerprints,
            record_keys=record_keys,
            success=np.asarray([buckets["success"][i] for i in chosen], dtype=np.bool_),
            sim_collision=np.asarray([buckets["sim_collision"][i] for i in chosen], dtype=np.bool_),
            geometric_overlap=np.asarray([buckets["geometric_overlap"][i] for i in chosen], dtype=np.bool_),
            minimum_clearance=np.asarray([buckets["minimum_clearance"][i] for i in chosen], dtype=np.float64),
        )


def reject_eval_ingestion(path: Path | str) -> None:
    """Public helper for tests and callers."""
    _reject_forbidden_path(Path(path))
