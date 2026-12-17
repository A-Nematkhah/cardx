import json
from hashlib import sha256
from pathlib import Path

import pytest

from cardx.auth_seal import seal_authorization
from cardx.h5.contracts import H5Error
from cardx.integrated.campaign_ledger import check_campaign_headroom, load_campaign_ledger, record_campaign_event
from cardx.integrated.campaign_ledger import summarize_worker_journal
from cardx.integrated.live_driver import claim_worker_dispatch, verify_campaign_grant
from cardx.integrated.live_smoke import SubprocessLiveBackend
from cardx.integrated.external_llm_interface import admit_recorded_completion
from cardx.resources import BudgetExceeded, BudgetJournal, account_step
from scripts._integrated_live_eval_worker import canonical_episode_rows
from test_integrated_integrity_corrections import _full_auth


def test_headroom_projects_physical_total_and_preserves_measured_overrun(tmp_path):
    auth = dict(_full_auth(), total_physical_interaction_ceiling=10)
    with pytest.raises(BudgetExceeded, match="total_physical_interactions"):
        check_campaign_headroom(load_campaign_ledger(tmp_path), auth, delta={"physical_evaluation_steps": 11})
    with pytest.raises(BudgetExceeded, match="total_physical_interactions"):
        record_campaign_event(tmp_path, auth, event="eval", attempt_id="eval", delta={"physical_evaluation_steps": 11})
    assert load_campaign_ledger(tmp_path)["totals"]["total_physical_interactions"] == 11


def test_worker_claim_matches_operation_and_is_single_use(tmp_path):
    expected = {"candidate_id": "c1", "step": 500}
    backend = SubprocessLiveBackend(authorization_path=tmp_path / "auth.json", run_root=tmp_path, search_id="fixture")
    backend._claim_dispatch("a1", expected)
    with pytest.raises(H5Error, match="matching dispatcher claim"):
        claim_worker_dispatch(tmp_path, "a1", dict(expected, step=600))
    claim_worker_dispatch(tmp_path, "a1", expected)
    with pytest.raises(PermissionError, match="already sealed"):
        claim_worker_dispatch(tmp_path, "a1", expected)


@pytest.mark.parametrize("stage", ["claim", "worker_start", "evaluation_failed", "evaluation_complete"])
def test_dispatch_and_evaluation_charges_survive_interruption(tmp_path, stage):
    auth = _full_auth()
    backend = SubprocessLiveBackend(authorization_path=tmp_path / "auth.json", run_root=tmp_path, search_id="fixture")
    expected = {"candidate_id": "c", "kind": "development"}
    budgets = {"train_probe": 0, "development": 50, "reconstruction": 0}
    backend._claim_dispatch("eval", expected, budgets)
    if stage != "claim":
        claim_worker_dispatch(tmp_path, "eval", expected, budgets)
    if stage.startswith("evaluation"):
        journal = BudgetJournal(tmp_path / "budget", auth["interaction_limits"], sealed_authorization=auth)
        try:
            with journal.reserve("eval", maxima=budgets, metadata={}, durable_progress=True, charge_full=("development",)):
                for _ in range(7):
                    account_step("development")
                if stage == "evaluation_failed":
                    raise RuntimeError("interrupted evaluation")
        except RuntimeError as exc:
            assert str(exc) == "interrupted evaluation"
    report = summarize_worker_journal(tmp_path, auth)
    assert report["remaining_after_reservations"]["development"] == 150
    if stage in ("claim", "worker_start"):
        assert report["unresolved_dispatch"] == ["eval"]
        assert report["unknown_reserved"]["eval"] == budgets
        assert report["uncertain_physical"]["development"] == 50
    else:
        assert report["charged"]["development"] == 50
        assert report["physical_lower"]["development"] == report["physical_upper"]["development"] == 7
        assert bool(report["failed_attempts"]) == (stage == "evaluation_failed")


def test_campaign_grant_has_a_short_explicit_validity_window(tmp_path, monkeypatch):
    monkeypatch.setattr("time.time", lambda: 100.0)
    body = dict(_full_auth(), run_root=str(tmp_path), researcher_approved=True,
                issued_epoch_seconds=90, expires_epoch_seconds=110)
    auth = seal_authorization(body)
    assert verify_campaign_grant(auth, tmp_path) == auth["authorization_sha256"]
    with pytest.raises(H5Error, match="outside its authorized time window"):
        verify_campaign_grant(seal_authorization(dict(body, expires_epoch_seconds=99)), tmp_path)


