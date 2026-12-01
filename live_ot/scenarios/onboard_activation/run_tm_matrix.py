"""Fixed 60s local CFDP Class 1 exposure, two independent repeats."""
import subprocess,json,sys
from pathlib import Path
from report_tm_file import report
root=Path(__file__).resolve().parents[3]
out=root/'live_ot/results/onboard-tm-file-matrix';out.mkdir(exist_ok=False)
rows=[]
for repeat in (1,2):
 for burst,defend in [(0,1)]+[(b,d) for b in (5,20,100) for d in ((0,1) if repeat==1 else (1,0))]:
  case=out/f'r{repeat}-b{burst}-d{defend}'
  args=[sys.executable,str(Path(__file__).with_name('run_tm_file.py')),str(case),'--to',str(root/'live_ot/results/defense-to-build2/to-guard.so'),'--attack',str(root/'live_ot/results/defense-attack-build2/attack-v2.so'),'--burst',str(burst),'--defend',str(defend)]
  with (out/'runner.log').open('a') as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT)
  summary=report(case) if r.returncode==0 else {}
  rows.append(dict(repeat=repeat,burst=burst,defend=defend,returncode=r.returncode,case=str(case),summary=summary))
  (out/'progress.json').write_text(json.dumps(rows,indent=2))
  print({k:v for k,v in rows[-1].items() if k!='summary'},flush=True)
  if r.returncode or not summary['valid_measurement']:raise SystemExit(1)
