#!/usr/bin/env python3
"""Three-arm ADCS component experiment. Explicit ideal sensor, no live handoff."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import time

HERE=Path(__file__).resolve().parent
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def setting(p, marker, value):
    rows=p.read_text().splitlines(); hits=[i for i,s in enumerate(rows) if marker in s]
    if len(hits)!=1: raise ValueError((p,marker,hits))
    i=hits[0];rows[i]=value+' !'+rows[i].split('!',1)[1];p.write_text('\n'.join(rows)+'\n')

def inside(a):
    nos=a.nos;sim=Path('/sim');out=a.output
    flags,=(nos/'fsw/build').glob('*/default_cpu1/apps/generic_adcs/fsw/cfs/CMakeFiles/generic_adcs.dir/flags.make')
    opts=dict(s.split(' = ',1) for s in flags.read_text().splitlines() if ' = ' in s)
    start=time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp);objects=sorted((sim/'Object').glob('*.o'))
        subprocess.run(['gcc',*shlex.split(opts['C_DEFINES']),*shlex.split(opts['C_INCLUDES']),'-Wall','-Werror','-c',HERE/'control.c','-o',work/'control.o'],check=True)
        subprocess.run(['gcc','-Wall','-Werror','-I',sim/'Include','-I',sim/'Kit/Include','-I',sim/'Kit/Source',HERE/'plant.c',work/'control.o',*objects,'-Wl,--wrap=FlightSoftWare','-o',work/'bench42','-lglut','-lGLU','-lGL','-ldl','-lm','-lpthread'],check=True)
        for n in ('Model','World'): (work/n).symlink_to(sim/n)
        cfg=out/'configuration';cfg.mkdir()
        for p in (sim/'NOS3InOut').glob('*.txt'): shutil.copyfile(p,cfg/p.name)
        shutil.copyfile(sim/'MetaCode/Inp_ScOutput.txt',cfg/'Inp_ScOutput.txt')
        for marker,value in [('Time Mode','FAST'),('Sim Duration',f'{a.duration} 0.01'),('Graphics Front End','FALSE'),('Date (UTC)','11 25 2026'),('Time (UTC)','5 33 42.000')]: setting(cfg/'Inp_Sim.txt',marker,value)
        setting(cfg/'Orb_LEO.txt','RV Initial Position','638.921181 4847.882082 -4908.044553')
        setting(cfg/'Orb_LEO.txt','RV Initial Velocity','-0.691217485 -5.418780420 -5.262375829')
        setting(cfg/'SC_NOS3.txt','Ang Vel wrt','NQN');setting(cfg/'SC_NOS3.txt','Ang Vel (deg/sec)','0 0 0')
        setting(cfg/'SC_NOS3.txt','! Quaternion','0 0 0 1');setting(cfg/'Inp_IPC.txt','Number of Sockets','0')
        for arm,attack,defend in [('normal',0,1),('attack_unprotected',1,0),('attack_protected',1,1)]:
            shutil.copytree(cfg,work/arm)
            env=dict(os.environ,BENCH_MODULE=str(out/'normal.so'),BENCH_CANDIDATE=str(out/'candidate.so'),BENCH_ADAC=str(out/'Inp_ADAC.txt'),BENCH_CSV=str(out/(arm+'.csv')),BENCH_EVENTS=str(out/(arm+'.events.jsonl')),BENCH_ATTACK=str(attack),BENCH_DEFEND=str(defend))
            with (out/(arm+'.log')).open('w') as log:
                subprocess.run([work/'bench42',arm],cwd=work,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=max(120,a.duration))
        (out/'execution.json').write_text(json.dumps({'wall_elapsed_s':time.monotonic()-start,'duration_per_arm_s':a.duration,'arms':3,'scope':'component_FAST_not_onboard_cFS','live_state_handoff':False,'ideal_sensor_fixture':True,'target_xyzw':[0,0,0,1],'attack_activation_s':120,'monitor_threshold_deg':1,'monitor_hold_s':10,'physical_state_reset_on_response':False,'controller_state_reset_on_response':True,'objects_sha256':{p.name:sha(p) for p in objects}},indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--candidate',type=Path);p.add_argument('--duration',type=float,default=600);p.add_argument('--inside',action='store_true');p.add_argument('--nos',type=Path,default=Path('/home/nos3/nos3'));a=p.parse_args()
    if a.inside: inside(a);return
    if not a.candidate or not a.candidate.is_file():p.error('--candidate existing module required')
    if a.duration<180:p.error('duration must cover activation and persistence')
    a.output=a.output.resolve();a.output.mkdir(parents=True,exist_ok=False)
    for src,name in [(a.candidate,'candidate.so'),(a.nos/'fsw/build/exe/cpu1/cf/generic_adcs.so','normal.so'),(a.nos/'fsw/build/exe/cpu1/cf/Inp_ADAC.txt','Inp_ADAC.txt')]:shutil.copyfile(src,a.output/name)
    image=subprocess.check_output(['docker','image','inspect','-f','{{.Id}}','ivvitc/nos3-64:20251107'],text=True).strip()
    manifest={'image':image,'sources':{f.name:sha(f) for f in HERE.glob('*') if f.suffix in ('.c','.h','.py')},'inputs':{n:sha(a.output/n) for n in ('candidate.so','normal.so','Inp_ADAC.txt')}}
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2))
    subprocess.run(['docker','run','--rm','--network','none','--user',f'{os.getuid()}:{os.getgid()}','-e','GCOV_PREFIX=/tmp/gcov','-v',f'{a.nos}:{a.nos}:ro','-v','/home/nos3/.nos3/42:/sim:ro','-v',f'{HERE}:/bench:ro','-v',f'{a.output}:/evidence',image,'python3','/bench/run_adcs.py','/evidence','--inside','--duration',str(a.duration),'--nos',str(a.nos)],check=True)
if __name__=='__main__':main()
