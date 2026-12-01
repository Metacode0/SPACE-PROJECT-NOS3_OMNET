"""Two fresh-process repeats of actual cFS/NOS3/42 physical closed-loop cases."""
import concurrent.futures,json,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
from report import assess
out=ROOT/'live_ot/results/closed-loop-final-matrix';out.mkdir(exist_ok=False)
plan=[(rep,b,d) for rep in (1,2) for b,d in [(0,1)]+[(b,d) for b in (5,15,30) for d in ((0,1) if rep==1 else (1,0))]]
(out/'plan.json').write_text(json.dumps(dict(repeats=2,conditions=7,duration_sim_s=300,parallel_isolated_cases=3,time_mode='NOS3 real-time driver 1x',science_request_after_baseline_s=120,baseline_preconditioning_after_start_s=25,cases=plan),indent=2))
start=time.monotonic()
def run(item):
 rep,bias,defend=item;case=out/f'r{rep}-b{bias}-d{defend}'
 with (out/f'{case.name}.log').open('w') as f:
  r=subprocess.run([sys.executable,HERE/'run.py',case,'--bias',str(bias),'--defend',str(defend),'--duration','300'],stdout=f,stderr=subprocess.STDOUT)
 result={'repeat':rep,'bias':bias,'defend':defend,'case':str(case),'returncode':r.returncode}
 if r.returncode==0:
  try:result['summary']=assess(case)
  except Exception as e:result['assessment_error']=repr(e)
 return result
results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 futures=[pool.submit(run,item) for item in plan]
 for future in concurrent.futures.as_completed(futures):
  if future.cancelled():continue
  result=future.result();results.append(result)
  (out/'progress.json').write_text(json.dumps(results,indent=2))
  print({k:v for k,v in result.items() if k!='summary'},flush=True)
  if result['returncode'] or not result.get('summary',{}).get('valid_measurement'):
   print('Measurement validation failed; cancelling queued cases; active cases finish and retain evidence.',flush=True)
   for pending in futures:pending.cancel()
(out/'execution.json').write_text(json.dumps(dict(wall_s=time.monotonic()-start,completed=len(results),valid=sum(r.get('summary',{}).get('valid_measurement',False) for r in results)),indent=2))
if len(results)!=14 or not all(r.get('summary',{}).get('valid_measurement') for r in results):raise SystemExit(1)
