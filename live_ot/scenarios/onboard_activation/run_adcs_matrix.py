"""Sequential fresh-process repeats, controlled sensor inputs only."""
import subprocess,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[3]
out=root/'live_ot/results/onboard-adcs-matrix';out.mkdir(exist_ok=False)
rows=[]
for repeat in (1,2):
 for bias,defend in [(0,1)]+[(b,d) for b in (5,15,30) for d in (0,1)]:
  case=out/f'r{repeat}-b{bias}-d{defend}'
  args=[sys.executable,str(Path(__file__).with_name('run_fixture.py')),str(case),'--artifacts',str(root/'live_ot/results/onboard-activation-build7'),'--bias',str(bias),'--defend',str(defend),'--comparison']
  with (out/'runner.log').open('a') as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT)
  rows.append(dict(repeat=repeat,bias=bias,defend=defend,returncode=r.returncode,case=str(case)))
  (out/'progress.json').write_text(json.dumps(rows,indent=2))
  print(rows[-1],flush=True)
  if r.returncode:raise SystemExit(r.returncode)
