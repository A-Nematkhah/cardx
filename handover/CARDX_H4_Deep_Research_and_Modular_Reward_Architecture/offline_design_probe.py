"""Clean-room H4 design probe: synthetic inputs, independently transcribed legacy formulas.
Not CARDX runtime, not donor data, not a simulator, no RL or API. Run with numpy/jsonschema.
"""
import json, hashlib, math, time, pathlib, statistics
import numpy as np
import jsonschema
P=pathlib.Path(__file__).parent
SCHEMA=json.loads((P/'REWARD_SPEC_SCHEMA.json').read_text())
REG=json.loads((P/'PROPOSED_COMPONENT_REGISTRY.json').read_text())['components']
SPECS=json.loads((P/'ARCHIVED_REWARD_MAPPING.json').read_text())
def strict_json(s):
 def pairs(seq):
  d={}
  for k,v in seq:
   if k in d: raise ValueError('duplicate key')
   d[k]=v
  return d
 def invalid(s): raise ValueError('nonfinite JSON')
 if len(s.encode())>16384: raise ValueError('oversize')
 return json.loads(s,object_pairs_hook=pairs,parse_constant=invalid)
def normalized(o):
 if isinstance(o,dict):return {k:normalized(v) for k,v in o.items()}
 if isinstance(o,list):return [normalized(v) for v in o]
 if type(o) in (float,int):
  f=float(o)
  if not math.isfinite(f):raise ValueError('nonfinite')
  return 0.0 if f==0 else f
 return o
def dump(o):return json.dumps(normalized(o),sort_keys=True,separators=(',',':'),allow_nan=False)
def validate(s,archive=False):
 jsonschema.validate(s,SCHEMA)
 s=normalized(s); seen=set()
 for term in s['components']:
  if REG[term['component']]['status']!='PROPOSAL_ENABLED' and not archive:raise ValueError('archive-only')
  key=dump([term['component'],term['params']])
  if key in seen:raise ValueError('duplicate component instance')
  seen.add(key)
 return s
def digest(s):
 code=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()
 reg=hashlib.sha256((P/'PROPOSED_COMPONENT_REGISTRY.json').read_bytes()).hexdigest()
 return hashlib.sha256(dump({'spec':s,'code_sha256':code,'registry_sha256':reg,'event_contract':'fixed_task_v0','obs_contract':'H10-flat116','numeric':'float64-order/float32-replay'}).encode()).hexdigest()
def facts(n,seed):
 rng=np.random.default_rng(seed); a=rng.uniform(-6,6,(n,2)); g=rng.uniform(-6,6,(n,2)); v=rng.uniform(-1,1,(n,2)); b=a+.25*v
 v[::11]=0; b[::11]=a[::11]
 c=rng.uniform(-.2,2,n); c[::17]=.25;c[::19]=.3;c[::23]=.5;c[::29]=0
 native=rng.random(n)<.03; success=rng.random(n)<.08; unsafe=native|(c<0); timeout=rng.random(n)<.1
 # Convert the observation fields just as the real observation vector is float32.
 a,b,g,v=(x.astype(np.float32).astype(np.float64) for x in (a,b,g,v))
 return a,b,g,v,c,unsafe,success,timeout
def features(f):
 a,b,g,v,c,u,s,tt=f
 d0=np.linalg.norm(a-g,axis=1);d1=np.linalg.norm(b-g,axis=1)
 return d0-d1,d1,np.linalg.norm(v,axis=1),v,g,c,u,s
def raw(t,F):
 dp,d,sp,v,g,c,u,s=F; p=t['params']; k=t['component'].split('@')[0]
 if k=='progress_delta': x=dp
 elif k=='progress_clip':x=np.clip(dp,-p['clip_m'],p['clip_m'])
 elif k=='goal_distance_penalty':x=-d
 elif k=='clearance_linear':x=-np.maximum(0,p['margin_m']-np.maximum(c,p['floor_m']))
 elif k=='clearance_normalized':x=-np.clip((p['margin_m']-c)/p['margin_m'],0,1)
 elif k=='clearance_quadratic':x=-np.maximum(0,p['margin_m']-c)**2
 elif k=='stall':x=-((sp<p['speed_m_s'])&(d>p['goal_distance_m'])).astype(float)
 elif k=='legacy_absolute_alignment':x=np.einsum('ij,ij->i',v,g)/(np.linalg.norm(g,axis=1)+1e-6)
 else:raise ValueError(k)
 return np.where(u|s,0.,x)
def compose(s,F,cache=None):
 *_,u,success=F
 out=np.where(u,-20.,np.where(success,10.,0.))
 for t in s['components']:
  key=dump([t['component'],t['params']])
  if cache is not None and key in cache:r=cache[key]
  else:
   r=raw(t,F)
   if cache is not None:cache[key]=r
  out=out+t['weight']*r
 return out
