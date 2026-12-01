#!/usr/bin/env python3
"""Sequential real-time NOS3/OMNeT trials, same cohort and orbit start per run.

No FAST mode. Each case reboots the flight system and ground CFDP history. Failed
runs remain in place; this launcher stops instead of silently resubmitting them.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import time
from prepare_file_case import prepare
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]

def run(args, log, env=None, timeout=180):
    with log.open('w') as f:
        subprocess.run(list(map(str,args)),cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)

def stop_own_sim():
    # Never broad kill: only simulations tied to this repository's live_ot config.
    for f in Path('/proc').glob('[0-9]*/cmdline'):
        try:argv=f.read_bytes().split(b'\0')
        except (FileNotFoundError,PermissionError,ProcessLookupError):continue
        if argv and argv[0].split(b'/')[-1]==b'opp_run' and str(ROOT/'live_ot/simulations/omnetpp.ini').encode() in argv:
            pid=int(f.parent.name);os.kill(pid,signal.SIGINT)
            for _ in range(100):
                if not f.exists():break
                time.sleep(.1)
            else:raise RuntimeError('simulation did not stop')

def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--cohort',type=Path,required=True)
    p.add_argument('--repeats',type=int,default=3);p.add_argument('--bursts',type=int,nargs='+',default=[5,20,100]);p.add_argument('--deadline',type=float,default=30)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    cases=[]
    # Alternate protected/unprotected order to avoid a systematic order bias.
    for repeat in range(1,a.repeats+1):
        cases.append(dict(repeat=repeat,condition='normal',burst=0))
        for burst in a.bursts:
            for condition in (('unprotected','protected') if repeat%2 else ('protected','unprotected')):
                cases.append(dict(repeat=repeat,condition=condition,burst=burst))
    (out/'plan.json').write_text(json.dumps(dict(cases=cases,deadline_s=a.deadline,interval_ticks=10,orbit_start_s=200,realtime=True),indent=2))
    run([ROOT/'live_ot/scripts/run.sh','follow-stop'],out/'follow-stop.log')
    for case in cases:
        tag=f"r{case['repeat']}-{case['condition']}-b{case['burst']}"
        case_root=out/tag;case_root.mkdir()
        print(f'START {tag}',flush=True)
        stop_own_sim()
        overlay=case_root/'flight'
        prepare(overlay,case['condition']=='protected',a.cohort.resolve())
        env=os.environ.copy();env['NOS3_FSW_EXPERIMENT_DIR']=str(overlay)
        run([ROOT/'live_ot/nos3/nos3.sh','onboard-up'],case_root/'boot.log',env,180)
        run(['docker','restart','jn-gsw'],case_root/'ground-restart.log')
        run(['sudo', ROOT/'live_ot/simulations/generated/net-up.sh'],case_root/'network.log')
        env['LIVE_PASS_OFFSET']='200'
        with (case_root/'sim.log').open('w') as log:
            sim=subprocess.Popen([ROOT/'live_ot/scripts/run.sh','sim','Cmdenv'],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                time.sleep(8)
                if sim.poll() is not None:raise RuntimeError('simulation exited before trial')
                run(['python3',HERE/'run_file_downlink.py',case_root/'measurement','--cohort',a.cohort.resolve(),'--flight-overlay',overlay,
                     '--condition',case['condition'],'--burst',case['burst'],'--deadline',a.deadline],case_root/'measurement.log',timeout=a.deadline+100)
            finally:
                stop_own_sim();sim.wait(timeout=20)
        summary=json.loads((case_root/'measurement/summary.json').read_text())
        if not summary['measurement_valid']:raise RuntimeError(f'invalid measurement {tag}: {summary["measurement_errors"]}')
        print(f"DONE {tag}: {summary['reception_pct']:.2f}%",flush=True)
    (out/'complete.json').write_text(json.dumps({'cases':len(cases),'completed_at':time.time()},indent=2))

if __name__=='__main__':main()