def test_evaluation_preserves_actual_wrapped_case_seed_and_unsafe_union():
    common = {
        "initial_state_sha256": "a" * 64, "initial_observation_sha256": "b" * 64,
        "success": True, "collision": False, "geometric_overlap_steps": 0, "unsafe_episode": False,
    }
    episodes = canonical_episode_rows([
        dict(common, scenario_case=10000, effective_seed=8200000, geometric_overlap_steps=1),
        dict(common, scenario_case=1, effective_seed=8190001),
    ], ["nominal-0", "nominal-1"])
    assert [row["scenario_case"] for row in episodes] == [10000, 1]
    assert [row["effective_seed"] for row in episodes] == [8200000, 8190001]
    assert episodes[0]["native_success"] and episodes[0]["unsafe_episode"] and not episodes[0]["clean_success"]
    assert episodes[1]["clean_success"]


def test_recorded_completion_binds_prompt_and_admitted_reward_identities(tmp_path):
    from cardx.integrated.live_smoke import mock_proposals

    prompt = tmp_path / "prompt.txt"
    prompt.write_bytes(b"fixture prompt")
    response = tmp_path / "response.json"
    envelope = {slot: spec.to_dict() for slot, spec in mock_proposals().items()}
    response.write_text(json.dumps({
        "id": "fixture-response", "created": 1320000000, "model": "fixture-model",
        "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(envelope)}}],
        "usage": {"prompt_tokens": 25, "completion_tokens": 50, "total_tokens": 75},
    }), encoding="utf-8")
    fields = {
        "response_sha256": sha256(response.read_bytes()).hexdigest(),
        "prompt": prompt, "prompt_sha256": sha256(prompt.read_bytes()).hexdigest(),
        "model": "fixture-model", "request_id": "fixture-request", "max_input_tokens": 100, "max_output_tokens": 100,
    }
    receipt = admit_recorded_completion(response, **fields)
    assert receipt["admission"]["status"] == "complete"
    assert all(slot["identity"]["composer_sha256"] for slot in receipt["admission"]["slots"])
    assert receipt["provider_calls"] == 0 and not receipt["live_verified"] and not receipt["authorizes_execution"]
    with pytest.raises(H5Error, match="invalid recorded"):
        admit_recorded_completion(response, **dict(fields, max_output_tokens=49))
    with pytest.raises(H5Error, match="prompt digest"):
        admit_recorded_completion(response, **dict(fields, prompt_sha256="0" * 64))