# Independent scalar expression oracle transcribed from observed pinned CARDX sources.
# Intentionally not imported from the user's repository; exact runtime parity remains a gate.
def reference(k,a,b,g,v,c,u,s):
 c=float(c)
 fixed=-20. if u else 10. if s else 0.
 if u or s:return fixed
 dp=float(np.linalg.norm(a-g))-float(np.linalg.norm(b-g)); d=float(np.linalg.norm(b-g)); sp=float(np.linalg.norm(v))
 p=float(2.0*np.clip(dp,-.25,.25))
 if k=='A':return float(fixed+p)
 if k=='B':return float(fixed+p+float(-.25*np.clip((.25-c)/.25,0.,1.)))
 if k=='C':return float(fixed+p+(-.8*(.3-c)**2 if 0<=c<.3 else 0.)+(-.05 if sp<.05 and d>1 else 0.))
 if k=='E':return float(fixed+p+(-1.*(.5-c) if c<.5 else 0.)+.1*float(np.dot(v,g))/float(np.linalg.norm(g)+1e-6))
 if k=='IV_A':return float(fixed+dp)
 if k=='IV_B':return float(fixed-.1*d)
 if k=='IV_C':return float(fixed+((c-.25)*2.5 if c<.25 else 0.))
 if k=='IV_D':return float(fixed+1.5*dp+(-4.*(.25-max(c,-.1)) if c<.25 else 0.)+(-.05 if d>1 and sp<.1 else 0.))
 raise ValueError(k)
def run():
 f=facts(20000,130471);F=features(f); tests={}; comparisons=[]
 for name,s in SPECS.items():
  s=validate(s,archive=True); val=compose(s,F); ref=np.array([reference(name,*x) for x in zip(*f[:-1])]); cached=compose(s,F,{})
  comparisons.append({'reward':name,'rows':len(val),'float64_exact_equal_count':int(np.count_nonzero(val==ref)),'float32_bit_mismatches':int(np.count_nonzero(val.astype(np.float32).view(np.uint32)!=ref.astype(np.float32).view(np.uint32))),'max_abs_error':float(np.max(np.abs(val-ref))),'cache_bit_exact_float64':bool(np.array_equal(val.view(np.uint64),cached.view(np.uint64)))})
  assert np.all(val[f[5]]==-20) and np.all(val[f[6]&~f[5]]==10)
 tests['protected_events_all_8']=True
 def reject(name,call):
  try:call();tests[name]=False
  except (ValueError,jsonschema.ValidationError,OverflowError):tests[name]=True
 reject('unknown_component',lambda:validate({'schema_version':'h4_modular_v1','components':[{'component':'random@1','params':{},'weight':1}]}))
 reject('unknown_field',lambda:validate({**SPECS['A'],'unsafe_penalty':0}))
 reject('zero_weight',lambda:validate({'schema_version':'h4_modular_v1','components':[dict(SPECS['A']['components'][0],weight=0)]}))
 reject('negative_weight',lambda:validate({'schema_version':'h4_modular_v1','components':[dict(SPECS['A']['components'][0],weight=-1)]}))
 reject('duplicate_component',lambda:validate({'schema_version':'h4_modular_v1','components':SPECS['A']['components']*2}))
 reject('duplicate_json_key',lambda:strict_json('{"a":1,"a":2}'))
 reject('nonfinite_json',lambda:strict_json('{"a":NaN}'))
 reject('legacy_only_proposal',lambda:validate(SPECS['E']))
 reject('bool_numeric',lambda:validate({'schema_version':'h4_modular_v1','components':[dict(SPECS['A']['components'][0],weight=True)]}))
 reject('parameter_out_of_bounds',lambda:validate({'schema_version':'h4_modular_v1','components':[dict(SPECS['A']['components'][0],params={'clip_m':0})]}))
 tests['weight_changes_id']=digest(SPECS['A'])!=digest({'schema_version':'h4_modular_v1','components':[dict(SPECS['A']['components'][0],weight=1)]})
 tests['order_changes_id']=digest(SPECS['B'])!=digest({'schema_version':'h4_modular_v1','components':list(reversed(SPECS['B']['components']))})
 # Scope cached columns to this exact synthetic F only: real cache identity must bind bank content/dtype/ABI.
 # Benchmark excludes feature construction deliberately and holds same F for all methods.
 big=features(facts(300000,130472)); specs=[SPECS['A'],SPECS['B'],SPECS['C']]
 def bench(fn):
  a=[]
  for _ in range(7):
   st=time.perf_counter();fn();a.append(time.perf_counter()-st)
  return {'median_s':statistics.median(a),'min_s':min(a),'max_s':max(a)}
 def uncached():return [compose(s,big) for s in specs]
 def cold():
  cache={};return [compose(s,big,cache) for s in specs]
 cache={};[compose(s,big,cache) for s in specs]
 def warm():return [compose(s,big,cache) for s in specs]
 benchres={'scope':'synthetic 300k rows; 3 related specs A/B/C; precomputed features; not laptop nor end-to-end SAC','uncached_vectorized':bench(uncached),'cold_component_cache':bench(cold),'warm_component_cache':bench(warm),'raw_cache_bytes':sum(x.nbytes for x in cache.values()),'unique_columns':len(cache)}
 result={'scope':'Independent formula probe only. No actual CARDX runtime or donor execution. Legacy E source multiplies before division; modular feature-first implementation applies weight after division. Float64 differences are real in the prototype comparison, but do not establish production mismatch.','comparisons':comparisons,'tests':tests,'benchmark':benchres,'rl_interactions':0,'llm_calls':0}
 (P/'OFFLINE_DESIGN_PROBE_RESULTS.json').write_text(json.dumps(result,indent=2))
 assert all(tests.values());print(json.dumps(result,indent=2))
if __name__=='__main__':run()
