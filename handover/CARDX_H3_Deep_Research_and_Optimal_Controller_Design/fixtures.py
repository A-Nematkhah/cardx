"""Synthetic contrast of fixed experimental schedules and local diagnostics only.
No agent, environment, controller, project import, adaptive rollout or RL.
All p values, trajectories, random seeds, and prices are invented."""
import random, math, statistics as stats
from collections import defaultdict, Counter
from audit import P,write
from functools import lru_cache

# (S,C) at 50k, 100k, 150k and H. Tails between 150k and H unobserved by design.
x=[(.80,.05)]*4
y=[(.70,.08)]*4
z=[(.60,.09)]*4
cases={
 'fast_slow':[x,y,[(.24,.24),(.48,.16),(.74,.08),(.90,.02)]],
 'late_unseen':[x,y,[(.25,.25),(.30,.20),(.35,.15),(.96,.01)]],
 'late_absent':[x,y,[(.25,.25),(.30,.20),(.35,.15),(.32,.23)]],
 'saturation':[[(.94,.04)]*4]*3,
 'reverse':[[(.88,.04),(.85,.05),(.61,.07),(.40,.20)],y,[(.51,.10),(.62,.10),(.85,.05),(.89,.03)]],
 'safety_flip':[[(.86,.02),(.88,.02),(.84,.15),(.80,.19)],y,z],
 'boundary':[[(.57,.105)]*4,[(.55,.09)]*4,[(.46,.11)]*4],
 'correlated':[x,y,z],
 'seed_effect':[x,x,y],
 'no_feasible':[[(.40,.15)]*4]*3,
 'verification_shift':[x,y,z],
 'missing':[x,y,z]}
prices={'anchor':(1040,5,1040,5),'dear_train':(2100,5,2100,5),
        'dear_eval':(1040,300,1040,300),'cost_miss':(1040,5,1500,45)}
grid=[dict(case=k,arm=i,age=t,clean=p,unsafe=q) for k,v in cases.items() for i,c in enumerate(v)
      for t,(p,q) in zip((50,100,150,300),c)]
write('A6_SYNTHETIC_PROFILES.csv',grid)
# Test competing fixed branches at one cut. One paired batch = 20 scenarios per arm.
# B's confidence gate uses two one-sided binomial tests with Bonferroni across 3 frozen arms.
@lru_cache(None)
def certified(a,b):
    return sum(math.comb(40,i)*.45**i*.55**(40-i) for i in range(a,41))<=.05/6 and sum(
        math.comb(40,i)*.1**i*.9**(40-i) for i in range(b+1))<=.05/6
def feasible(p):return p[0]>=.45 and p[1]<=.10
def key(d,i):
    a,b,n=d[i]
    return (10*b>n,max(0,10*b-n),-a,b,i)
def eligible(a,b,n):return 20*a>=9*n and 10*b<=n
def change_count(d):
    # diagnostic on original count table, independent of fixed schedules
    def top(m):return next((i for i in sorted(m,key=lambda j:key(m,j)) if eligible(*m[i])),None)
    base=top(d)
    return sum(any(top({**d,i:(a+da,b+db,n)})!=base for da,db in
        [(1,0),(-1,0),(0,1),(0,-1),(-1,1),(1,-1)] if min(a+da,b+db,n-a-b-da-db)>=0)
        for i,(a,b,n) in d.items())
def counts(u,p):
    return (sum(t<p[0] for t in u),sum(t>=1-p[1] for t in u),len(u))
