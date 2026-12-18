"""Verify live and regression receipts and reconcile both independently sealed scopes."""
from pathlib import Path
import json
from shutil import copyfile

from cardx.files import file_sha256
from cardx.h5.evidence_store import TrustedEvidenceStore, load_operational_feedback_evidence
from cardx.h5.lineage import verify_lineage_sealed
from cardx.integrated.campaign_ledger import summarize_worker_journal
from cardx.integrated.h5_evaluation import read_development_evaluation
from cardx.resources import BudgetJournal
from cardx.transitions import write_json

out = Path(__file__).resolve().parent
read = lambda path: json.loads(path.read_bytes())
a = read(out/'SCOPE_A_GRANT.json'); b = read(out/'SCOPE_B_GRANT.json')
r = Path(a['run_root']); e = r.parent/'e'
store = TrustedEvidenceStore(r/'evidence')
account = summarize_worker_journal(r, a)
assert not account['failed_attempts'] and not account['unresolved_dispatch'] and not account['unknown_reserved']
assert account['physical_lower'] == account['physical_upper']
assert read(r/'COMPLETE.json')['status'] == 'COMPLETE'
generation = read(e/'GENERATION_1_RESULT.json')
assert generation['status'] in {'ABSTAINED','VERIFICATION_PENDING'}
assert not generation.get('publish_policy') and len(a['candidate_configs']) == 3
assert len(generation['ages']) == 3 and all(age >= 500 for age in generation['ages'].values())
verified = []
for attempt in account['settled_dispatch_order']:
    if '-eval-' not in attempt:
        continue
    actual = read_development_evaluation(r, a, attempt)
    archived = read(r/'evidence'/'development'/f'{attempt}.json')
    assert actual == archived
    paid = actual['journal_settlement']; assert actual['evaluated_epoch_seconds'] <= paid['completed_epoch_seconds']
    verified.append({'candidate_id':actual['candidate_id'],'age':actual['train_age'],'attempt_id':attempt,
        'checkpoint_digest':actual['checkpoint_digest'],'executable_sha256':actual['executable_sha256'],
        'evaluation_receipt_sha256':actual['evaluation_receipt_sha256'],
        'clean':sum(row['clean_success'] for row in actual['episodes']), 'unsafe':sum(row['unsafe_episode'] for row in actual['episodes']),
        'cases':[row['scenario_case'] for row in actual['episodes']], 'seeds':[row['effective_seed'] for row in actual['episodes']],
        'paid_timestamp':paid['completed_epoch_seconds']})
from cardx.h4.integration import verify_sealed_modular_artifact
from cardx.h5.decision import decide_refinement
reviews = {}
for directory in sorted((r/'evidence'/'validated_reviews').iterdir()):
    first = load_operational_feedback_evidence(store, **read(directory/'look_0.json'))
    if not (directory/'decision.json').exists():
        continue
    second = load_operational_feedback_evidence(store, **read(directory/'look_1.json'))
    artifact = a['modular_by_candidate'][first.candidate_id]
    parent, _ = verify_sealed_modular_artifact(artifact['artifact'],expected_identity=artifact['identity'])
    result = decide_refinement(first,second,parent_spec=parent,parent_executable_sha256=first.executable_sha256,require_operational=True)
    receipt = read(directory/'decision.json')
    assert result.to_dict() == receipt and receipt['operational'] and not receipt['is_authorization']
    reviews[directory.name] = receipt
assert len(reviews) >= 2
assert file_sha256(r/'parent/reward.json')==a['h5_parent_artifact_sha256']
assert file_sha256(r/'FORCED_H5_FIXTURE.json')==a['h5_engineering_fixture_sha256']
lineage = verify_lineage_sealed(r/'lineage',expected_digest=a['h5_lineage_digest'])
learners = {}
for cid, cfg in a['candidate_configs'].items():
    candidate = r/'candidates'/cid
    binding = read(candidate/'h2_binding.json'); initial = read(candidate/'init_fingerprint.json')
    shared = read(candidate/'shared_sampling_diagnostics.json')[-1]
    screen = read(candidate/'state_fingerprint_000000000500.json')
    assert binding['reward_sha256'] == cfg['reward_sha256'] and binding['donor_digest']==a['donor']['expected_digest']
    assert shared['gradient_batches_with_shared'] > 0 and shared['actual_shared_ratio']==0.5
    assert initial['network_seed'] == cfg['config']['seed']
    assert initial['learner_seed'] == cfg['scenario']['learner_seed'] and initial['train_env_seed'] == cfg['scenario']['train_env_seed']
    learners[cid] = {'initial':initial,'binding':binding,'declared_scenario_network_seed':cfg['scenario']['network_seed'],
        'screen_state':{key:screen[key] for key in ('parameters','actor_optimizer','critic_optimizer','own_replay','n_updates')},
        'gradient_batches_with_shared':shared['gradient_batches_with_shared']}
