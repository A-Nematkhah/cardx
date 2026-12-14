"""Development only. No imports from CARD-X. Run with python -B archive.py."""
from audit import P,R,digest,write
from collections import defaultdict
from statistics import median,mean
from itertools import combinations
from math import comb
import csv,json,random
D=R/'handover/CARDX_H2_Calibration_Reconciliation_and_Protected_Probe_Review'
C=R/'runs/h2/calibration/h2-shared-50k-cal-v1'
files=json.loads((D/'SHA256_MANIFEST.json').read_text())['files']
def rows(name):
    p=D/name
    assert digest(p)==files[name]
    return list(csv.DictReader(p.open(encoding='utf-8-sig')))
groups=defaultdict(list)
for r in rows('VERIFIED_RAW_EPISODE_EVALUATIONS.csv'):
    b=json.loads(r['evaluation_binding'])
    u=r['collision']=='True' or int(r['geometric_overlap_steps'])>0
    z=r['success']=='True' and not u
    assert str(u)==r['unsafe_episode'] and str(z)==r['episode_clean_success']==r['clean_success']
    assert int(r['fidelity'])==b['checkpoint_step']==int(r['checkpoint_step'])
    groups[int(r['fidelity']),r['candidate_id']].append(r)
assert len(groups)==24
A=sorted({i for t,i in groups})
T=sorted({t for t,i in groups})
reference=None
observed={}
measured=[]
for (t,i),g in sorted(groups.items()):
    g.sort(key=lambda r:int(r['scenario_case']))
    scenes=[(r['effective_seed'],r['initial_state_sha256'],r['initial_observation_sha256']) for r in g]
    if reference is None: reference=scenes
    assert scenes==reference and len(set(a for a,b,c in scenes))==len(g)==20
    f=C/'candidates'/i/'evaluation'/f'{t:012}.json'
    x=json.loads(f.read_text())
    for r,e in zip(g,x['episodes'],strict=True):
        assert json.loads(r['evaluation_binding'])==x['evaluation_binding']
        for k in ('unsafe_episode','episode_clean_success','steps','effective_seed','initial_state_sha256'):
            assert r[k]==str(e[k])
    observed[t,i]=[(int(r['episode_clean_success']=='True'),int(r['unsafe_episode']=='True')) for r in g]
    measured.append(dict(arm=i,t=t,steps=x['environment_steps'],**{k:x[k] for k in ['rollout_seconds','restore_seconds','wall_seconds','process_cpu_seconds']}))
write('A2_RECEIPTS.csv',measured)
def count(t,i,idx=range(20)):
    return tuple(map(sum,zip(*(observed[t,i][j] for j in idx))))
def order(t,idx=range(20),arms=A):
    def key(i):
        z,u=count(t,i,idx)
        return (u>len(idx)/10,max(0,10*u-len(idx)),-z,u,i)
    return sorted(arms,key=key)
for row in rows('RECOMPUTED_LEARNING_CURVES.csv'):
    assert count(int(row['fidelity']),row['candidate_id'])==(int(row['clean_successes']),int(row['unsafe_episodes']))
def short(v):return ''.join(i[-1] for i in v)
ref=order(T[-1])[0]
out=[]
for t in T:
    # common row indices across arms, paired 10/20 subsamples without replacement
    hits=[0,0]
    for idx in combinations(range(20),10):
        rank=order(t,idx)
        hits[0]+=ref==rank[0]
        hits[1]+=ref in rank[:2]
    dz,du=zip(*[(count(T[-1],i)[0]-count(t,i)[0],count(T[-1],i)[1]-count(t,i)[1]) for i in A])
    out.append(dict(t=t,order=short(order(t)),top1_hits=hits[0],top2_hits=hits[1],subsets=comb(20,10),min_delta_clean=min(dz),max_delta_clean=max(dz),min_delta_unsafe=min(du),max_delta_unsafe=max(du)))
write('A3_PAIRED_SUBSETS.csv',out)
# Complete time-respecting two-cut comparisons. No new outcome beyond a recorded look.
sub=[]
for armset in combinations(A,3):
    rank=order(50000,arms=armset)
    for k in (2,3):
        q=order(100000,arms=rank[:k])
        chosen=next((i for i in q if count(100000,i)[0]>=9 and count(100000,i)[1]<=2),None)
        best=order(300000,arms=armset)[0]
        sub.append(dict(triple=short(armset),advanced=k,nominal_train=150000+k*50000+200000*bool(chosen),qualified_to_finish=chosen,reference=best,hit=chosen==best,clean_gap=(count(300000,best)[0]-count(300000,chosen)[0]) if chosen else None))
write('A4_TRIPLES.csv',sub)
J=C/'budget/attempts.jsonl'
j=[json.loads(s) for s in J.read_text().splitlines()]
v=[e['wall_seconds'] for e in j if e['kind']=='settle' and e['status']=='complete' and e['used']['train_probe']==50000]
def summary(x):return dict(n=len(x),low=min(x),median=median(x),high=max(x),total=sum(x))
stats={k:summary([r[k] for r in measured]) for k in measured[0] if k not in ('arm','t')}
stats.update(train_50k_seconds=summary(v),journal_sha256=digest(J),source_digest=files['VERIFIED_RAW_EPISODE_EVALUATIONS.csv'])
(P/'A5_TIMING.json').write_text(json.dumps(stats,indent=2)+'\n')
print(stats,out,sub)
