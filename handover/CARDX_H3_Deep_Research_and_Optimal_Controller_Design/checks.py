"""Arithmetic, data alignment and fixture checks. No deployed scheduler or RL."""
from audit import P,write
from math import comb,isclose
import csv,json
def table(pattern):
    with next(P.glob(pattern)).open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
        assert rows and all(None not in row and None not in row.values() for row in rows)
        return rows
def conf(p,k,n=100,upper=False):
    return sum(comb(n,i)*p**i*(1-p)**(n-i) for i in (range(k,n+1) if upper else range(k+1)))
def endpoint(k,lower):
    left,right=0.,1.
    for _ in range(60):
        p=(left+right)/2
        if (conf(p,k,upper=lower)<.025)==lower:left=p
        else:right=p
    return (left+right)/2
assert __debug__
cfg=json.loads(next(P.glob('24*.json')).read_text())
res=json.loads(next(P.glob('22*.json')).read_text())
assert not cfg['authorized'] and not res['authorized'] and res['do_not_launch']
b=res['proposal_per_search']
assert b['train_probe_physical_including_headroom']+b['development_combined']+b['reconstruction']==b['total_physical_interactions']
assert b['verification_steps_protected']==100*200
assert b['screen_steps']==200*20*(11+4)
assert 11*50000==b['committed_train_max']
assert b['committed_updates_if_11_blocks_three_fresh']==11*50000-300
assert 11*1750+15*45+11*90+420<=min(b['cpu_seconds'],b['wall_active_seconds'])
assert 11*600<=b['reconstruction']
assert min(i for i in range(101) if conf(.45,i,upper=True)<=.025)==cfg['verification']['clean_min']==56
assert max(i for i in range(101) if conf(.1,i)<=.025)==cfg['verification']['unsafe_max']==4
assert 1-.05**.05>.10 and 1-(.05/6)**(1/40)>.10
assert len(table('02*'))==54 and len(table('06*'))>=25
assert len(table('A2*'))==24 and sum(int(r['steps']) for r in table('A2*'))==34093
assert len(table('A3*'))==6 and len(table('A4*'))==8
assert len(table('A6*'))==144 and len(table('A7*'))==240
for r in table('A7*'):
    assert isclose(sum(float(r[k]) for k in ('abstain','release','incomplete')),1)
    if r['schedule']=='strict40' or r['case'] in ('missing','verification_shift'):assert float(r['release'])==0
for r in table('A7*'):
    if r['prices']=='anchor' and r['schedule'] in ('all20','all40','later_pair'):
        rows=[s for s in table('A8*') if (s['case'],s['schedule'])==(r['case'],r['schedule'])]
        assert sum(int(s['N']) for s in rows)==400
        assert isclose(sum(int(s['near_releases']) for s in rows)/400,float(r['near_release']))
# Hand-worked single-cut sensitivity checks for examples 1, 2, 6, 9. No action selection.
from fractions import Fraction as F
def winner(x):
    return min(((-F(a,n),F(b,n),i) for i,(a,b,n) in enumerate(x)
                if a*20>=9*n and b*10<=n),default=(0,0,None))[-1]
def sensitivity(x):
    return [sum(winner(x)!=winner(x[:i]+[(a+j,b+k,n)]+x[i+1:]) for j,k in
                [(1,0),(-1,0),(1,-1),(-1,1),(0,1),(0,-1)] if min(a+j,b+k,n-a-b-j-k)>=0)
            for i,(a,b,n) in enumerate(x)]
assert sensitivity([(17,1,20),(34,2,40),(12,4,20)])==[3,3,0]
assert sensitivity([(18,2,20),(15,1,20),(11,4,20)])==[1,0,0]
assert sensitivity([(18,1,20),(17,1,20),(10,4,20)])==[1,1,0]
assert sensitivity([(19,1,20),(12,1,20),(10,6,20)])==[0,0,0]
out={'scope':'design arithmetic and synthetic tables only','verification_clean_lower':{i:endpoint(i,True) for i in [55,56]},
     'verification_unsafe_upper':{i:endpoint(i,False) for i in [4,5]},
     'unsafe_gate_pass':{p:conf(p,4) for p in [.02,.05,.1]},'zero_unsafe_upper_20':1-.05**.05,
     'verifier_only_remaining_19999_fits':19999>=b['verification_steps_protected'],
     'cost_veto_synthetic':{p:p<=.05*1040 for p in (5,45,300)},
     'minimum_high_path_wall_envelope_s':11*1750+15*45+11*90+420,
     'paired_power_approx':(1.645+.842)**2*(.20-.05**2)/(.05**2)}
(P/'A9_NUMERICAL_CHECKS.json').write_text(json.dumps(out,indent=2)+'\n')
print(out)

# Closed H1 matched blocks only. Restrict paths to known development receipts.
from audit import R,digest
path=R/'handover/CARDX_H2_Deep_Research_and_Architecture_Design/A2_ARCHIVE_CHECKS.csv'
out=[]
for row in csv.DictReader(path.open(encoding='utf-8-sig')):
    if row['id'] not in {'B1F','B1O','B2F','B2O','CF','CO'}:continue
    receipt=(R/row['source']).resolve()
    assert receipt.is_relative_to(R/'runs/h1') and receipt.parent.name=='evaluation'
    assert digest(receipt)==row['sha256']
    raw=json.loads(receipt.read_text())['episodes']
    z=sum(e['episode_clean_success'] for e in raw)
    u=sum(e['unsafe_episode'] for e in raw)
    assert (z,u,len(raw))==(int(row['clean']),int(row['unsafe']),20)
    out.append(dict(id=row['id'],t=row['t'],clean=z,unsafe=u,steps=sum(e['steps'] for e in raw),receipt_sha256=row['sha256']))
assert len(out)==36
write('A10_H1_MATCHED_DEVELOPMENT.csv',out)
