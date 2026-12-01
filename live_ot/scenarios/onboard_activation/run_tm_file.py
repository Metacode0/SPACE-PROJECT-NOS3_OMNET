#!/usr/bin/env python3
"""Run actual ATTACK+guarded TO inside cFS; scope is local integration only."""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import time
HERE=Path(__file__).resolve().parent
NOS=Path('/home/nos3/nos3')
def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--to',type=Path);p.add_argument('--attack',type=Path);p.add_argument('--burst',type=int,default=100);p.add_argument('--defend',type=int,default=1);p.add_argument('--inside',action='store_true');a=p.parse_args()
    out=a.output.resolve()
    if a.inside:
        includes=[];defines=[]
        for app in ('generic_adcs/fsw/cfs','to','attack/fsw/cfs','novatel_oem615/fsw/cfs','cf'):
            name=app.split('/')[0]
            flags,=(NOS/'fsw/build').glob('*/default_cpu1/apps/'+app+'/CMakeFiles/'+name+'.dir/flags.make')
            opts=dict(s.split(' = ',1) for s in flags.read_text().splitlines() if ' = ' in s)
            includes+=shlex.split(opts['C_INCLUDES']);defines+=shlex.split(opts['C_DEFINES'])
        subprocess.run(['gcc',*sorted(set(includes)),*sorted(set(defines)),'-Wall','-Werror','-shared','-fPIC',HERE/'tm_file_fixture.c','-o',out/'tm_driver.so'],check=True);return
    out.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(a.to,out/'to.so');shutil.copyfile(a.attack,out/'attack.so')
    shutil.copyfile(HERE.parents[1]/'results/onboard-activation-build7/trigger-onboard.so',out/'trigger.so')
    shutil.copyfile(HERE.parents[1]/'results/file-downlink-final-cohort/dt2000001002228.ds',out/'mission.ds')
    base=['docker','run','--rm','--network','none','--user',f'{os.getuid()}:{os.getgid()}','-v',f'{NOS}:{NOS}:ro','-v',f'{HERE}:/defense:ro','-v',f'{out}:/evidence','-v',f'{HERE.parents[1]/"runtime/nos3"}:/dtwin:ro','-e','GCOV_PREFIX=/tmp/gcov','-e',f'TM_BURST={a.burst}']
    image='ivvitc/nos3-64:20251107'
    with (out/'build.log').open('w') as log:subprocess.run([*base,image,'python3','/defense/run_tm_file.py','/evidence','--inside'],stdout=log,stderr=subprocess.STDOUT,check=True)
    trigger_entry="echo 'CFE_APP, trigger, TRIGGER_AppMain, TRIGGER, 90, 32768, 0x0, 0;' >> /tmp/cpu/cf/cfe_es_startup.scr" if a.burst else ''
    script=f'''set -euo pipefail
cpu={NOS}/fsw/build/exe/cpu1
sim={NOS}/sims/build/bin
mkdir -p /tmp/cpu/cf /tmp/simulator
cp "$cpu/core-cpu1" /tmp/cpu/
cp -r "$cpu/data" /tmp/cpu/
cp "$cpu/cf/"*.{{tbl,txt}} /tmp/cpu/cf/
for mod in hwlib cryptolib io_lib sch cf; do cp "$cpu/cf/$mod.so" /tmp/cpu/cf/; done
cp /evidence/{{to,attack,tm_driver,trigger}}.so /tmp/cpu/cf/
cp /evidence/mission.ds /tmp/cpu/cf/
echo "34.43 127.53 8 10 {max(1,a.burst)}" > /tmp/cpu/cf/onboard_trigger.cfg
mkdir -p /tmp/cpu/cf/tmp
awk -F, '/^!/ {{exit}} {{name=$2; gsub(/ /,"",name); if(name ~ /^(hwlib|cryptolib|io_lib|sch|to|cf)$/) print}}' "$cpu/cf/cfe_es_startup.scr" > /tmp/cpu/cf/cfe_es_startup.scr
echo 'CFE_APP, attack, ATTACK_AppMain, ATTACK, 91, 32768, 0x0, 0;' >> /tmp/cpu/cf/cfe_es_startup.scr
echo 'CFE_APP, tm_driver, TM_DriverMain, TM_DRIVER, 75, 32768, 0x0, 0;' >> /tmp/cpu/cf/cfe_es_startup.scr
{trigger_entry}
echo '!' >> /tmp/cpu/cf/cfe_es_startup.scr
echo '{a.defend} 09f0 50' > /tmp/cpu/cf/tm_guard.cfg
ln -s /evidence/onboard_trigger.jsonl /tmp/cpu/cf/onboard_trigger.jsonl
ln -s /evidence/tm_guard.jsonl /tmp/cpu/cf/tm_guard.jsonl
ln -s /evidence/attack_load_stats.jsonl /tmp/cpu/cf/attack_load_stats.jsonl
cp /tmp/cpu/cf/cfe_es_startup.scr /evidence/startup.scr
cp "$sim/sim_log_config.xml" /tmp/simulator/
cd /tmp/simulator
sleep 100 | /usr/bin/nos_engine_server_standalone -f "$sim/nos_engine_server_config.json" > /evidence/engine.log 2>&1 &
sleep 1
python3 /defense/capture_udp.py /evidence/udp-frames.jsonl &
(cd /tmp/cpu && exec ./core-cpu1 -R PO > /evidence/cfs.log 2>&1) &
core=$!
sleep 1
TERM=xterm script -qec "$sim/nos3-single-simulator -f /dtwin/nos3-simulator.xml time" /dev/null > /evidence/time.log 2>&1 &
for ((i=0;i<85;i++)); do
  cat /proc/$core/maps > /evidence/maps.txt || exit 2
  [[ -f /evidence/driver.done ]] && exit 0
  sleep 1
done
exit 3
'''
    (out/'boot.sh').write_text(script)
    args=[*base,'--sysctl','fs.mqueue.msg_max=10000','--ulimit','rtprio=99','--cap-add','SYS_NICE']
    for host in ('nos-engine-server','sc01-nos-engine-server','fortytwo','nos-fsw'):args+=['--add-host',f'{host}:127.0.0.1']
    start=time.monotonic()
    with (out/'run.log').open('w') as log:r=subprocess.run([*args,image,'bash','/evidence/boot.sh'],stdout=log,stderr=subprocess.STDOUT,timeout=100)
    (out/'execution.json').write_text(json.dumps({'returncode':r.returncode,'wall_s':time.monotonic()-start,'burst':a.burst,'defend':a.defend,'scope':'real_cFS_CF_Class1_TO_local_UDP_controlled_NAV_no_OMNeT_no_radio','file_bytes':119054,'exposure_s':60},indent=2))
    if r.returncode:raise SystemExit(r.returncode)
if __name__=='__main__':main()
