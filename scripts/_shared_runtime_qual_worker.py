"""Subprocess worker for Shared SAC runtime qualification (production checkpoint path)."""
from __future__ import annotations

import gc
import json
import sys
import traceback
from pathlib import Path
from time import perf_counter, process_time

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cardx.checkpoint import (  # noqa: E402
    PilotEnvironment,
    advance,
    fingerprint,
    replay_fingerprint,
    rng_state,
    simulator_fingerprint,
)
from cardx.config import Config  # noqa: E402
from cardx.event_reward import (  # noqa: E402
    CANDIDATE_B_REWARD_ID,
    EpisodeCleanSuccessTracker,
    REWARD_ABI,
    make_event_aware_reward,
)
from cardx.experience.bank import ExperienceBank  # noqa: E402
from cardx.experience.checkpoint_ext import (  # noqa: E402
    restore_shared_checkpoint,
    verify_shared_checkpoint,
)
from cardx.experience.relabel import RelabelCache, event_aware_candidate_b_spec  # noqa: E402
from cardx.experience.sb3_adapter import SharedReplayBuffer, attach_shared_replay  # noqa: E402
from cardx.instrumentation import process_tree_rss_bytes  # noqa: E402
from cardx.learner import make_sac  # noqa: E402
from cardx.recording import TrainingObserver, checkpoint_link, publish_checkpoint  # noqa: E402
from cardx.resources import BudgetExceeded, BudgetJournal, memory_bytes  # noqa: E402
from cardx.run import _reward_and_identity, deterministic_cpu  # noqa: E402
from cardx.transitions import EMPTY, iter_shards, open_recorder, read_json, write_json  # noqa: E402

ENV = "crowdnav-h10-obs116-act2"
DONOR_ARCH = ROOT / "runs/rq2/scout/attempt-fresh-postfrq/transitions"
RQ2_RUN = ROOT / "runs/rq2/scout/attempt-fresh-postfrq/run.json"
NETWORK_SEED = 51001
LEARNER_SEED = 51002
ENV_SEED = 5_100_000
HORIZON = 128
MID = 112
SHARED_RATIO = 0.5
BATCH = 256
LIMITS = {"train_probe": 256, "development": 0, "reconstruction": 200}
EXPECTED_DONOR_DIGEST = "9415567aa567de7e9eca6c80d3aa019a388d130b9be38fd9777a7a7fd1bae32f"
EXPECTED_B_SHA = "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3"


def scientific_snapshot(model, env) -> dict:
    buf = model.replay_buffer
    meta = dict(getattr(buf, "last_batch_meta", {}) or {})
    opt = {
        "actor_optimizer": model.actor.optimizer.state_dict(),
        "critic_optimizer": model.critic.optimizer.state_dict(),
        "ent_coef_optimizer": (
            None if model.ent_coef_optimizer is None else model.ent_coef_optimizer.state_dict()
        ),
    }
    params = model.get_parameters()
    actor_params = {k: v for k, v in params.items() if "actor" in k.lower() or "policy" in k.lower()}
    critic_params = {k: v for k, v in params.items() if "critic" in k.lower()}
    shared = isinstance(buf, SharedReplayBuffer)
    return {
        "num_timesteps": int(model.num_timesteps),
        "n_updates": int(model._n_updates),
        "parameters": fingerprint(params),
        "actor_parameters": fingerprint(actor_params),
        "critic_parameters": fingerprint(critic_params),
        "log_ent_coef": fingerprint(model.log_ent_coef),
        "optimizers": fingerprint(opt),
        "replay": replay_fingerprint(buf),
        "replay_pos": int(buf.pos),
        "replay_full": bool(buf.full),
        "replay_timeouts_sha": fingerprint(buf.timeouts[: buf.pos if not buf.full else buf.buffer_size]),
        "replay_dones_sha": fingerprint(buf.dones[: buf.pos if not buf.full else buf.buffer_size]),
        "rng": fingerprint(rng_state()),
        "last_obs": fingerprint(model._last_obs),
        "simulator": simulator_fingerprint(env),
        "scenario_rng": fingerprint(env._scenario_rng) if getattr(env, "_scenario_rng", None) is not None else None,
        "space_rng": fingerprint(model.action_space.np_random.bit_generator.state),
        "prefix_len": len(env.prefix),
        "start_case": env.start_case,
        "scenario_seed": env.scenario_seed,
        "bank_content_digest": None if not shared else buf._bank_content_digest,
        "reward_sha256": None if not (shared and buf.relabel_cache) else buf.relabel_cache.reward_sha256,
        "shared_ratio": None if not shared else float(buf.shared_ratio),
        "sampler_state_sha": None if not shared else fingerprint(buf.sampler.state_dict()),
        "gradient_batches_with_shared": None if not shared else int(buf.gradient_batches_with_shared),
        "last_batch_n_own": meta.get("n_own"),
        "last_batch_n_shared": meta.get("n_shared"),
        "last_shared_transition_ids": meta.get("shared_transition_ids"),
        "last_own_indices": meta.get("own_indices"),
        "last_shared_indices": meta.get("shared_indices"),
        "env_contract": None if not shared else buf.env_contract,
        "consumer_replicate_id": None if not shared else buf.consumer_replicate_id,
        "allowed_replicate_ids": None if not shared else list(buf.allowed_replicate_ids or []),
    }


