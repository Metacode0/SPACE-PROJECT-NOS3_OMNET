#!/usr/bin/env python3
"""Real cFS message handling with controlled NAV/MGR inputs; no orbit/CFDP claim."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
NOS=Path('/home/nos3/nos3')

def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--bias',type=int,choices=(0,5,15,30),default=30);p.add_argument('--defend',type=int,choices=(0,1),default=0);p.add_argument('--comparison',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 for source,name in [(a.artifacts/f'adcs-science-{a.bias}.so','generic_adcs.so'),(a.artifacts/'trigger-onboard.so','trigger.so'),(a.artifacts/'fixture.so','fixture.so'),(ROOT/'live_ot/results/defense-attack-build2/attack-v2.so','attack.so')]:shutil.copy2(source,out/name)
 if a.comparison:
  shutil.copy2(a.artifacts/'adcs-science-0.so',out/'adcs-trusted.so')
  shutil.copy2(ROOT/'live_ot/results/defense-adcs-guard-build5/adcs_guard.so',out/'adcs_guard.so')
 script=f'''set -euo pipefail
cpu={NOS}/fsw/build/exe/cpu1
sim={NOS}/sims/build/bin
mkdir -p /tmp/cpu/cf /tmp/simulator
cp "$cpu/core-cpu1" /tmp/cpu/
cp -r "$cpu/data" /tmp/cpu/
cp "$cpu/cf/"*.{{tbl,txt}} /tmp/cpu/cf/
for mod in hwlib cryptolib io_lib sch; do cp "$cpu/cf/$mod.so" /tmp/cpu/cf/; done
cp /evidence/{{generic_adcs,trigger,attack,fixture}}.so /tmp/cpu/cf/
awk -F, '/^!/ {{exit}} {{name=$2; gsub(/ /,"",name); if(name ~ /^(hwlib|cryptolib|io_lib|sch|generic_adcs)$/) print}}' "$cpu/cf/cfe_es_startup.scr" > /tmp/cpu/cf/cfe_es_startup.scr
cat >> /tmp/cpu/cf/cfe_es_startup.scr <<'END'
CFE_APP, attack, ATTACK_AppMain, ATTACK, 91, 32768, 0x0, 0;
CFE_APP, trigger, TRIGGER_AppMain, TRIGGER, 90, 32768, 0x0, 0;
CFE_APP, fixture, GateFixtureMain, FIXTURE, 75, 32768, 0x0, 0;
!
END
for log in science_gate onboard_trigger attack_load_stats; do ln -s /evidence/$log.jsonl /tmp/cpu/cf/$log.jsonl; done
echo '34.43 127.53 8 10 5' > /tmp/cpu/cf/onboard_trigger.cfg
cp /tmp/cpu/cf/cfe_es_startup.scr /evidence/startup.scr
cp "$sim/sim_log_config.xml" /tmp/simulator/
cd /tmp/simulator
sleep 80 | /usr/bin/nos_engine_server_standalone -f "$sim/nos_engine_server_config.json" > /evidence/engine.log 2>&1 &
sleep 1
(cd /tmp/cpu && exec ./core-cpu1 -R PO > /evidence/cfs.log 2>&1) &
core=$!
sleep 1
TERM=xterm script -qec "$sim/nos3-single-simulator -f /dtwin/nos3-simulator.xml time" /dev/null > /evidence/time.log 2>&1 &
for ((i=0;i<65;i++)); do
 cat /proc/$core/maps > /evidence/maps.txt || exit 2
 [[ -f /evidence/done ]] && exit 0
 sleep 1
done
exit 3
'''
 if a.comparison:
  script=script.replace('cp /evidence/{generic_adcs,trigger,attack,fixture}.so /tmp/cpu/cf/', 'cp /evidence/{generic_adcs,fixture,adcs_guard,adcs-trusted}.so /tmp/cpu/cf/')
  script=script.replace('CFE_APP, attack, ATTACK_AppMain, ATTACK, 91, 32768, 0x0, 0;\nCFE_APP, trigger, TRIGGER_AppMain, TRIGGER, 90, 32768, 0x0, 0;', 'CFE_APP, adcs_guard, ADCS_GuardMain, ADCS_GUARD, 77, 32768, 0x0, 0;')
  script=script.replace('for log in science_gate onboard_trigger attack_load_stats;', 'for log in science_gate onboard_trigger attack_load_stats adcs_guard;')
  script=script.replace('cd /tmp/simulator',f'echo {a.defend} > /tmp/cpu/cf/adcs_guard.cfg\nexport ADCS_COMPARISON=1\ncd /tmp/simulator')
 (out/'boot.sh').write_text(script)
 args=['docker','run','--rm','--network','none','--user',f'{os.getuid()}:{os.getgid()}','-v',f'{NOS}:{NOS}:ro','-v',f'{out}:/evidence','-v',f'{ROOT}/live_ot/runtime/nos3:/dtwin:ro','-e','GCOV_PREFIX=/tmp/gcov','--sysctl','fs.mqueue.msg_max=10000','--ulimit','rtprio=99','--cap-add','SYS_NICE']
 for host in ('nos-engine-server','sc01-nos-engine-server','fortytwo','nos-fsw'):args+=['--add-host',f'{host}:127.0.0.1']
 with (out/'run.log').open('w') as f:r=subprocess.run([*args,'ivvitc/nos3-64:20251107','bash','/evidence/boot.sh'],stdout=f,stderr=subprocess.STDOUT,timeout=80)
 def events(name):
  f=out/name;return [json.loads(s) for s in f.read_text().splitlines() if s] if f.exists() else []
 if a.comparison:
  obs=[e for e in events('fixture.jsonl') if e.get('valid') and isinstance(e.get('residual_deg'),(int,float))]
  guard=events('adcs_guard.jsonl');alarms=[e for e in guard if e['event']=='inconsistency_alarm'];reloads=[e for e in guard if e['event']=='reload_requested'];confirmed=[e for e in guard if e['event']=='normal_mode_target_confirmed']
  begin=events('fixture.jsonl')[0]['monotonic_s'];last=[e['residual_deg'] for e in obs if e['elapsed_s']>=35];peak=max((e['residual_deg'] for e in obs),default=None)
  expected=0 if a.defend or not a.bias else a.bias
  checks={'completed':r.returncode==0,'final_residual':bool(last) and all(abs(x-expected)<.01 for x in last),'peak_residual':peak is not None and abs(peak-a.bias)<.01,'alarm':bool(alarms)==bool(a.bias),'reload':bool(reloads)==bool(a.bias and a.defend),'confirmation':bool(confirmed)==bool(a.bias and a.defend)}
  result={'scope':'real_cFS_controlled_sensor_MGR_fixture_NOT_physical_attitude_or_OMNeT','bias_deg':a.bias,'defend':a.defend,'checks':checks,'passed':all(checks.values()),'peak_sensor_residual_deg':peak,'last10s_mean_sensor_residual_deg':sum(last)/len(last) if last else None,'final_samples':len(last),'alarm_from_science_activation_s':alarms[0]['monotonic_s']-begin-6 if alarms else None,'normal_confirmation_from_science_activation_s':confirmed[0]['monotonic_s']-begin-6 if confirmed else None,'events':[e for e in guard if e['event']!='observation']}
  (out/'result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result));raise SystemExit(0 if result['passed'] else 1)
 observations=[e for e in events('fixture.jsonl') if e['event']=='observation' and e['valid']]
 groups={name:[e['residual_deg'] for e in observations if lo<e['elapsed_s']<hi] for name,lo,hi in [('safe',1,2.8),('science_not_in_region',4,5.8),('science_in_region',7,11.8),('stale_mgr',40,41),('returned_safe',44,46)]}
 checks={k:bool(v) and all(isinstance(x,(int,float)) for x in v) and (all(abs(x-30)<.01 for x in v) if k=='science_in_region' else all(abs(x)<.01 for x in v)) for k,v in groups.items()}
 commands=[e for e in events('onboard_trigger.jsonl') if e['event']=='onboard_load_command']
 started=[e for e in events('attack_load_stats.jsonl') if e['event']=='first_burst']
 checks['exactly_one_onboard_command']=len(commands)==1 and commands[0]['elevation_deg']>=8 and commands[0]['transmit_status']==0
 checks['attack_received_command']=len(started)==1
 first=events('fixture.jsonl');t0=next((e['monotonic_s'] for e in first if e['event']=='start'),None)
 checks['no_early_trigger']=bool(commands and t0 is not None and 9<=commands[0]['monotonic_s']-t0<10)
 result={'scope':'real_cFS_controlled_NAV_and_MGR_input_fixture_not_live_orbit_not_OMNeT','returncode':r.returncode,'checks':checks,'phase_residuals':{k:{'samples':len(v),'min':min(v) if v and all(isinstance(x,(int,float)) for x in v) else None,'max':max(v) if v and all(isinstance(x,(int,float)) for x in v) else None} for k,v in groups.items()},'gate_events':events('science_gate.jsonl'),'commands':commands}
 result['passed']=r.returncode==0 and all(checks.values());(out/'result.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
 if not result['passed']:raise SystemExit(1)
if __name__=='__main__':main()
