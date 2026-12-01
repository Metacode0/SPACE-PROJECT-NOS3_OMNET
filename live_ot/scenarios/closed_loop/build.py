import argparse,shlex,subprocess,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();out=a.output
NOS=Path('/home/nos3/nos3');SIM=Path('/sim42')
includes=set();defines=set()
for app in ('generic_adcs/fsw/cfs','mgr/fsw/cfs','sc'):
 name=app.split('/')[0];f=list((NOS/'fsw/build').glob('*/default_cpu1/apps/'+app+'/CMakeFiles/'+name+'.dir/flags.make'))[0]
 opts=dict(s.split(' = ',1) for s in f.read_text().splitlines() if ' = ' in s)
 includes.update(shlex.split(opts['C_INCLUDES']));defines.update(shlex.split(opts['C_DEFINES']))
subprocess.run(['gcc',*sorted(includes),*sorted(defines),'-Wall','-Wextra','-Werror','-shared','-fPIC',HERE/'observe.c','-o',out/'st_observe.so'],check=True)
source=SIM/'Source/AutoCode/WriteScToCsv.c';s=source.read_text().replace('#include "42.h"','#include "42.h"\n#include <time.h>')
s=s.replace('fprintf(outfile[Isc],"Sc_Time");','fprintf(outfile[Isc],"Sc_Time,Host_Monotonic");')
s=s.replace('fprintf(outfile[Isc],"%18.12le",SimTime);','struct timespec host_time;clock_gettime(CLOCK_MONOTONIC,&host_time);\n               fprintf(outfile[Isc],"%18.12le,%.9f",SimTime,host_time.tv_sec+host_time.tv_nsec*1e-9);',1)
(out/'WriteScToCsv.c').write_text(s)
subprocess.run(['gcc','-std=gnu11','-I',SIM/'Include','-I',SIM/'Kit/Include','-I',SIM/'Kit/Source','-c',out/'WriteScToCsv.c','-o',out/'WriteScToCsv.o'],check=True)
objects=[f for f in (SIM/'Object').glob('*.o') if f.name!='WriteScToCsv.o']
subprocess.run(['gcc',*objects,out/'WriteScToCsv.o','-o',out/'42-observed','-lglut','-lGLU','-lGL','-ldl','-lm','-lpthread'],check=True)
(out/'build_manifest.json').write_text(json.dumps({str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in [source,HERE/'observe.c',out/'WriteScToCsv.c',out/'st_observe.so',out/'42-observed',*objects]},indent=2))
