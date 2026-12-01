#!/usr/bin/env python3
"""One real radio/OMNeT file transfer measurement; requires prepared flight overlay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from report_file_downlink import report
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
NOS=ROOT/'live_ot/nos3/nos3.sh'
GSW='/home/nos3/nos3/gsw/cosmos'
EVENTS=ROOT/'live_ot/runtime/cosmos-outputs/tmp/testbed-cfdp.jsonl'


def ruby(code, *args):
    return subprocess.run(['docker','exec','-u',f'{os.getuid()}:{os.getgid()}','-e','LANG=C.UTF-8','-w',GSW,'jn-gsw','ruby','-e',"require 'cosmos'; require 'cosmos/script'; "+code,'--',*map(str,args)],capture_output=True,text=True,check=True,timeout=30).stdout

def command(text):
    return ruby('cmd(ARGV[0])',text)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path);p.add_argument('--cohort',type=Path,required=True);p.add_argument('--flight-overlay',type=Path,required=True)
    p.add_argument('--condition',choices=('normal','unprotected','protected'),required=True)
    p.add_argument('--burst',type=int,default=0);p.add_argument('--interval',type=int,default=10);p.add_argument('--deadline',type=float,default=60)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    if not 0<=a.burst<=1000 or not 1<=a.interval<=100 or a.deadline<=0:raise ValueError('invalid exposure')
    manifest=json.loads((a.cohort/'manifest.json').read_text());shutil.copy2(a.cohort/'manifest.json',out/'manifest.json')
    shutil.copy2(a.flight_overlay/'setup.json',out/'flight-setup.json')
    (out/'received').mkdir()
    prefix=f'/tmp/nos3/dl{time.time_ns()%1000000000}/';Path(prefix).mkdir()
    # A successful command API call is not proof of an established radio path.
    ready=False
    for attempt in range(6):
        before=int(ruby("puts get_interface_info('RADIO')[5]").strip().splitlines()[-1])
        command("CFS_RADIO TO_ENABLE_OUTPUT with DEST_IP 'radio-sim', DEST_PORT 5011")
        command('CFS_RADIO TO_RESUME_OUTPUT')
        time.sleep(3)
        after=int(ruby("puts get_interface_info('RADIO')[5]").strip().splitlines()[-1])
        if after>before:
            ready=True
            break
    if not ready:raise RuntimeError('radio preflight failed: no new ground telemetry')
    command('CFS_RADIO TO_ADD_TBL_ENTRY with MSGID 2544, PRIORITY 0, RELIABILITY 0, MSGLIMIT 32, ROUTEMASK 65535, PADDING 0, GROUPDATA 33554433, FLAG 0, STATE 1')
    time.sleep(3)
    commands=[f"CFS_RADIO CF_TX_FILE with CLASS 1, KEEP 1, CHAN_NUM 0, PRIORITY 1, DEST_ID 21, SRCFILENAME '/data/downlink/{f['name']}', DSTFILENAME '{prefix}{i}.ds'" for i,f in enumerate(manifest['files'])]
    run=dict(condition=a.condition,burst=a.burst,interval_ticks=a.interval,deadline_s=a.deadline,
             destination_prefix=prefix,start_monotonic_s=time.monotonic(),saved_verified_s={},
             commands=commands,ground_class=2,start_wall_unix_s=time.time(),sim_run=(ROOT/'live_ot/results/LATEST').read_text().strip())
    (out/'run.json').write_text(json.dumps(run,indent=2))
    shutil.copy2(ROOT/'live_ot/runtime/scenario.json',out/'scenario.json')
    # Same command order for all arms. Attack is commanded immediately before file requests.
    code="require 'json'; values=JSON.parse(ARGV[0]); values.each { |v| cmd(v); sleep 0.1 }"
    batch=[]
    if a.burst:batch.append(f'ATTACK_RADIO ATTACK_SET_LOAD_CC with INTERVAL_TICKS {a.interval}, BURST {a.burst}')
    batch+=commands
    (out/'commands.log').write_text(ruby(code,json.dumps(batch)))
    while time.monotonic()-run['start_monotonic_s']<a.deadline:
        for i,f in enumerate(manifest['files']):
            source=Path(prefix)/f'{i}.ds'
            if f['name'] in run['saved_verified_s'] or not source.is_file():continue
            data=source.read_bytes()
            if hashlib.sha256(data).hexdigest()==f['sha256']:
                run['saved_verified_s'][f['name']]=time.monotonic()-run['start_monotonic_s']
                (out/'received'/f['name']).write_bytes(data)
        time.sleep(.1)
    if a.burst:
        # End of a fixed exposure, not a defense action.
        (out/'stop-command.log').write_text(command('ATTACK_RADIO ATTACK_STOP_LOAD_CC'))
        time.sleep(2)
    run['end_monotonic_s']=time.monotonic();(out/'run.json').write_text(json.dumps(run,indent=2)+'\n')
    shutil.copy2(EVENTS,out/'ground-events.jsonl')
    for name in ('tm_guard.jsonl','attack_load_stats.jsonl'):
        f=a.flight_overlay/'cf'/name
        if f.exists():shutil.copy2(f,out/name)
    with (out/'cfs.log').open('w') as log:subprocess.run(['docker','logs','sc01_nos_fsw'],stdout=log,stderr=subprocess.STDOUT,check=True)
    maps=subprocess.run(['docker','exec','sc01_nos_fsw','sh','-c','p=$(pgrep core-cpu1 | head -1); cat /proc/$p/maps'],capture_output=True,text=True,check=True).stdout
    (out/'maps.txt').write_text(maps)
    print(json.dumps(report(out),indent=2))

if __name__=='__main__':main()
