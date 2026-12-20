"""Authorized H2 live Shared-SAC segment executor (reuses H1 primitives).

This module is the only place the live smoke path constructs SAC / PilotEnvironment /
SharedReplay. The H2 adapter orchestrates admission, binding, pause/resume and calls here.
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from time import perf_counter
from typing import Any, Optional

import numpy as np

from cardx.checkpoint import (
    PilotEnvironment,
    advance,
    fingerprint,
    replay_fingerprint,
    resolve_identity,
    rng_state,
    simulator_fingerprint,
)
from cardx.config import Config
from cardx.event_reward import (
    REWARD_ABI,
    EpisodeCleanSuccessTracker,
    event_aware_reward_identity,
    make_event_aware_reward,
)
from cardx.experience.bank import ExperienceBank
from cardx.experience.checkpoint_ext import restore_shared_checkpoint, verify_shared_checkpoint
from cardx.experience.relabel import RelabelCache
from cardx.experience.sb3_adapter import SharedReplayBuffer, attach_shared_replay
from cardx.learner import make_sac, resolved_sac
from cardx.recording import TrainingObserver, checkpoint_link, publish_checkpoint, recover_checkpoint_publication
from cardx.resources import BudgetExceeded, current_attempt
from cardx.scenarios import canonical_digest
from cardx.scout import H1_DONOR_ARCHIVE, H1_DONOR_DIGEST, index_checkpoint, prune_recovery
from cardx.environment_profile import H10, H15, environment_contract
from cardx.transitions import open_recorder, read_json, write_json

ENV_CONTRACT = "crowdnav-h10-obs116-act2"
RECOVERY_EVERY = 1000
DONOR_RUN = Path("runs/rq2/scout/attempt-fresh-postfrq/run.json")


def reward_spec_for(reward_id: str):
    from cardx.experience.relabel import event_aware_spec_for

    try:
        return event_aware_spec_for(reward_id)
    except ValueError as exc:
        raise ValueError(f"Unsupported shared reward_id: {reward_id}") from exc


def reward_spec_for_authorized(
    reward_id: str,
    *,
    authorization: dict | None = None,
    modular_artifact: str | Path | None = None,
    candidate_id: str | None = None,
):
    """Legacy reward_id, or sealed modular when authorization admits it."""
    if modular_artifact is not None or str(reward_id).startswith("h4_modular_v1"):
        from cardx.h4.integration import h2_reward_spec_for_live

        return h2_reward_spec_for_live(
            reward_id,
            modular_artifact=str(modular_artifact) if modular_artifact else None,
            authorization=authorization,
            candidate_id=candidate_id,
        )
    return reward_spec_for(reward_id)


def build_modular_identity(config: Config, modular_identity: dict, scenario: dict) -> dict:
    """Checkpoint identity for sealed modular rewards (device=cpu, same resolve_identity path)."""
    from cardx.scenarios import canonical_digest

    digest = str(modular_identity["composer_sha256"])
    identity = resolve_identity(
        digest,
        canonical_digest(config.fields()),
        canonical_digest(scenario),
    )
    identity["runtime"]["device"] = "cpu"
    if config.environment_profile != H10:
        identity["environment_contract"] = environment_contract(config.environment_profile)
    return identity


_FROZEN_DONOR_BANK_CACHE: dict[str, ExperienceBank] = {}


def load_frozen_donor_bank_only(root: Path) -> ExperienceBank:
    """Load the immutable frozen donor once per process (shared across rewards)."""
    cache_key = str(Path(root).resolve())
    cached = _FROZEN_DONOR_BANK_CACHE.get(cache_key)
    if cached is not None:
        return cached
    run = read_json(root / DONOR_RUN)
    bank = ExperienceBank.from_transition_archive(
        root / H1_DONOR_ARCHIVE,
        bank_id="rq2-reward-a-donor-v0",
        replicate_id="rq2-fresh-outer",
        capacity=300_000,
        env_contract=ENV_CONTRACT,
        partition="training",
        experiment_id="rq2-fresh-postfrq",
        scenario_reservation=dict(run.get("scenario_contract") or {}),
        ingestion_policy="complete",
        expected_source_identity=dict(run["identity"]),
    )
    if bank.identity.content_digest != H1_DONOR_DIGEST:
        raise ValueError(f"Donor digest mismatch: {bank.identity.content_digest}")
    if len(bank) != 300_000:
        raise ValueError(f"Donor count mismatch: {len(bank)}")
    _FROZEN_DONOR_BANK_CACHE[cache_key] = bank
    return bank


def load_frozen_donor_bank(root: Path, reward_id: str):
    return load_frozen_donor_bank_only(root), reward_spec_for(reward_id)


def load_h15_campaign_bank(metadata, *, smoke_digest=None):
    from cardx.h2.source import bind_campaign_donor
    from cardx.transitions import load_manifest
    from cardx.integrated.campaign_donor import materialize_bank

    provenance = bind_campaign_donor(metadata, verify_filesystem=True, smoke_digest=smoke_digest)
    if metadata.get("environment_contract") != environment_contract(H15):
        raise ValueError("Expected the pinned H15 campaign donor")
    root = Path(provenance.donor_path)
    manifest, _ = load_manifest(root)
    bank = materialize_bank(root, provenance.donor_horizon, metadata["environment_contract"],
                            manifest["identity"], smoke=bool(smoke_digest))
    if "experience_bank_version" in metadata:
        # The publication digest binds the verified dataset and its campaign lineage.
        from dataclasses import replace

        bank.identity = replace(bank.identity, content_digest=metadata["bank_version_digest"])
    if (len(bank) != provenance.donor_horizon or bank.identity.content_digest != provenance.donor_digest):
        raise ValueError("H15 donor materialization does not match the authorized identity")
    return bank


def build_identity(config: Config, reward_id: str, scenario: dict) -> dict:
    """Match cardx.run._reward_and_identity (including runtime.device=cpu)."""
    from cardx.run import _reward_and_identity

    _, identity, _, _ = _reward_and_identity(
        config,
        None,
        reward_mode=REWARD_ABI,
        reward_id=reward_id,
        scenario_contract=scenario,
    )
    return identity


def detailed_state_fingerprint(model, env) -> dict[str, Any]:
    """Exact switching-equivalence payload (bytes of learner + env + shared sidecar)."""
    import torch

    buf = model.replay_buffer
    meta = dict(getattr(buf, "last_batch_meta", {}) or {})
    actor_opt = fingerprint(model.actor.optimizer.state_dict()) if model.actor.optimizer else None
    critic_opt = fingerprint(model.critic.optimizer.state_dict()) if model.critic.optimizer else None
    ent_opt = (
        fingerprint(model.ent_coef_optimizer.state_dict()) if model.ent_coef_optimizer else None
    )
    adapter = buf.adapter_state() if isinstance(buf, SharedReplayBuffer) else None

    def _net_fp(module) -> str:
        return fingerprint(torch.nn.utils.parameters_to_vector([p.detach().cpu() for p in module.parameters()]))

    def _jsonable(value):
        if isinstance(value, np.ndarray):
            return value.tolist()
        if isinstance(value, np.generic):
            return value.item()
        if isinstance(value, (list, tuple)):
            return [_jsonable(v) for v in value]
        if isinstance(value, dict):
            return {str(k): _jsonable(v) for k, v in value.items()}
        return value

    return {
        "parameters": fingerprint(model.get_parameters()),
        "actor": _net_fp(model.actor),
        "critic": _net_fp(model.critic),
        "critic_target": _net_fp(model.critic_target),
        "actor_optimizer": actor_opt,
        "critic_optimizer": critic_opt,
        "log_ent_coef": fingerprint(model.log_ent_coef),
        "ent_coef_optimizer": ent_opt,
        "learning_starts": int(model.learning_starts),
        "schedule_horizon": int(model._total_timesteps),
        "num_timesteps": int(model.num_timesteps),
        "n_updates": int(model._n_updates),
        "own_replay": replay_fingerprint(buf),
        "replay_pos": int(buf.pos),
        "replay_full": bool(buf.full),
        "shared_adapter": None if adapter is None else {
            "shared_ratio": adapter["shared_ratio"],
            "bank_content_digest": adapter["bank_content_digest"],
            "reward": _jsonable(adapter.get("reward")),
            "sampler": _jsonable(adapter.get("sampler")),
            "gradient_batches_with_shared": adapter.get("gradient_batches_with_shared"),
            "last_batch_meta": {
                "n_own": meta.get("n_own"),
                "n_shared": meta.get("n_shared"),
                "actual_shared_ratio": meta.get("actual_shared_ratio"),
                "shared_transition_ids": _jsonable(meta.get("shared_transition_ids")),
                "own_indices": _jsonable(meta.get("own_indices")),
                "shared_indices": _jsonable(meta.get("shared_indices")),
            },
        },
        "learner_rng": fingerprint(rng_state()),
        "simulator": simulator_fingerprint(env),
        "last_obs": fingerprint(model._last_obs),
        "space_rng": fingerprint(model.action_space.np_random.bit_generator.state),
    }


def _ensure_run_metadata(
    root: Path,
    *,
    config: Config,
    identity: dict,
    reward_id: str,
    scenario: dict,
    shared_ratio: float,
    authorization_sha256: str,
    attempt_id: str,
    candidate_id: str,
    execution_id: str,
    modular_identity: dict | None = None,
    modular_artifact: str | None = None,
):
    if (root / "run.json").is_file():
        stored = read_json(root / "run.json")
        if stored["identity"] != identity or stored["authorization_sha256"] != authorization_sha256:
            raise ValueError("Incompatible candidate run identity")
        return
    root.mkdir(parents=True, exist_ok=True)
    write_json(root / "run.json", {
        "configuration": config.fields(),
        "identity": identity,
        "reward": REWARD_ABI,
        "reward_id": reward_id,
        "scenario_contract": scenario,
        "attempt_id": attempt_id,
        "authorization_sha256": authorization_sha256,
        "shared_ratio": float(shared_ratio),
        "candidate_id": candidate_id,
        "execution_id": execution_id,
        "family": "h2-smoke" if modular_identity is None else "h4-live-engineering",
        "recovery_every": RECOVERY_EVERY,
        "scientific_boundaries": [],
        "evaluation_policy": "NONE_AUTHORIZED",
        "modular_artifact": modular_artifact,
    })
    write_json(root / "sac_resolved.json", resolved_sac(config))
    if modular_identity is not None:
        write_json(root / "reward_event_aware.json", dict(modular_identity))
    else:
        write_json(root / "reward_event_aware.json", event_aware_reward_identity(reward_id))


def execute_shared_segment(
    *,
    repo_root: Path,
    candidate_root: Path,
    config: Config,
    reward_id: str,
    scenario: dict,
    shared_ratio: float,
    target: int,
    horizon: int,
    authorization_sha256: str,
    attempt_id: str,
    candidate_id: str,
    execution_id: str,
    resume: bool,
    bank: ExperienceBank,
    reward_spec,
    fingerprint_steps: Optional[set[int]] = None,
    recovery_every: int = RECOVERY_EVERY,
    require_eval: bool = False,
    modular_artifact: str | Path | None = None,
    modular_identity: dict | None = None,
    authorization: dict | None = None,
) -> dict[str, Any]:
    """Train (or resume) one Shared-SAC candidate to an absolute committed target.

    No evaluation panels are executed here. Requires an active BudgetJournal reservation.
    Modular rewards require sealed authorization + verified artifact (narrow path).
    """
    if current_attempt() is None:
        raise RuntimeError("execute_shared_segment requires a journaled simulator reservation")
    if not authorization_sha256 or len(str(authorization_sha256)) < 32:
        raise ValueError("execute_shared_segment requires a non-empty authorization digest binding")
    if not (0 < int(target) <= int(horizon) == int(config.steps)):
        raise ValueError("target/horizon/config.steps disagreement")
    if abs(float(shared_ratio) - 0.5) > 1e-12:
        raise ValueError("shared_ratio must be 0.5 for Mode A shared calibration/smoke")
    if int(recovery_every) < 1:
        raise ValueError("recovery_every must be positive")
    if require_eval:
        raise ValueError("execute_shared_segment does not run evaluation; call validate_checkpoint separately")
    contract = environment_contract(config.environment_profile)
    if bank.identity.env_contract != contract:
        raise ValueError("Shared donor belongs to a different environment")
    recovery_every = int(recovery_every)

    modular_path = Path(modular_artifact) if modular_artifact else None
    if modular_path is not None:
        from cardx.h4.integration import admit_authorized_modular_live, make_modular_event_aware_from_artifact

        if authorization is None:
            raise ValueError("modular execute_shared_segment requires authorization mapping")
        # Re-admit at execution boundary (fail-closed)
        admitted = admit_authorized_modular_live(
            authorization=authorization,
            modular_artifact=modular_path,
            candidate_id=candidate_id,
        )
        if admitted.source_sha256 != reward_spec.source_sha256:
            raise ValueError("modular reward_spec digest mismatch vs authorized admission")
        mod_ident = dict(modular_identity or {})
        if not mod_ident:
            from cardx.h4.integration import verify_sealed_modular_artifact

            _, meta = verify_sealed_modular_artifact(
                modular_path, expected_identity=authorization.get("modular_reward_identity")
            )
            mod_ident = dict(meta["identity"])
        identity = build_modular_identity(config, mod_ident, scenario)
        reward = make_modular_event_aware_from_artifact(
            modular_path,
            reward_id=str(mod_ident.get("reward_id") or reward_id),
            expected_identity=mod_ident,
        )
    else:
        identity = build_identity(config, reward_id, scenario)
        reward = make_event_aware_reward(reward_id)
        mod_ident = None

    _ensure_run_metadata(
        candidate_root,
        config=config,
        identity=identity,
        reward_id=reward_id,
        scenario=scenario,
        shared_ratio=shared_ratio,
        authorization_sha256=authorization_sha256,
        attempt_id=attempt_id,
        candidate_id=candidate_id,
        execution_id=execution_id,
        modular_identity=mod_ident,
        modular_artifact=str(modular_path) if modular_path else None,
    )

    fingerprints: dict[str, Any] = {}
    shared_diag: list[dict] = []
    fingerprint_steps = set(fingerprint_steps or set()) | {int(target)}

    def observe(environment, observation):
        return None

    env = PilotEnvironment(
        "train",
        config.seed,
        reward,
        reset_observer=observe,
        scenario_seed=int(scenario["train_env_seed"]),
        environment_profile=config.environment_profile,
    )
    env.env.sim.case_counter["train"] = int(scenario.get("train_start_case", 0))
    env._clean_tracker = EpisodeCleanSuccessTracker()
    attempt = current_attempt()
    recon_before = int(attempt.committed["reconstruction"])
    t0 = perf_counter()
    try:
        if resume:
            recover_checkpoint_publication(candidate_root, identity)
            directory, cursor = checkpoint_link(candidate_root)
            verify_shared_checkpoint(directory, identity=identity)
            step = index_checkpoint(candidate_root, identity)
            if step > target:
                raise ValueError(f"checkpoint step {step} already beyond target {target}")
            if step == target:
                # Already at boundary — still emit fingerprint from restored model.
                model = restore_shared_checkpoint(
                    directory, env, identity, bank=bank, reward_spec=reward_spec,
                )
                attempt.guard()
                fp = detailed_state_fingerprint(model, env)
                fingerprints[str(step)] = fp
                write_json(candidate_root / f"state_fingerprint_{step:012d}.json", fp)
                return {
                    "candidate_id": candidate_id,
                    "step": step,
                    "target": target,
                    "horizon": horizon,
                    "fingerprints": fingerprints,
                    "shared_diag": shared_diag,
                    "wall_seconds": perf_counter() - t0,
                    "already_complete": True,
                    "updates": int(model._n_updates),
                    "init_fingerprint": read_json(candidate_root / "init_fingerprint.json")
                    if (candidate_root / "init_fingerprint.json").is_file() else None,
                    "reconstruction_delta": max(0, int(attempt.committed["reconstruction"]) - recon_before),
                }
            model = restore_shared_checkpoint(
                directory, env, identity, bank=bank, reward_spec=reward_spec,
            )
            recon_delta = attempt.used["reconstruction"] - attempt.committed["reconstruction"]
            if recon_delta > 0:
                attempt.mark_committed(reconstruction=recon_delta)
        else:
            if (candidate_root / "checkpoint_link.json").is_file():
                raise ValueError("Fresh segment requested but checkpoint_link exists")
            directory, cursor, step = None, None, 0
            model = make_sac(env, config)
            model.set_random_seed(int(scenario["learner_seed"]))
            init_fp = fingerprint(model.get_parameters())
            write_json(candidate_root / "init_fingerprint.json", {
                "parameters": init_fp,
                "network_seed": config.seed,
                "learner_seed": int(scenario["learner_seed"]),
                "train_env_seed": int(scenario["train_env_seed"]),
                "candidate_id": candidate_id,
                "execution_id": execution_id,
            })
            cache = RelabelCache(reward_spec)
            attach_shared_replay(
                model,
                shared_ratio=shared_ratio,
                bank=bank,
                relabel_cache=cache,
                sampler_seed=int(scenario["learner_seed"]),
                env_contract=contract,
                consumer_replicate_id=f"h2-smoke-{candidate_id}",
                allowed_replicate_ids=[bank.identity.replicate_id, f"h2-smoke-{candidate_id}"],
                scientific=True,
            )

        attempt.guard()
        with open_recorder(
            candidate_root / "transitions",
            identity,
            shard_size=config.shard_size,
            resume_cursor=cursor,
        ) as recorder:
            observer = TrainingObserver(recorder)
            if step:
                observer.reset(env, env.previous_obs)

            def reset(environment, observation):
                observe(environment, observation)
                observer.reset(environment, observation)

            env.reset_observer, env.step_observer = reset, observer.step

            def after_update(m):
                meta = dict(getattr(m.replay_buffer, "last_batch_meta", {}) or {})
                if int(m.num_timesteps) % recovery_every == 0 or int(m.num_timesteps) in fingerprint_steps:
                    shared_diag.append({
                        "step": int(m.num_timesteps),
                        "updates": int(m._n_updates),
                        "n_own": meta.get("n_own"),
                        "n_shared": meta.get("n_shared"),
                        "actual_shared_ratio": meta.get("actual_shared_ratio"),
                        "gradient_batches_with_shared": int(
                            getattr(m.replay_buffer, "gradient_batches_with_shared", 0)
                        ),
                        "online_pos": int(m.replay_buffer.pos),
                        "shared_transition_ids": meta.get("shared_transition_ids"),
                    })

            while step < target:
                boundary = min(target, (step // recovery_every + 1) * recovery_every)
                advance(model, boundary, horizon=horizon, after_update=after_update)
                publication_started = perf_counter()
                try:
                    publish_checkpoint(model, candidate_root, identity, recorder)
                finally:
                    if config.environment_profile == H15:
                        attempt.checkpoint_seconds += perf_counter() - publication_started
                attempt.mark_committed(train_probe=boundary - step)
                recon_delta = attempt.used["reconstruction"] - attempt.committed["reconstruction"]
                if recon_delta > 0:
                    attempt.mark_committed(reconstruction=recon_delta)
                step = index_checkpoint(candidate_root, identity)
                if step in fingerprint_steps:
                    fp = detailed_state_fingerprint(model, env)
                    fingerprints[str(step)] = fp
                    write_json(candidate_root / f"state_fingerprint_{step:012d}.json", fp)
                # Integrated Thin-3 evaluates its scheduled frontiers. Scout's
                # 50k retention rule assumes a different evaluation protocol.
                if (authorization or {}).get("execution_mode") != "LIVE_SCIENTIFIC_PILOT":
                    prune_recovery(candidate_root, identity)

        diag_path = candidate_root / "shared_sampling_diagnostics.json"
        prior = read_json(diag_path) if diag_path.is_file() else []
        write_json(diag_path, list(prior) + shared_diag)
        return {
            "candidate_id": candidate_id,
            "step": step,
            "target": target,
            "horizon": horizon,
            "fingerprints": fingerprints,
            "shared_diag": shared_diag,
            "wall_seconds": perf_counter() - t0,
            "already_complete": False,
            "updates": int(model._n_updates),
            "init_fingerprint": read_json(candidate_root / "init_fingerprint.json"),
            "gradient_batches_with_shared": int(
                getattr(model.replay_buffer, "gradient_batches_with_shared", 0)
            ),
            "reconstruction_delta": max(0, int(attempt.committed["reconstruction"]) - recon_before),
        }
    finally:
        env.close()


def compare_fingerprints(reference: dict, switched: dict) -> dict[str, Any]:
    """Exact equality report; first divergence wins."""
    keys = [
        "parameters", "actor", "critic", "critic_target",
        "actor_optimizer", "critic_optimizer", "log_ent_coef", "ent_coef_optimizer",
        "learning_starts", "num_timesteps", "n_updates",
        "own_replay", "replay_pos", "replay_full",
        "learner_rng", "simulator", "last_obs", "space_rng",
    ]
    comparisons = {}
    first = None
    for key in keys:
        left, right = reference.get(key), switched.get(key)
        equal = left == right
        comparisons[key] = {"equal": equal, "reference": left, "switched": right}
        if not equal and first is None:
            first = {"component": key, "reference": left, "switched": right}

    # Shared adapter deep compare (exclude volatile last_batch_meta sample ids order only if both None)
    ra = reference.get("shared_adapter") or {}
    sa = switched.get("shared_adapter") or {}
    for key in ("shared_ratio", "bank_content_digest", "gradient_batches_with_shared"):
        equal = ra.get(key) == sa.get(key)
        comparisons[f"shared.{key}"] = {"equal": equal, "reference": ra.get(key), "switched": sa.get(key)}
        if not equal and first is None:
            first = {"component": f"shared.{key}", "reference": ra.get(key), "switched": sa.get(key)}
    for key in ("reward", "sampler"):
        equal = ra.get(key) == sa.get(key)
        comparisons[f"shared.{key}"] = {"equal": equal}
        if not equal and first is None:
            first = {"component": f"shared.{key}", "reference": ra.get(key), "switched": sa.get(key)}

    # schedule_horizon may differ by last segment length bookkeeping; disclose explicitly
    sh_equal = reference.get("schedule_horizon") == switched.get("schedule_horizon")
    comparisons["schedule_horizon"] = {
        "equal": sh_equal,
        "reference": reference.get("schedule_horizon"),
        "switched": switched.get("schedule_horizon"),
        "note": "SB3 _total_timesteps from last advance call; compared but disclosed if mismatched",
    }
    exact = first is None and sh_equal
    return {
        "exact_equivalence": exact,
        "first_divergence": first,
        "comparisons": comparisons,
        "schedule_horizon_matched": sh_equal,
    }