def archive_digest(root: Path) -> dict:
    rewards, terms, truncs, steps = [], [], [], []
    for _, batch in iter_shards(root / "transitions"):
        rewards.append(np.asarray(batch["sac_reward"], dtype=np.float32))
        terms.append(np.asarray(batch["terminated"]))
        truncs.append(np.asarray(batch["truncated"]))
        steps.append(np.asarray(batch["training_step"], dtype=np.int64))
    if not rewards:
        return {"n": 0}
    r = np.concatenate(rewards)
    payload = (
        r.tobytes()
        + np.concatenate(terms).astype(np.uint8).tobytes()
        + np.concatenate(truncs).astype(np.uint8).tobytes()
        + np.concatenate(steps).tobytes()
    )
    from hashlib import sha256

    return {
        "n": int(r.size),
        "sac_reward_sha256": sha256(r.tobytes()).hexdigest(),
        "transitions_sha256": sha256(payload).hexdigest(),
        "sac_reward_sum": float(r.sum()),
    }


def load_bank():
    run = json.loads(RQ2_RUN.read_text(encoding="utf-8"))
    t0 = perf_counter()
    bank = ExperienceBank.from_transition_archive(
        DONOR_ARCH,
        bank_id="rq2-reward-a-donor-v0",
        replicate_id="rq2-fresh-outer",
        capacity=300_000,
        env_contract=ENV,
        partition="training",
        experiment_id="rq2-fresh-postfrq",
        scenario_reservation=dict(run.get("scenario_contract") or {}),
        ingestion_policy="complete",
        expected_source_identity=dict(run["identity"]),
    )
    build_s = perf_counter() - t0
    if bank.identity.content_digest != EXPECTED_DONOR_DIGEST:
        raise ValueError(
            f"Donor content_digest mismatch: {bank.identity.content_digest} != {EXPECTED_DONOR_DIGEST}"
        )
    spec = event_aware_candidate_b_spec()
    if spec.source_sha256 != EXPECTED_B_SHA:
        raise ValueError(f"Reward B sha mismatch: {spec.source_sha256}")
    return bank, spec, build_s


def make_config():
    return Config(
        seed=NETWORK_SEED,
        steps=HORIZON,
        checkpoint_every=MID,
        shard_size=128,
        threads=1,
        validation_seed=4_000_000,
        validation_episodes=20,
        validation_start_case=0,
        sac_profile="legacy",
    )


def make_identity(config):
    reward = make_event_aware_reward(CANDIDATE_B_REWARD_ID)
    scenario = {
        "outer_replicate_id": "h1-runtime-qual-outer",
        "member_id": "h1-runtime-qual-outer",
        "development_panel_id": "unused-dev",
        "network_seed": NETWORK_SEED,
        "learner_seed": LEARNER_SEED,
        "registry_sha256": "engineering-runtime-qual-no-panel",
    }
    with deterministic_cpu(1):
        _, identity, _, meta = _reward_and_identity(
            config,
            None,
            reward_mode=REWARD_ABI,
            reward_id=CANDIDATE_B_REWARD_ID,
            scenario_contract=scenario,
        )
    return identity, meta, reward