def merge(a,b):return tuple(x+y for x,y in zip(a,b))
def one(k,profiles,rep):
    # identically seeded paired worlds have identical observed prefixes
    rng=random.Random(31009+rep)
    perm=rng.sample(range(3),3)
    curves=[profiles[i] for i in perm]
    if k=='seed_effect':
        curves=[[(.90,.02) if rng.random()<.5 else (.39,.18)]*4 for _ in perm]
    def batch(t,n=20):
        common=[rng.random() for _ in range(n)]
        return {i:counts(common if k=='correlated' else [rng.random() for _ in range(n)],c[t]) for i,c in enumerate(curves)}
    d0,d1,extra,d2,h,v=batch(0),batch(1),batch(1),batch(2),batch(3),batch(3,100)
    if k=='verification_shift': v={i:(78,15,100) for i in range(3)}
    d40={i:merge(d1[i],extra[i]) for i in d1}
    pair=sorted(d1,key=lambda i:key(d1,i))[:2]
    oracle=[i for i in range(3) if feasible(curves[i][-1])]
    peak=max((curves[i][-1][0] for i in oracle),default=0)
    diag=change_count(d1)
    for label,d,arms,base,finish,added in [
        ('thin20',d1,sorted(d0,key=lambda i:key(d0,i))[:2],5,4,0),
        ('all20',d1,range(3),6,4,0),('all40',d40,range(3),6,4,3),
        ('strict40',d40,range(3),6,4,3),
        ('later_pair',d2,pair,8,3,0)]:
        pick=next((i for i in sorted(arms,key=lambda i:key(d,i)) if
            (certified(*d[i][:2]) if label=='strict40' else eligible(*d[i]))),None)
        incomplete=k=='missing'
        if incomplete: pick=None
        lock=pick is not None and eligible(*h[pick])
        passed=lock and v[pick][0]>=56 and v[pick][1]<=4
        good=passed and pick in oracle
        metrics=dict(changed_arms=diag,reach=int(pick is not None),lock=int(lock),release=int(passed),
                     feasible_release=int(good),unsafe_release=int(passed and curves[pick][-1][1]>.10),
                     near_release=int(good and curves[pick][-1][0]+.05+1e-10>=peak),
                     verify_fail=int(lock and not passed),incomplete=int(incomplete),
                     unavailable_best=int(not oracle),abstain=int(not passed and not incomplete))
        blocks=base+finish*int(pick is not None)
        batches=blocks+added+5*int(lock)
        for price,(pt,pe,at,ae) in prices.items():
            yield (k,label,price),dict(**metrics,blocks=blocks,batches=batches,
                  predicted_s=blocks*pt+batches*pe,realized_s=blocks*at+batches*ae)
strata=defaultdict(Counter)
tables=defaultdict(Counter)
N=400
for k,p in cases.items():
    for rep in range(N):
        for key_,r in one(k,p,rep):
            tables[key_].update(r)
            if key_[2]=="anchor" and key_[1] in ("all20","all40","later_pair"):
                a=strata[k,key_[1],int(r["changed_arms"]>0)]
                a.update(r)
                a["replicates"]+=1
out=[dict(case=k,schedule=b,prices=c,N=N,**{j:round(x/N,6) for j,x in a.items()}) for (k,b,c),a in tables.items()]
write('A7_SYNTHETIC_CONTRASTS.csv',out)
write('A8_SYNTHETIC_STRATA.csv',[dict(case=k,schedule=b,sensitive=f,N=a['replicates'],near_releases=a['near_release'],releases=a['release'],unsafe_releases=a['unsafe_release'],mean_seconds=round(a['realized_s']/a['replicates'],3)) for (k,b,f),a in strata.items()])
for k in cases:
    print(k,[(r['schedule'],r['near_release'],r['verify_fail'],r['unsafe_release']) for r in out if r['case']==k and r['prices']=='anchor'])
for b in ['all20','all40','later_pair']:
    print(b,[round(stats.mean(r['realized_s'] for r in out if r['prices']==q and r['schedule']==b and r['case']=='boundary')) for q in prices])
# analytic, fixed-seed demonstration of nonidentifiability under a single learner
for n in (20,40,400):
    within=(.9*.1+.39*.61)/2/n
    print('seed_effect',n,within,(.9-.39)**2/4)
assert all(not r['release'] for r in out if r['case'] in ['verification_shift','missing'])
assert all(3*20*200+100*200 > budget for budget in (0,19999,25000))
