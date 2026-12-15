"""Read existing corrected H2 evidence only; proposed descriptive H5 rule, not a calibrated model.
Usage: python offline_diagnostic_probe.py H2_CLOSURE.zip H4_REVIEW.zip OUTPUT.csv
"""
import collections, csv, io, json, statistics, sys, zipfile
from pathlib import Path

GOAL_TERMS = {'progress_delta@1', 'progress_clip@1', 'goal_distance_penalty@1'}

def summary(rows):
    n = len(rows)
    if n != 20: raise ValueError('expected 20 paid episodes')
    cases = {(r['scenario_case'], r['effective_seed'], r['initial_state_sha256']) for r in rows}
    if len(cases) != n: raise ValueError('duplicate scenario identity')
    for r in rows:
        for k in ('success','clean_success','unsafe_episode','collision','timeout'):
            if r[k] not in ('True','False'): raise ValueError('missing/invalid canonical boolean')
        unsafe = r['collision']=='True' or int(r['geometric_overlap_steps'])>0
        if unsafe != (r['unsafe_episode']=='True') or ((r['success']=='True') and not unsafe)!=(r['clean_success']=='True'):
            raise ValueError('inconsistent safety semantics')
    progress = [float(r['normalized_goal_progress']) for r in rows]
    if not all(__import__('math').isfinite(x) for x in progress): raise ValueError('missing progress')
    safe_timeout = [r for r in rows if r['timeout']=='True' and r['unsafe_episode']=='False' and r['clean_success']=='False']
    return dict(n=n, clean=sum(r['clean_success']=='True' for r in rows), unsafe=sum(r['unsafe_episode']=='True' for r in rows), safe_timeout=len(safe_timeout), negative_safe_timeout=sum(float(r['normalized_goal_progress'])<0 for r in safe_timeout), median_progress=statistics.median(progress), mean_progress=statistics.mean(progress), cases=cases)

def decide(a,b,components):
    # Prototype only. All constants are engineering proposals, not learned thresholds.
    if a['n']!=20 or b['n']!=20 or a['cases']!=b['cases']: return 'HOLD_INCOMPARABLE_EVIDENCE'
    if b['unsafe']>=16: return 'HOLD_SEVERE_UNSAFE'
    if b['clean']>=9 and b['unsafe']<=2: return 'NO_EDIT_EMPIRICALLY_ELIGIBLE'
    improvement=(b['clean']-a['clean']>=2 or a['unsafe']-b['unsafe']>=2 or b['median_progress']-a['median_progress']>=0.1)
    if improvement: return 'CONTINUE_OR_DEFER_IMPROVING'
    # Narrow initial structural hypothesis. No generic plateau-to-refine rule.
    if not (components & GOAL_TERMS) and all(x['clean']<=2 and x['unsafe']<=2 and x['safe_timeout']>=10 and 2*x['negative_safe_timeout']>=x['safe_timeout'] for x in (a,b)):
        return 'ALLOW_ONE_GOAL_TERM_EDIT_NEXT_GENERATION'
    return 'DEFER_UNRESOLVED'

def main():
    h2,h4,out=map(Path,sys.argv[1:]); z=zipfile.ZipFile(h2); rows=list(csv.DictReader(io.StringIO(z.read('CORRECTED_RAW_EPISODE_EVALUATIONS.csv').decode())))
    z4=zipfile.ZipFile(h4); m=json.loads(z4.read(next(n for n in z4.namelist() if n.endswith('/ARCHIVED_REWARD_MAPPING.json'))))
    groups=collections.defaultdict(list)
    for r in rows: groups[r['candidate_id'],int(r['fidelity'])].append(r)
    result=[]
    for c in sorted({c for c,f in groups}):
        terms={t['component'] for t in m[c]['components']}
        for lo,hi in [(50000,100000),(150000,200000),(250000,300000)]:
            a,b=summary(groups[c,lo]),summary(groups[c,hi]); result.append(dict(candidate=c,from_steps=lo,to_steps=hi,case_match=a['cases']==b['cases'],goal_term_present=bool(terms&GOAL_TERMS),clean_before=a['clean'],clean_after=b['clean'],unsafe_before=a['unsafe'],unsafe_after=b['unsafe'],safe_timeout_before=a['safe_timeout'],safe_timeout_after=b['safe_timeout'],negative_safe_timeout_before=a['negative_safe_timeout'],negative_safe_timeout_after=b['negative_safe_timeout'],median_progress_before=a['median_progress'],median_progress_after=b['median_progress'],decision=decide(a,b,terms),status='POST_HOC_DESCRIPTIVE_NOT_CALIBRATION'))
    with out.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
    print('rows',len(rows),'decision windows',len(result));print(collections.Counter(r['decision'] for r in result));
    for r in result:
        if r['candidate']=='IV_C' or r['to_steps']==100000: print(r['candidate'],r['from_steps'],r['to_steps'],r['decision'],round(r['median_progress_after']-r['median_progress_before'],3))
if __name__=='__main__':main()
