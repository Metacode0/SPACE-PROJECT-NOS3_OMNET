"""Continue unstarted cases after retaining the initial timestamp-audit failure."""
import concurrent.futures,json,shutil,subprocess,sys,time
from pathlib import Path
from report import assess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];OUT=ROOT/'live_ot/results/closed-loop-final-matrix'
for name in ('progress.json','execution.json'):
 backup=OUT/('initial_'+name)
 if not backup.exists():shutil.copy2(OUT/name,backup)
plan=json.loads((OUT/'plan.json').read_text())['cases'];results=[];pending=[]
for rep,bias,defend in plan:
 case=OUT/f'r{rep}-b{bias}-d{defend}'
 if (case/'execution.json').exists():
  result=assess(case);assert result['valid_measurement'],case
  results.append(dict(repeat=rep,bias=bias,defend=defend,case=str(case),returncode=0,summary=result))
 else:
  assert not case.exists(),'Partial directory requires manual audit: '+str(case)
  pending.append((rep,bias,defend))
(OUT/'progress.json').write_text(json.dumps(results,indent=2))
def run(item):
 rep,bias,defend=item;case=OUT/f'r{rep}-b{bias}-d{defend}'
 with (OUT/f'{case.name}.log').open('w') as f:r=subprocess.run([sys.executable,HERE/'run.py',case,'--bias',str(bias),'--defend',str(defend),'--duration','300'],stdout=f,stderr=subprocess.STDOUT)
 result=dict(repeat=rep,bias=bias,defend=defend,case=str(case),returncode=r.returncode)
 if r.returncode==0:
  try:result['summary']=assess(case)
  except Exception as e:result['assessment_error']=repr(e)
 return result
start=time.monotonic()
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 futures=[pool.submit(run,item) for item in pending]
 for future in concurrent.futures.as_completed(futures):
  if future.cancelled():continue
  r=future.result();results.append(r);(OUT/'progress.json').write_text(json.dumps(results,indent=2))
  print({k:v for k,v in r.items() if k!='summary'},flush=True)
  if r['returncode'] or not r.get('summary',{}).get('valid_measurement'):
   for f in futures:f.cancel()
(OUT/'execution.json').write_text(json.dumps(dict(initial_execution='initial_execution.json',resume_wall_s=time.monotonic()-start,completed=len(results),valid=sum(r.get('summary',{}).get('valid_measurement',False) for r in results),timestamp_policy='raw nondecreasing timestamps retained, zero-duration segments add no time, reject backwards time and ambiguous threshold duplicates'),indent=2))
if len(results)!=14 or not all(r.get('summary',{}).get('valid_measurement') for r in results):raise SystemExit(1)
