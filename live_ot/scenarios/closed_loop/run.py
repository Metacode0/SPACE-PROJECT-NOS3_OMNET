"""Actual cFS + NOS3 sensors/actuators + 42 closed loop, no ground/OMNeT claim."""
import argparse,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];NOS=Path('/home/nos3/nos3')
p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--bias',type=int,choices=(0,5,15,30),required=True);p.add_argument('--defend',type=int,choices=(0,1),required=True);p.add_argument('--duration',type=int,default=300);a=p.parse_args()
out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);art=ROOT/'live_ot/results/onboard-activation-build8'
for src,name in [(art/f'adcs-science-{a.bias}.so','generic_adcs.so'),(art/'adcs-science-0.so','adcs-trusted.so'),(ROOT/'live_ot/results/defense-adcs-guard-build5/adcs_guard.so','adcs_guard.so')]:shutil.copy2(src,out/name)
image='ivvitc/nos3-64:20251107'
base=['docker','run','--rm','--network','none','--user',f'{os.getuid()}:{os.getgid()}','-v',f'{NOS}:{NOS}:ro','-v',f'{HERE}:/bench:ro','-v',f'{out}:/evidence','-v','/home/nos3/.nos3/42:/sim42:ro','-v',f'{ROOT}/live_ot/runtime/nos3:/dtwin:ro','-e','GCOV_PREFIX=/tmp/gcov','-e',f'NOS3_DIR={NOS}','-e','SIM42=/sim42','-e','ST_BENCH_MODE=inertial']
with (out/'build.log').open('w') as f:subprocess.run([*base,image,'python3','/bench/build.py','/evidence'],stdout=f,stderr=subprocess.STDOUT,check=True)
s=(HERE.parent/'star_tracker/capture.sh').read_text()
s=s.replace('generic_eps mgr;', 'generic_eps mgr sc;').replace('generic_eps|mgr)$','generic_eps|mgr|sc)$')
s=s.replace('cp /evidence/generic_adcs.so /tmp/cpu/cf/',f'''cp /evidence/{{generic_adcs,adcs-trusted,adcs_guard}}.so /tmp/cpu/cf/
echo {a.defend} > /tmp/cpu/cf/adcs_guard.cfg
ln -s /evidence/adcs_guard.jsonl /tmp/cpu/cf/adcs_guard.jsonl
ln -s /evidence/science_gate.jsonl /tmp/cpu/cf/science_gate.jsonl''')
s=s.replace("echo '!' >> /tmp/cpu/cf/cfe_es_startup.scr", "echo 'CFE_APP, adcs_guard, ADCS_GuardMain, ADCS_GUARD, 77, 32768, 0x0, 0;' >> /tmp/cpu/cf/cfe_es_startup.scr\necho '!' >> /tmp/cpu/cf/cfe_es_startup.scr")
s=s.replace('ln -s "$SIM42"/{Model,World,42} /tmp/dynamics/', 'ln -s "$SIM42"/{Model,World} /tmp/dynamics/\ncp /evidence/42-observed /tmp/dynamics/42')
s=s.replace('50.0/',f'{a.duration}.0/').replace('sleep 120 |',f'sleep {a.duration+120} |').replace('attempt<80',f'attempt<{a.duration+100}')
anchor='cp /tmp/dynamics/NOS3InOut/{Inp_Sim,Inp_ScOutput,SC_NOS3}.txt /evidence/'
setup='''python3 - <<'CFG'
from pathlib import Path
p=Path('/tmp/dynamics/NOS3InOut/SC_NOS3.txt')
rows=p.read_text().splitlines()
for i,s in enumerate(rows):
 if '! Ang Vel wrt' in s:rows[i]='NQN ! Ang Vel wrt [NL], Att [QA] wrt [NLF]'
 elif '! Ang Vel (deg/sec)' in s:rows[i]='0 0 0 ! Ang Vel (deg/sec)'
 elif '! Quaternion' in s:rows[i]='0 0 0 1 ! Quaternion'
p.write_text('\\n'.join(rows)+'\\n')
CFG
'''
s=s.replace(anchor,setup+anchor)
s=s.replace('    sleep 1\ndone','    cat /proc/$core/maps > /evidence/maps-last.txt || true\n    sleep 1\ndone')
(out/'capture.sh').write_text(s)
args=[*base,'--sysctl','fs.mqueue.msg_max=10000','--ulimit','rtprio=99','--cap-add','SYS_NICE']
for host in ('nos-engine-server','sc01-nos-engine-server','fortytwo','nos-fsw'):args+=['--add-host',f'{host}:127.0.0.1']
start=time.monotonic()
with (out/'run.log').open('w') as f:r=subprocess.run([*args,image,'bash','/evidence/capture.sh'],stdout=f,stderr=subprocess.STDOUT,timeout=a.duration+140)
(out/'execution.json').write_text(json.dumps(dict(returncode=r.returncode,bias_deg=a.bias,defend=a.defend,requested_sim_s=a.duration,wall_s=time.monotonic()-start,scope='actual_cFS_NOS3_42_closed_loop_SC_RTS31_requested_by_component_driver_no_OMNeT_no_orbit_region_trigger',fixed_sensor_input=False,physical_state_reset_on_response=False,artifacts={n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in ('generic_adcs.so','adcs-trusted.so','adcs_guard.so','st_observe.so','42-observed')}),indent=2))
raise SystemExit(r.returncode)