def attach(model, bank, cache):
    return attach_shared_replay(
        model,
        shared_ratio=SHARED_RATIO,
        bank=bank,
        relabel_cache=cache,
        sampler_seed=LEARNER_SEED,
        env_contract=ENV,
        consumer_replicate_id="h1-runtime-qual",
        allowed_replicate_ids=[bank.identity.replicate_id, "h1-runtime-qual"],
        scientific=True,
    )


def resource_probe():
    available, working, peak = memory_bytes()
    tree = process_tree_rss_bytes()
    return {
        "available_ram_bytes": available,
        "working_set_bytes": working,
        "peak_working_set_bytes": peak,
        "process_tree_rss_bytes": tree,
    }


class AuthorizedRuntimeGuard:
    """Enforce authorized RSS ceilings; available-RAM is a launch gate (checked once).

    Default Attempt.guard treats available<2GiB as a continuous stop. After the legacy
    1e6 replay buffer is resident (~2GiB WS), free RAM can dip below 2GiB while RSS
    remains well under the authorized 8GiB hard stop — that is not a budget breach.
    """

    RSS_WARN = 6 * (1 << 30)
    RSS_HARD = 8 * (1 << 30)
    MIN_AVAILABLE_AT_LAUNCH = 2 * (1 << 30)

    def __init__(self):
        available, working, _ = memory_bytes()
        if available is not None and available < self.MIN_AVAILABLE_AT_LAUNCH:
            raise BudgetExceeded(
                f"Launch available RAM below 2 GiB: {available}"
            )
        if working is not None and working >= self.RSS_HARD:
            raise BudgetExceeded(f"Launch working set at hard RSS stop: {working}")
        self.warnings = []
        self._launch_available = available

    def __call__(self):
        available, working, peak = memory_bytes()
        tree = process_tree_rss_bytes()
        rss = max(v for v in (working, peak, tree) if v is not None)
        if rss >= self.RSS_HARD:
            raise BudgetExceeded(f"RSS hard stop ({rss} >= {self.RSS_HARD})")
        if rss >= self.RSS_WARN:
            note = f"RSS warn ({rss})"
            if note not in self.warnings:
                self.warnings.append(note)

    def receipt(self):
        return {
            "launch_available_ram_bytes": self._launch_available,
            "rss_warn_bytes": self.RSS_WARN,
            "rss_hard_bytes": self.RSS_HARD,
            "warnings": list(self.warnings),
            "available_checked_at_launch_only": True,
        }


