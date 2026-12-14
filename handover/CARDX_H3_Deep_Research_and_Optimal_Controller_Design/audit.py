"""Read-only local provenance inventory. Output only to this package."""
from pathlib import Path
import csv, subprocess, hashlib
P=Path(__file__).resolve().parent
R=P.parents[1]
U=R.parent/'cardx_upstream'
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def git(repo,*args):
    return subprocess.check_output(['git','--no-optional-locks','-C',str(repo),*args],text=True).strip()
def write(name,rows):
    with (P/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
if __name__=='__main__':
    data=list(csv.DictReader((U/'REPOSITORY_INDEX.csv').open(encoding='utf-8-sig')))
    for row in data:
        d=Path(row['local_absolute_path'])
        head=status='NO_LOCAL_CLONE'
        if d.is_absolute() and d.parent==U and (d/'.git').exists():
            head=git(d,'rev-parse','HEAD')
            status='MATCH' if head==row['recorded_commit_sha'] else 'MISMATCH'
            if git(d,'status','--porcelain'): status+=' DIRTY'
        row.update(observed_head=head,pin_check=status)
    write('02_UPSTREAM_REPOSITORY_INVENTORY.csv',data)
    from collections import Counter
    print(Counter(r['pin_check'] for r in data))
    files=[R/'AGENTS.md',U/'REPOSITORY_INDEX.csv',R.parent/'Jiras/JRAS-live-preflight/source/MANIFEST.json',R.parent/'card-v1.0/docs/cleanup_audit/RESEARCH_ASSET_MANIFEST.csv']
    for pattern in ['src/cardx/h2/*.py','src/cardx/experience/*.py','src/cardx/*.py','research/master_plan/*.*','research/master_plan/references/CARDX*.md','scripts/run_h2_shared_50k_calibration.py','handover/CARDX_H1*/SHA256_MANIFEST.json','handover/CARDX_H2*/SHA256_MANIFEST.json','handover/CARDX_Independent*/SHA256_MANIFEST.json','runs/h2/calibration/h2-shared-50k-cal-v1/candidates/R_?/evaluation/*.json']:
        files.extend(R.glob(pattern))
    for f in ['Chapter_01_v1.0.docx','Chapter_01_v1.0.pdf','Literature_Review_v1.0.md']:
        files.append(R.parent.parent/f)
    for f in ['ORSO/src/train_orso_budget.py','ORSO/src/config/config.yaml','LaRes/LaRes_from_scratch.py','LaRes/LaRes_with_init.py','LaRes/run.sh','Hyperband/hyperband_alg.py','Rising-Bandits-BAI/agent/agent.py','Stochastic-Rising-Bandits/src/algorithms/R_ed_UCB.py','Confidence-Sequences/src/confseq/uniform_boundaries.h','RLiable/rliable/library.py']:
        files.append(U/f)
    write('A1_INPUT_SHA256.csv',[dict(path=p.as_posix(),sha256=digest(p)) for p in sorted(set(files)) if p.is_file()])
