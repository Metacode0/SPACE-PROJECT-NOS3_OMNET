#!/usr/bin/env python3
"""Isolated real cFS/NOS3/42 smoke test of the guard (no OMNeT/CFDP claim)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
HERE=Path(__file__).resolve().parent
NOS=Path('/home/nos3/nos3')
def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--bias',type=int,choices=(0,5,15,30),default=30);p.add_argument('--defend',type=int,choices=(0,1),default=1);p.add_argument('--duration',type=int,default=60);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);art=a.artifacts.resolve()
    for src,name in [(art/f'adcs-{a.bias}.so','generic_adcs.so'),(art/'adcs-0.so','adcs-trusted.so'),(art/'adcs_guard.so','adcs_guard.so')]:shutil.copyfile(src,out/name)
    image='ivvitc/nos3-64:20251107';bench=HERE.parent/'star_tracker'
    base=['docker','run','--rm','--network','none','--user',f'{os.getuid()}:{os.getgid()}','-v',f'{NOS}:{NOS}:ro','-v',f'{bench}:/bench:ro','-v',f'{out}:/evidence','-e','GCOV_PREFIX=/tmp/gcov']
    with (out/'build.log').open('w') as log:subprocess.run([*base,image,'python3','/bench/build.py',str(NOS),'/evidence'],stdout=log,stderr=subprocess.STDOUT,check=True)
    script=(bench/'capture.sh').read_text()
    script=script.replace('cp /evidence/generic_adcs.so /tmp/cpu/cf/',
       'cp /evidence/{generic_adcs,adcs_guard,adcs-trusted}.so /tmp/cpu/cf/\n'
       f'echo {a.defend} > /tmp/cpu/cf/adcs_guard.cfg\n'
       'ln -s /evidence/adcs_guard.jsonl /tmp/cpu/cf/adcs_guard.jsonl')
    script=script.replace("echo '!' >> /tmp/cpu/cf/cfe_es_startup.scr", "echo 'CFE_APP, adcs_guard, ADCS_GuardMain, ADCS_GUARD, 77, 32768, 0x0, 0;' >> /tmp/cpu/cf/cfe_es_startup.scr\necho '!' >> /tmp/cpu/cf/cfe_es_startup.scr")
    script=script.replace('50.0/',f'{a.duration}.0/').replace('sleep 120 |','sleep 300 |').replace('attempt<80','attempt<240')
    # Preserve module maps across reload and identify the guard in the same process.
    script=script.replace('    sleep 1\ndone','    cat /proc/$core/maps >> /evidence/maps-history.txt || true\n    sleep 1\ndone')
    (out/'capture-guard.sh').write_text(script)
    args=[*base,'--sysctl','fs.mqueue.msg_max=10000','--ulimit','rtprio=99','--cap-add','SYS_NICE','-v','/home/nos3/.nos3/42:/sim42:ro','-v',f'{HERE.parents[1]/"runtime/nos3"}:/dtwin:ro','-e','ST_BENCH_MODE=inertial','-e',f'NOS3_DIR={NOS}','-e','SIM42=/sim42']
    for host in ('nos-engine-server','sc01-nos-engine-server','fortytwo','nos-fsw'):args+=['--add-host',f'{host}:127.0.0.1']
    start=time.monotonic()
    with (out/'run.log').open('w') as log:r=subprocess.run([*args,image,'bash','/evidence/capture-guard.sh'],stdout=log,stderr=subprocess.STDOUT,timeout=300)
    events=[json.loads(s) for s in (out/'adcs_guard.jsonl').read_text().splitlines()] if (out/'adcs_guard.jsonl').exists() else []
    maps=(out/'maps-history.txt').read_text() if (out/'maps-history.txt').exists() else ''
    result={'returncode':r.returncode,'scope':'isolated_live_cFS_NOS3_42_no_OMNeT_no_CFDP','bias_deg':a.bias,'defend':a.defend,'wall_s':time.monotonic()-start,'guard_mapped':'/adcs_guard.so' in maps,'normal_mapped':'/adcs-trusted.so' in maps,'events':[e for e in events if e['event']!='observation'],'observation_count':sum(e['event']=='observation' for e in events),'valid_observations':sum(e.get('valid',0)>0 for e in events),'sha256':{n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in ('generic_adcs.so','adcs-trusted.so','adcs_guard.so')}}
    alarm=any(e['event']=='inconsistency_alarm' for e in events)
    confirmed=any(e['event']=='normal_mode_target_confirmed' for e in events)
    passed=r.returncode==0 and result['guard_mapped'] and result['valid_observations']>10
    passed=passed and (not alarm if a.bias==0 else alarm)
    if a.bias and a.defend:passed=passed and result['normal_mapped'] and confirmed
    if not a.defend:passed=passed and not any(e['event']=='reload_requested' for e in events)
    result.update(status='PASS_COMPONENT_INTEGRATION' if passed else 'FAIL_OR_INCOMPLETE',physical_recovery_assessed=False,normal_mode_target_confirmed=confirmed)
    (out/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False));print(json.dumps(result,indent=2))
    if not passed:raise SystemExit(1)
if __name__=='__main__':main()