def run_train(run_dir: Path, *, until: int, resume: bool, attempt_id: str, journal: BudgetJournal,
              identity, reward_fn, maxima, bank=None, spec=None, cache=None, bank_loader=None):
    wall0, cpu0 = perf_counter(), process_time()
    probes = []
    scratch = run_dir / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    gc.collect()
    runtime_guard = AuthorizedRuntimeGuard()
    with journal.reserve(
        attempt_id,
        maxima=maxima,
        metadata={"role": attempt_id, "resume": resume},
        scratch=scratch,
        runtime_guard=runtime_guard,
    ) as attempt:
        if bank_loader is not None:
            bank, spec, cache = bank_loader()
        if bank is None or spec is None or cache is None:
            raise ValueError("Donor bank/spec/cache required inside reserved attempt")
        if not resume:
            run_dir.mkdir(parents=True, exist_ok=True)
        write_json(run_dir / "run.json", {
            "configuration": {
                "seed": NETWORK_SEED, "steps": HORIZON, "checkpoint_every": MID,
                "shard_size": 128, "threads": 1, "sac_profile": "legacy",
            },
            "identity": identity,
            "reward_id": CANDIDATE_B_REWARD_ID,
            "reward_abi": REWARD_ABI,
            "shared_ratio": SHARED_RATIO,
            "batch_size": BATCH,
            "mid_boundary": MID,
            "horizon": HORIZON,
            "env_seed": ENV_SEED,
            "learner_seed": LEARNER_SEED,
            "donor_bank_digest": bank.identity.content_digest,
        })
        env = PilotEnvironment(
            "train", NETWORK_SEED, reward_fn, scenario_seed=ENV_SEED,
        )
        env._clean_tracker = EpisodeCleanSuccessTracker()
        try:
            if resume:
                from cardx.recording import recover_checkpoint_publication
                recover_checkpoint_publication(run_dir, identity)
                directory, cursor = checkpoint_link(run_dir)
                verify_shared_checkpoint(directory, identity=identity)
                model = restore_shared_checkpoint(
                    directory, env, identity, bank=bank, reward_spec=spec,
                )
                cache = model.replay_buffer.relabel_cache
            else:
                directory, cursor = None, None
                config = make_config()
                model = make_sac(env, config)
                model.set_random_seed(LEARNER_SEED)
                assert int(model.batch_size) == BATCH, model.batch_size
                attach(model, bank, cache)

            start = int(model.num_timesteps)
            with open_recorder(
                run_dir / "transitions", identity, shard_size=128,
                resume_cursor=cursor if resume else (
                    EMPTY if (run_dir / "transitions" / "manifest.json").is_file() else None
                ),
            ) as recorder:
                observer = TrainingObserver(recorder)

                def reset(environment, observation):
                    observer.reset(environment, observation)

                env.reset_observer, env.step_observer = reset, observer.step
                if start:
                    observer.reset(env, env.previous_obs)

                shared_before = int(model.replay_buffer.gradient_batches_with_shared)

                def after_update(m):
                    probes.append({
                        "step": int(m.num_timesteps),
                        "updates": int(m._n_updates),
                        "meta": dict(getattr(m.replay_buffer, "last_batch_meta", {}) or {}),
                        "resources": resource_probe(),
                    })

                advance(model, until, horizon=HORIZON, after_update=after_update)
                publish_checkpoint(model, run_dir, identity, recorder)
                train_delta = max(0, until - start)
                if train_delta:
                    attempt.mark_committed(train_probe=train_delta)
                recon_delta = attempt.used["reconstruction"] - attempt.committed["reconstruction"]
                if recon_delta > 0:
                    attempt.mark_committed(reconstruction=recon_delta)
                shared_after = int(model.replay_buffer.gradient_batches_with_shared)
                snap = scientific_snapshot(model, env)
                write_json(run_dir / "final_snapshot.json", snap)
                write_json(run_dir / "archive_digest.json", archive_digest(run_dir))
                write_json(run_dir / "update_probes.json", probes)
                last_meta = dict(getattr(model.replay_buffer, "last_batch_meta", {}) or {})
                write_json(run_dir / "shared_gradient_receipt.json", {
                    "shared_batches_before": shared_before,
                    "shared_batches_after": shared_after,
                    "shared_batches_delta": shared_after - shared_before,
                    "last_batch_meta": last_meta,
                    "batch_size": BATCH,
                    "expected_n_own": BATCH // 2,
                    "expected_n_shared": BATCH // 2,
                    "mix_ok": (
                        last_meta.get("n_own") == BATCH // 2
                        and last_meta.get("n_shared") == BATCH // 2
                    ),
                })
                link_path, link_cursor = checkpoint_link(run_dir)
                meta = verify_shared_checkpoint(link_path, identity=identity)
                write_json(run_dir / "shared_checkpoint_meta.json", {
                    **meta,
                    "checkpoint_dir": link_path.as_posix(),
                    "cursor": link_cursor,
                })
        finally:
            env.close()
        used = dict(attempt.used)
        committed = dict(attempt.committed)
        updates_completed = int(attempt.update_iterations_completed)
    return {
        "attempt_id": attempt_id,
        "until": until,
        "resume": resume,
        "wall_seconds": perf_counter() - wall0,
        "cpu_seconds": process_time() - cpu0,
        "used": used,
        "committed": committed,
        "updates_completed": updates_completed,
        "resources_end": resource_probe(),
        "snapshot_path": (run_dir / "final_snapshot.json").as_posix(),
        "pid": int(__import__("os").getpid()),
    }


