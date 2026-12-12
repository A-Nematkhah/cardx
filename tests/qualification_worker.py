"""Serial fault worker. Only accepts a fresh engineering test directory."""
import os
from pathlib import Path
import sys
import time

import numpy as np

from cardx import recording
from cardx.checkpoint import PilotEnvironment, advance, fingerprint
from cardx.event_reward import EpisodeCleanSuccessTracker, make_event_aware_reward
from cardx.experience import checkpoint_ext
from cardx.experience.bank import ExperienceBank
from cardx.experience.relabel import event_aware_candidate_b_spec
from cardx.resources import BudgetJournal
from cardx.run import deterministic_cpu
from cardx.transitions import open_recorder, write_json, writer_lock
from scripts.run_phase3b_checkpoint_e2e import ENV_CONTRACT, SEED, _make_model, _snapshot

LIMITS = {"train_probe": 192, "reconstruction": 96}


def donor():
    pre = np.zeros((8, 116), np.float32)
    pre[:, 15] = np.arange(8)
    flags = np.zeros(8, bool)
    return ExperienceBank.from_arrays(
        bank_id="qualification", replicate_id="fixture-donor", partition="training",
        env_contract=ENV_CONTRACT, pre_obs=pre, next_obs=pre,
        actions=np.zeros((8, 2), np.float32), terminated=flags, truncated=flags,
        timeout=flags, success=flags, sim_collision=flags, geometric_overlap=flags,
        minimum_clearance=np.ones(8),
    )


def work(root, mode):
    spec, bank = event_aware_candidate_b_spec(), donor()
    identity = {"reward_sha256": spec.source_sha256, "donor": bank.identity.content_digest,
                "recipient": f"e2e-{SEED}"}
    journal = BudgetJournal(root / "budget", LIMITS, create=mode in ("control", "cut"))
    trace = []
    with journal.reserve(mode, maxima={"train_probe": 40, "reconstruction": 12},
                         metadata={"purpose": "smoke", **identity}, durable_progress=True) as a:
        def stop():
            write_json(root / (mode + ".ready"), {
                "pid": os.getpid(), "steps": a.used, "updates": a.update_iterations_completed,
                "trace": trace, "identity": identity,
            })
            time.sleep(60)
            raise TimeoutError("Fault controller disappeared")

        env = PilotEnvironment("train", SEED, make_event_aware_reward(spec.reward_id),
                               scenario_seed=6200000)
        env.env.max_episode_steps = 9
        env._clean_tracker = EpisodeCleanSuccessTracker()
        cursor = None
        if mode in ("control", "cut"):
            model = _make_model(env, bank, spec)
        else:
            outcome = recording.recover_checkpoint_publication(root, identity)
            directory, cursor = recording.checkpoint_link(root)
            assert cursor["step"] == 12
            write_json(root / (mode + ".recovery"), {"outcome": outcome, "cursor": cursor})
            model = checkpoint_ext.restore_shared_checkpoint(directory, env, identity,
                                                              bank=bank, reward_spec=spec)
        with open_recorder(root / "transitions", identity, shard_size=4, resume_cursor=cursor) as rec:
            observer = recording.TrainingObserver(rec)
            if cursor:
                observer.reset(env, env.previous_obs)
            env.reset_observer, env.step_observer = observer.reset, observer.step

            def capture(m):
                state = _snapshot(m, env)
                state["sampler_rng"] = fingerprint(m.replay_buffer.sampler.state_dict())
                state["scenario_rng"] = fingerprint(env._scenario_rng)
                state["optimizers"] = fingerprint([m.actor.optimizer.state_dict(),
                                                    m.critic.optimizer.state_dict()])
                state["clean"] = fingerprint(vars(env._clean_tracker))
                trace.append(state)

            if mode == "cut":
                advance(model, 12, horizon=20, after_update=capture)
                recording.publish_checkpoint(model, root, identity, rec)
                a.mark_committed(train_probe=12)
                advance(model, 14, horizon=20, after_update=capture)
                stop()
            elif mode in ("bundle", "side"):
                advance(model, 15, horizon=20, after_update=capture)
                if mode == "bundle":
                    def interrupt(stream):
                        stream.write(b"partial")
                        stream.flush()
                        stop()
                    model.save_replay_buffer = interrupt
                else:
                    def interrupt(path, buffer):
                        path.write_bytes(b"partial")
                        stop()
                    checkpoint_ext.save_adapter_sidecar = interrupt
                recording.publish_checkpoint(model, root, identity, rec)
                raise AssertionError("fault missed")
            else:
                advance(model, 20, horizon=20, after_update=capture)
                recording.publish_checkpoint(model, root, identity, rec)
                a.mark_committed(train_probe=20 if cursor is None else 8,
                                 reconstruction=a.used["reconstruction"])
                write_json(root / "result.json", {"trace": trace, "pid": os.getpid(), "identity": identity})
        env.close()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    assert (root / "fixture.only").is_file()
    with writer_lock(root), deterministic_cpu(1):
        work(root, sys.argv[2])
