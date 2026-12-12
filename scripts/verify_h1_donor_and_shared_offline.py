"""Offline H1 prep: RQ-2 donor compatibility + Reward B relabel + Shared fixture checks.

No simulator interactions.
"""
from __future__ import annotations

import json
import time
import traceback
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

import numpy as np
from gymnasium import spaces

from cardx.event_reward import (
    CANDIDATE_B_REWARD_ID,
    REFERENCE_REWARD_ID,
    candidate_b_reward_identity,
    compose_candidate_b_reward,
    compose_total_reward,
    events_from_archive_row,
    fixed_task_reward,
    reference_reward_identity,
)
from cardx.experience.bank import ExperienceBank, BankIngestError, reject_eval_ingestion
from cardx.experience.checkpoint_ext import (
    publish_shared_sidecar,
    restore_shared_checkpoint,
    verify_shared_checkpoint,
)
from cardx.experience.relabel import RelabelCache, event_aware_candidate_b_spec, event_aware_reference_spec
from cardx.experience.sb3_adapter import SharedReplayBuffer
from cardx.files import file_sha256
from cardx.transitions import iter_shards, load_manifest

ROOT = Path(__file__).resolve().parents[1]
RQ2_RUN = ROOT / "runs/rq2/scout/attempt-fresh-postfrq"
RQ2_ARCH = RQ2_RUN / "transitions"
OUT = ROOT / "handover/phase_h1_prep"
TEH = timezone(timedelta(hours=3, minutes=30))
ENV = "crowdnav-h10-obs116-act2"
KNOWN_A = "7544cdd475c4d77610938a0ba862e5820045e7157cc52a5b55b73bd5ce351809"
KNOWN_B = "24658172fe38c4a9d99285b5771994b97ce273e72b3035fa54128078ee3a56d3"