for key in ('learner_seed','train_env_seed'):
    assert len({l['initial'][key] for l in learners.values()})==3
for key in ('parameters','actor_optimizer','critic_optimizer','own_replay'):
    assert len({l['screen_state'][key] for l in learners.values()})==3
assert len({l['binding']['own_replay_id'] for l in learners.values()})==3
assert lineage['child_executable_sha256']==learners['gen1_slot_0']['binding']['reward_sha256']
write_json(out/'LIVE_VERIFICATION.json',{'source_commit':a['source_commit'],'generation':generation,'paid_looks':verified,
    'genuine_h5_decisions':reviews,'forced_child_lineage':dict(lineage),'independent_learners':learners,'resource_settlement':account})
raw = out/'live_receipts'; raw.mkdir(exist_ok=True)
for path in [*sorted((r/'receipts').glob('*.json')), *(r/'evidence').rglob('*.json'),r/'budget'/'attempts.jsonl',r/'campaign_resource_ledger.json',r/'.dispatch'/'claims.jsonl',r/'.dispatch'/'started.jsonl',r/'FORCED_H5_FIXTURE.json',r/'lineage'/'LINEAGE.json',r/'lineage'/'LINEAGE.json.complete']:
    dest=raw/path.relative_to(r); dest.parent.mkdir(parents=True,exist_ok=True); copyfile(path,dest)
for filename in ('OFFLINE_ADMISSION_GATES.json','GENERATION_1_RESULT.json','LIVE_SMOKE_SUMMARY.json'):
    copyfile(e/filename,raw/filename)

meter=read(out/'SCOPE_B_PARENT_METER.json'); assert meter['pytest_exit']==0 and meter['tests_failed']==0
scratch=Path(b['scratch']); fault=next(scratch.glob('test_independent_shared_worker[0-9]*'))
b_physical=dict(meter['steps']); b_charged=dict(b_physical)
for lane in ('c','r'):
    journal=fault/lane/'budget'/'attempts.jsonl'
    first=json.loads(journal.read_bytes().splitlines()[0]); snap=BudgetJournal(journal.parent,first['limits'],create=False).snapshot()
    assert not snap['unknown_reserved']
    for key,steps in snap['attempted'].items(): b_charged[key]+=steps
    for attempt,event in snap['settlements'].items():
        steps=read(fault/lane/f'{attempt}.ready')['steps'] if event['status']=='interrupted_upper_bound' else event['used']
        for key,value in steps.items(): b_physical[key]+=value
    copyfile(journal,out/f'SCOPE_B_HARD_KILL_{lane}.jsonl')
    for path in (fault/lane).glob('*.ready'):
        copyfile(path,out/f'SCOPE_B_{path.name}.json')
assert all(b_physical[k]<=b_charged[k]<=v for k,v in b['interaction_limits'].items())
assert all(account['charged'][k]<=v for k,v in a['interaction_limits'].items())
prior=read(out.parent/'integration'/'RESOURCE_RECONCILIATION.json')
sum_rows=lambda x,y:{key:x[key]+y[key] for key in x}
physical=sum_rows(b_physical,account['physical_lower']); charged=sum_rows(b_charged,account['charged'])
write_json(out/'RESOURCE_ACCOUNTING.json',{'scope_a':{'physical':account['physical_lower'],'charged':account['charged'],'ceiling':a['interaction_limits']},
    'scope_b':{'physical':b_physical,'charged':b_charged,'ceiling':b['interaction_limits']},'new_physical':physical,'new_charged':charged,
    'cumulative_physical':sum_rows(prior['corrected_prior_physical'],physical),'cumulative_charged':sum_rows(prior['corrected_prior_charged'],charged),
    'new_donor_training':0,'real_llm_requests':0,'api_cost_usd':0})