def _measure_donor(out: Path):
    bank, spec, build_s = load_bank()
    measure_cache = RelabelCache(spec)
    t_full0 = perf_counter()
    vals = measure_cache.label_batch(bank, np.arange(len(bank), dtype=np.int64))
    relabel_s = perf_counter() - t_full0
    write_json(out / "donor_bank_receipt.json", {
        "count": len(bank),
        "content_digest": bank.identity.content_digest,
        "donor_archive_sha256": bank.identity.donor_archive_sha256,
        "build_seconds": build_s,
        "full_b_relabel_seconds": relabel_s,
        "b_finite": bool(np.all(np.isfinite(vals))),
        "reward_sha256": spec.source_sha256,
        "reward_id": CANDIDATE_B_REWARD_ID,
        "immutable": True,
        "partition": bank.identity.partition,
        "training_cache_policy": "on_demand_during_shared_sample_not_prefilled",
        "expected_content_digest_matched": bank.identity.content_digest == EXPECTED_DONOR_DIGEST,
    })
    del measure_cache, vals, bank
    gc.collect()
    return spec


def role_s1(out: Path, budget: Path):
    _measure_donor(out)
    config = make_config()
    identity, _meta, reward_fn = make_identity(config)
    write_json(out / "identity.json", identity)
    journal = BudgetJournal(budget, LIMITS, create=True)
    run_dir = out / "s1_continuous"

    def bank_loader():
        bank, spec, _ = load_bank()
        return bank, spec, RelabelCache(spec)

    receipt = run_train(
        run_dir, until=HORIZON, resume=False, attempt_id="s1-continuous-0001",
        journal=journal, identity=identity, reward_fn=reward_fn, bank_loader=bank_loader,
        maxima={"train_probe": 128, "development": 0, "reconstruction": 8},
    )
    write_json(out / "s1_receipt.json", receipt)
    write_json(out / "budget_snapshot_after_s1.json", journal.snapshot())


def role_s2_publish(out: Path, budget: Path):
    identity = read_json(out / "identity.json")
    reward_fn = make_event_aware_reward(CANDIDATE_B_REWARD_ID)
    journal = BudgetJournal(budget, LIMITS, create=False)
    run_dir = out / "s2_interrupted"
    build_holder = {}

    def bank_loader():
        bank, spec, build_s = load_bank()
        build_holder["build_seconds"] = build_s
        return bank, spec, RelabelCache(spec)

    receipt = run_train(
        run_dir, until=MID, resume=False, attempt_id="s2-publish-0001",
        journal=journal, identity=identity, reward_fn=reward_fn, bank_loader=bank_loader,
        maxima={"train_probe": 112, "development": 0, "reconstruction": 8},
    )
    write_json(out / "s2_publish_receipt.json", {
        **receipt, "bank_build_seconds": build_holder.get("build_seconds"),
    })
    write_json(out / "budget_snapshot_after_s2_publish.json", journal.snapshot())


def role_s2_continue(out: Path, budget: Path, *, attempt_id: str = "s2-continue-0001"):
    identity = read_json(out / "identity.json")
    reward_fn = make_event_aware_reward(CANDIDATE_B_REWARD_ID)
    journal = BudgetJournal(budget, LIMITS, create=False)
    run_dir = out / "s2_interrupted"

    def bank_loader():
        bank, spec, _ = load_bank()
        return bank, spec, RelabelCache(spec)

    receipt = run_train(
        run_dir, until=HORIZON, resume=True, attempt_id=attempt_id,
        journal=journal, identity=identity, reward_fn=reward_fn, bank_loader=bank_loader,
        maxima={"train_probe": 16, "development": 0, "reconstruction": 160},
    )
    write_json(out / "s2_continue_receipt.json", receipt)
    write_json(out / "budget_snapshot_after_s2_continue.json", journal.snapshot())


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    role, out_s, budget_s = argv[0], argv[1], argv[2]
    attempt_id = argv[3] if len(argv) > 3 else None
    out = Path(out_s)
    budget = Path(budget_s)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    try:
        if role == "s1":
            role_s1(out, budget)
        elif role == "s2_publish":
            role_s2_publish(out, budget)
        elif role == "s2_continue":
            role_s2_continue(out, budget, attempt_id=attempt_id or "s2-continue-0001")
        else:
            raise SystemExit(f"unknown role {role}")
        print(json.dumps({"role": role, "status": "ok"}))
    except Exception as exc:
        write_json(out / f"{role}_FAILURE.json", {
            "role": role,
            "error": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(),
        })
        print(json.dumps({"role": role, "status": "fail", "error": str(exc)}), file=sys.stderr)
        raise


if __name__ == "__main__":
    main()