@pytest.mark.parametrize("verification_authorized", [True, False])
def test_settled_checkpoint_replays_across_new_controllers_and_generations(tmp_path, verification_authorized):
    from cardx.checkpoint import SCHEMA_VERSION
    from cardx.files import file_sha256
    from cardx.integrated.live_driver import LiveThinDriver
    from cardx.integrated.live_smoke import CampaignPaused, admit_and_seal_accepted_only, arms_from_sealed, mock_proposals
    from cardx.recording import _link, checkpoint_link
    from cardx.transitions import write_json

    root = tmp_path / "run"
    auth_file = tmp_path / "auth.json"
    auth = _full_auth(
        interaction_limits={"train_probe": 9000, "development": 88000, "reconstruction": 2000},
        attempted_gradient_update_ceiling=9000, committed_training_ceiling=9000,
        development_episode_ceiling=240, verification_episode_ceiling=200, generations_authorized=2,
        independent_verification_authorized=verification_authorized,
    )
    write_json(auth_file, auth)
    arms = {
        gen: arms_from_sealed(f"g{gen}", admit_and_seal_accepted_only(
            root=root, generation_id=f"g{gen}", proposals=mock_proposals(),
        )["sealed"]) for gen in (1, 2)
    }
    reward_digests = {a.candidate_id: a.reward_sha256 for group in arms.values() for a in group}
    sent = []

    class FixtureBackend(SubprocessLiveBackend):
        interrupt = False

        def _run(self, cmd):
            def arg(name):
                return cmd[cmd.index(name) + 1]

            key, cid = arg("--attempt-id"), arg("--candidate-id")
            sent.append(key)
            assert len(set(sent)) == len(sent)
            candidate = root / "candidates" / cid
            claim = next(row for row in self.dispatch_claims() if row["attempt_key"] == key)
            fields, grant = claim["metadata"], claim["interactions"]
            claim_worker_dispatch(root, key, fields, grant)
            journal_path = root / "budget" / "attempts.jsonl"
            journal = BudgetJournal(root / "budget", auth["interaction_limits"],
                                    create=not journal_path.exists(), sealed_authorization=auth)
            with journal.reserve(key, maxima=grant, metadata={}, durable_progress=True,
                                 charge_full=() if "step" in fields else ("development",)) as use:
                use.used["train_probe"] = grant["train_probe"]
                use.mark_committed(train_probe=grant["train_probe"])
                if "step" in fields:
                    age = fields["step"]
                    directory = candidate / "checkpoints" / str(age)
                    directory.mkdir(parents=True)
                    files = {}
                    for name in ("model.zip", "replay.pkl.gz", "state.pkl", "shared_experience.pkl"):
                        path = directory / name
                        path.write_bytes(b"synthetic fixture")
                        files[name] = file_sha256(path)
                    identity = {"reward_sha256": reward_digests[cid]}
                    cursor = {"step": age, "head": str(age)}
                    write_json(directory / "checkpoint.json", {
                        "version": SCHEMA_VERSION, "identity": identity, "training_steps": age,
                        "files": {k: v for k, v in files.items() if k != "shared_experience.pkl"},
                    })
                    digest_path = directory / "shared_experience.pkl.sha256"
                    digest_path.write_text(files["shared_experience.pkl"], encoding="ascii")
                    write_json(directory / "shared_checkpoint_complete.json", {
                        "version": 2, "cursor": cursor, **identity,
                        "files": {**files, "checkpoint.json": file_sha256(directory / "checkpoint.json"),
                                  digest_path.name: file_sha256(digest_path)},
                    })
                    _link(candidate, directory, cursor)
                    write_json(candidate / "h2_binding.json", {"absolute_committed_fidelity": age})
                    body = {
                        "train_charged": grant["train_probe"], "train_committed": grant["train_probe"],
                        "recon_charged": 0, "checkpoint_directory": str(directory),
                        "shared_manifest_sha256": file_sha256(directory / "shared_checkpoint_complete.json"),
                    }
                else:
                    directory, _ = checkpoint_link(candidate)
                    account_step("development")
                    body = {
                        "charged_evaluation_interactions": grant["development"], "physical_evaluation_steps": 1,
                        "clean": 60 if fields["kind"] == "verification" else (15 if cid.startswith("g1") else 0),
                        "unsafe": 0, "scenario_count": fields["episodes"],
                    }
                receipt = Path(arg("--receipt"))
                write_json(receipt, {
                    **body, **fields, "attempt_id": key,
                    "checkpoint_digest": file_sha256(directory / "checkpoint.json"),
                })
                use.receipt_sha256 = file_sha256(receipt)
            if self.interrupt:
                raise InterruptedError("controller stopped after worker settlement")

        def dispatch_claims(self):
            from cardx.resources import AuthorizationLedger
            return AuthorizationLedger(root / ".dispatch" / "claims.jsonl").entries()

    def controller():
        backend = FixtureBackend(authorization_path=auth_file, run_root=root, search_id="fixture")
        return LiveThinDriver(auth, backend, root)

    first = controller()
    first.backend.interrupt = True
    with pytest.raises(InterruptedError):
        first.run_generation(search_id="g1", arms=arms[1], generation_index=1)
    assert len(sent) == 1
    assert load_campaign_ledger(root)["totals"]["committed_training"] == 0
    second = controller()
    second.prepare_recovery()
    result = second.run_generation(search_id="g1", arms=arms[1], generation_index=1)
    first_generation_dispatches = len(sent)
    if verification_authorized:
        assert result["status"] == "VERIFIED"
    else:
        assert result["status"] == "VERIFICATION_PENDING" and not result["publish_policy"]
        assert not any("-verify-" in key for key in sent)
    link = root / "candidates" / result["candidate_id"] / "h2_binding.json"
    original = link.read_bytes()
    write_json(link, {"absolute_committed_fidelity": 1})
    with pytest.raises(H5Error, match="unverified checkpoint frontier"):
        controller().prepare_recovery()
    link.write_bytes(original)
    third = controller()
    third.prepare_recovery()
    assert third.run_generation(search_id="g1", arms=arms[1], generation_index=1) == result
    assert len(sent) == first_generation_dispatches
    (root / "STOP").touch()
    with pytest.raises(CampaignPaused):
        third.run_generation(search_id="g2", arms=arms[2], generation_index=2)
    assert len(sent) == first_generation_dispatches
    (root / "STOP").unlink()
    assert third.run_generation(search_id="g2", arms=arms[2], generation_index=2)["status"] == "ABSTAINED"
    assert load_campaign_ledger(root)["totals"]["committed_training"] == +        summarize_worker_journal(root, auth)["committed"]["train_probe"]