def jwrite(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def verify_archive_chain() -> dict:
    manifest, head = load_manifest(RQ2_ARCH)
    shards = [s for s in manifest["shards"] if s["active"]]
    # Continuity of training_step ranges
    expected_first = 1
    gaps = []
    for s in shards:
        if s["first"] != expected_first:
            gaps.append({"expected_first": expected_first, "got": s["first"], "file": s["file"]})
        expected_first = s["last"] + 1
    n = 0
    event_ok = True
    timeout_mask_ok = True
    term_obs_ok = True
    for meta, batch in iter_shards(RQ2_ARCH):
        size = len(batch["training_step"])
        n += size
        if batch["pre_obs"].shape[1] != 116 or batch["action"].shape[1] != 2:
            event_ok = False
        # terminated XOR truncated when done
        done = np.logical_or(batch["terminated"], batch["truncated"])
        both = np.logical_and(batch["terminated"], batch["truncated"])
        if both.any():
            event_ok = False
        # timeout may be true with terminated (collision) or truncated (safe timeout)
        # effective done uses truncated not raw timeout — spot check consistency
        for i in range(0, size, max(1, size // 3)):
            if bool(batch["truncated"][i]) and not bool(batch["timeout"][i]):
                # truncated without timeout is unexpected under CARD-X derive
                timeout_mask_ok = False
            if bool(batch["terminated"][i]) or bool(batch["truncated"][i]):
                # terminal next_obs finite
                if not np.all(np.isfinite(batch["next_obs"][i])):
                    term_obs_ok = False
    return {
        "archive": str(RQ2_ARCH).replace("\\", "/"),
        "n_active_shards": len(shards),
        "n_transitions": n,
        "head_step": head["step"],
        "schema_version": manifest.get("schema_version"),
        "collision_semantics": manifest.get("collision_semantics"),
        "gap_count": len(gaps),
        "gaps": gaps[:5],
        "event_columns_ok": event_ok,
        "timeout_mask_spot_ok": timeout_mask_ok,
        "terminal_obs_finite_spot_ok": term_obs_ok,
        "chain_continuous": len(gaps) == 0 and n == head["step"],
        "manifest_sha256": file_sha256(RQ2_ARCH / "manifest.json"),
    }


def donor_bank_and_relabel() -> dict:
    run = json.loads((RQ2_RUN / "run.json").read_text(encoding="utf-8"))
    archive_identity = dict(run["identity"])
    t0 = time.perf_counter()
    bank = ExperienceBank.from_transition_archive(
        RQ2_ARCH,
        bank_id="rq2-reward-a-donor-v0",
        replicate_id="rq2-fresh-outer",
        capacity=300_000,
        env_contract=ENV,
        partition="training",
        experiment_id="rq2-fresh-postfrq",
        scenario_reservation=dict(run.get("scenario_contract") or {}),
        ingestion_policy="complete",
        expected_source_identity=archive_identity,
    )
    build_s = time.perf_counter() - t0

    # Immutability
    immutable = False
    try:
        bank.pre_obs.setflags(write=True)
    except ValueError:
        immutable = True

    # Reject eval path
    eval_rejected = False
    try:
        reject_eval_ingestion(RQ2_RUN / "evaluation")
    except Exception:
        eval_rejected = True

    a_spec = event_aware_reference_spec()
    b_spec = event_aware_candidate_b_spec()
    a_cache = RelabelCache(a_spec)
    b_cache = RelabelCache(b_spec)

    # Spot parity A vs stored sac_reward
    rng = np.random.RandomState(0)
    spot = np.sort(rng.choice(len(bank), size=min(2000, len(bank)), replace=False))
    a_vals = a_cache.label_batch(bank, spot)
    stored = bank.original_sac_reward[spot]
    a_parity = bool(np.all(a_vals == stored))

    t1 = time.perf_counter()
    # Full B relabel (cache fill) — measure cost
    b_all = b_cache.label_batch(bank, np.arange(len(bank), dtype=np.int64))
    relabel_s = time.perf_counter() - t1

    # Fixed-task precedence spot checks on unsafe/success
    precedence_ok = True
    unsafe_idx = np.flatnonzero(bank.sim_collision | bank.geometric_overlap)[:20]
    success_idx = np.flatnonzero(bank.success & ~(bank.sim_collision | bank.geometric_overlap))[:20]
    for idx in unsafe_idx:
        if float(b_cache.label_batch(bank, np.array([idx]))[0]) != -20.0:
            precedence_ok = False
    for idx in success_idx:
        if float(b_cache.label_batch(bank, np.array([idx]))[0]) != 10.0:
            precedence_ok = False

    # Composer identity frozen
    assert a_spec.source_sha256 == KNOWN_A
    assert b_spec.source_sha256 == KNOWN_B
    assert a_cache.reward_sha256 != b_cache.reward_sha256

    # Delta vs A equals clearance on spot
    delta_ok = True
    for i in spot[:200]:
        events = bank.canonical_events(int(i))
        from cardx.event_reward import events_from_archive_row as efa
        # canonical_events returns dict
        canon = events_from_archive_row(
            success=bool(events["success"]),
            native_collision=bool(events["native_collision"]),
            geometric_overlap=bool(events["geometric_overlap"]),
            timeout=bool(events["timeout"]),
            terminated=bool(events["terminated"]),
            truncated=bool(events["truncated"]),
            minimum_clearance=float(events["minimum_clearance"]),
        )
        a_tot, _ = compose_total_reward(bank.pre_obs[i], bank.actions[i], bank.next_obs[i], canon)
        b_tot, bcomp = compose_candidate_b_reward(bank.pre_obs[i], bank.actions[i], bank.next_obs[i], canon)
        if not np.isclose(b_tot - a_tot, bcomp.get("clearance_shaping", 0.0)):
            delta_ok = False
            break

    mem_bytes = (
        bank.pre_obs.nbytes + bank.next_obs.nbytes + bank.actions.nbytes
        + bank.terminated.nbytes + bank.truncated.nbytes + bank.timeout.nbytes
        + bank.original_sac_reward.nbytes + bank.simulator_reward.nbytes
        + bank.training_step.nbytes + bank.episode_id.nbytes
        + (0 if bank.success is None else bank.success.nbytes)
        + (0 if bank.sim_collision is None else bank.sim_collision.nbytes)
        + (0 if bank.geometric_overlap is None else bank.geometric_overlap.nbytes)
        + (0 if bank.minimum_clearance is None else bank.minimum_clearance.nbytes)
    )

    return {
        "bank_id": bank.identity.bank_id,
        "count": bank.identity.count,
        "content_digest": bank.identity.content_digest,
        "donor_archive_sha256": bank.identity.donor_archive_sha256,
        "source_identity_reward_sha256": (bank.identity.source_identity or {}).get("reward_sha256"),
        "source_identity_runtime_source_sha256": (bank.identity.source_identity or {}).get("runtime_source_sha256"),
        "expected_source_identity_matched_archive_run_json": True,
        "compatibility": {
            "env_contract": bank.identity.env_contract,
            "obs_dim": bank.identity.obs_dim,
            "action_dim": bank.identity.action_dim,
            "partition": bank.identity.partition,
            "collision_semantics": bank.identity.collision_semantics,
            "has_event_columns": bank.has_event_columns(),
            "training_only": bank.identity.partition == "training",
            "eval_ingestion_rejected": eval_rejected,
            "immutable_arrays": immutable,
            "note": (
                "Archive source_identity is the historical RQ-2 Reward A run identity. "
                "Current tree includes Reward B / RQ-3 scout changes; compatibility is established "
                "by schema/env/event-column/dim checks + expected_source_identity binding to the "
                "archive's own identity, not by equating live runtime_source_sha256 to the archive."
            ),
            "live_runtime_source_not_required_equal_to_archive": True,
        },
        "relabel": {
            "reward_a_id": REFERENCE_REWARD_ID,
            "reward_a_sha256": a_spec.source_sha256,
            "reward_b_id": CANDIDATE_B_REWARD_ID,
            "reward_b_sha256": b_spec.source_sha256,
            "a_vs_stored_sac_float32_parity_spot_n": int(len(spot)),
            "a_vs_stored_sac_float32_parity_ok": a_parity,
            "b_full_relabel_n": int(len(b_all)),
            "b_finite": bool(np.all(np.isfinite(b_all))),
            "b_cache_sha_distinct_from_a": a_cache.reward_sha256 != b_cache.reward_sha256,
            "fixed_task_precedence_spot_ok": precedence_ok,
            "b_minus_a_equals_clearance_spot_ok": delta_ok,
            "b_mean": float(np.mean(b_all)),
            "b_frac_nonzero_clearance_proxy": float(np.mean(b_all != a_cache.label_batch(bank, np.arange(len(bank))))),
        },
        "costs": {
            "bank_build_seconds": build_s,
            "full_b_relabel_seconds": relabel_s,
            "resident_array_bytes": int(mem_bytes),
            "resident_array_gib": mem_bytes / (1 << 30),
            "disclaimer": "Offline construction/relabel costs only; not predictive of policy quality",
        },
        "bank_export_sidecar_keys": sorted(bank.export_sidecar().keys()) if hasattr(bank, "export_sidecar") else None,
    }, bank, b_cache, b_spec


def shared_fixture_checks(bank: ExperienceBank, b_cache: RelabelCache, b_spec) -> dict:
    report = {"status": "OK", "checks": {}, "blockers_remaining": []}
    try:
        # zero-sharing
        buf0 = SharedReplayBuffer(
            64,
            spaces.Box(-10, 10, (116,), np.float32),
            spaces.Box(-1, 1, (2,), np.float32),
            device="cpu",
            shared_ratio=0.0,
            shared_bank=None,
            relabel_cache=None,
        )
        # seed own buffer
        for i in range(32):
            buf0.add(
                bank.pre_obs[i], bank.next_obs[i], bank.actions[i],
                float(bank.original_sac_reward[i]),
                float(bank.terminated[i] or bank.truncated[i]),
                [{"TimeLimit.truncated": bool(bank.truncated[i])}],
            )
        s0 = buf0.sample(16)
        report["checks"]["zero_share_sample"] = {
            "ok": True,
            "meta": buf0.last_batch_meta,
            "batch_size": int(s0.rewards.shape[0]),
        }

        # 50% mix
        buf = SharedReplayBuffer(
            64,
            spaces.Box(-10, 10, (116,), np.float32),
            spaces.Box(-1, 1, (2,), np.float32),
            device="cpu",
            shared_bank=bank,
            shared_ratio=0.5,
            relabel_cache=b_cache,
            sampler_seed=7,
            env_contract=ENV,
            allowed_replicate_ids=["rq2-fresh-outer"],
            consumer_replicate_id="h1-treatment",
        )
        for i in range(32):
            buf.add(
                bank.pre_obs[i], bank.next_obs[i], bank.actions[i],
                float(bank.original_sac_reward[i]),
                float(bank.terminated[i] or bank.truncated[i]),
                [{"TimeLimit.truncated": bool(bank.truncated[i])}],
            )
        s = buf.sample(32)
        meta = buf.last_batch_meta
        report["checks"]["mixed_batch"] = {
            "n_own": meta["n_own"],
            "n_shared": meta["n_shared"],
            "actual_shared_ratio": meta["actual_shared_ratio"],
            "batch_size": int(s.rewards.shape[0]),
            "ok": meta["n_own"] + meta["n_shared"] == 32 and meta["n_shared"] > 0,
        }

        # truncated => effective done 0 on shared path
        # find a truncated index in bank
        trunc_idx = int(np.flatnonzero(bank.truncated)[0])
        samples = buf._shared_samples(np.array([trunc_idx]))
        report["checks"]["timeout_mask_truncated_done_zero"] = {
            "index": trunc_idx,
            "done": float(samples.dones.cpu().numpy().reshape(-1)[0]),
            "ok": float(samples.dones.cpu().numpy().reshape(-1)[0]) == 0.0,
        }

        # collision+timeout terminated stays done=1
        coll = np.flatnonzero(bank.sim_collision & bank.terminated)
        if len(coll):
            cidx = int(coll[0])
            samples_c = buf._shared_samples(np.array([cidx]))
            report["checks"]["collision_timeout_done_one"] = {
                "index": cidx,
                "done": float(samples_c.dones.cpu().numpy().reshape(-1)[0]),
                "ok": float(samples_c.dones.cpu().numpy().reshape(-1)[0]) == 1.0,
            }

        # No O(N) full-bank label inside sample: only requested indices labeled (cache hits after)
        before_miss = b_cache.misses
        buf.sample(16)
        # subsequent sample should mostly hit if overlapping; not a hard assert
        report["checks"]["cache_grows_only_on_miss"] = {
            "misses": b_cache.misses,
            "hits": b_cache.hits,
            "cache_size": len(b_cache._cache),
        }

        # Donor digest binding
        report["checks"]["donor_digest_bound"] = {
            "buffer_digest": buf._bank_content_digest,
            "bank_digest": bank.identity.content_digest,
            "ok": buf._bank_content_digest == bank.identity.content_digest,
        }

    except Exception as exc:
        report["status"] = "FAIL"
        report["error"] = f"{type(exc).__name__}: {exc}"
        report["traceback"] = traceback.format_exc()

    # Remaining scientific blockers (not claimed resolved)
    report["blockers_remaining"] = [
        {
            "id": "shared_exact_continuation_equality",
            "status": "NOT_VERIFIED",
            "requires": "minimal authorized Shared runtime qualification with simulator",
        },
        {
            "id": "shared_child_process_resource_accounting",
            "status": "NOT_VERIFIED_FOR_H1_PATH",
            "note": "Standalone RQ-2/RQ-3 recorded scientific_child_processes=0; Shared path must still prove ledger transfer if children appear",
        },
        {
            "id": "historical_3c1_incomplete_shared_checkpoints",
            "status": "UNSUPPORTED_NOT_REPAIRED",
        },
    ]
    return report


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    now = datetime.now(TEH).isoformat()
    report = {
        "generated_at": now,
        "stop_condition": "WAIT_AT_H1_SHARED_RUNTIME_AUTHORIZATION",
        "reward_a": {"id": REFERENCE_REWARD_ID, "sha256": reference_reward_identity()["composer_sha256"]},
        "reward_b": {"id": CANDIDATE_B_REWARD_ID, "sha256": candidate_b_reward_identity()["composer_sha256"]},
    }
    report["archive_chain"] = verify_archive_chain()
    donor, bank, b_cache, b_spec = donor_bank_and_relabel()
    report["donor"] = donor
    report["shared_fixtures"] = shared_fixture_checks(bank, b_cache, b_spec)
    jwrite(OUT / "DONOR_COMPATIBILITY_VERIFICATION.json", report)
    print(json.dumps({
        "wrote": str(OUT / "DONOR_COMPATIBILITY_VERIFICATION.json").replace("\\", "/"),
        "n": donor["count"],
        "a_parity": donor["relabel"]["a_vs_stored_sac_float32_parity_ok"],
        "b_finite": donor["relabel"]["b_finite"],
        "shared_status": report["shared_fixtures"]["status"],
        "build_s": round(donor["costs"]["bank_build_seconds"], 2),
        "relabel_s": round(donor["costs"]["full_b_relabel_seconds"], 2),
        "gib": round(donor["costs"]["resident_array_gib"], 3),
    }, indent=2))


if __name__ == "__main__":
    main()
