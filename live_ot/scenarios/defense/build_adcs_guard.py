#!/usr/bin/env python3
"""Build separate cFS guard and instrumented normal/candidate ADCS, without installation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
HERE=Path(__file__).resolve().parent
NOS=Path('/home/nos3/nos3')
def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--inside',action='store_true');a=p.parse_args()
    out=a.output.resolve()
    if a.inside:
        flags,=(NOS/'fsw/build').glob('*/default_cpu1/apps/generic_adcs/fsw/cfs/CMakeFiles/generic_adcs.dir/flags.make')
        opts=dict(s.split(' = ',1) for s in flags.read_text().splitlines() if ' = ' in s)
        subprocess.run(['gcc',*shlex.split(opts['C_DEFINES']),*shlex.split(opts['C_INCLUDES']),'-Wall','-Werror','-shared','-fPIC',HERE/'adcs_guard_app.c','-o',out/'adcs_guard.so','-lm'],check=True)
        return
    out.mkdir(parents=True,exist_ok=False)
    source=NOS/'components/generic_adcs/fsw/cfs/src/generic_adcs_app.c';text=source.read_text()
    # Insert after all includes, before the existing declaration block.
    pos=text.index('\n',text.rindex('#include '))
    text=text[:pos+1]+'#include "/defense/guard_publish.h"\n'+text[pos+1:]
    anchor='            Generic_ADCS_output_to_actuators(&Generic_ADCS_AppData.GNCPacket.Payload,'
    if text.count(anchor)!=1:raise RuntimeError('ADCS observer hook context changed')
    text=text.replace(anchor,'            GuardPublish(&Generic_ADCS_AppData.DIPacket.Payload, &Generic_ADCS_AppData.ADPacket.Payload,\n                         &Generic_ADCS_AppData.GNCPacket.Payload, &Generic_ADCS_AppData.ACSPacket.Payload);\n'+anchor)
    overlay=out/'generic_adcs_app.c';overlay.write_text(text)
    build=HERE.parents[1]/'runtime/defense-adcs-build';build.mkdir(parents=True,exist_ok=True)
    script='''set -e
python3 /defense/build_adcs_guard.py /out --inside
cmake -S "$1/fsw/cfe" -B "$2" -DCMAKE_BUILD_TYPE=debug -DMISSIONCONFIG=../cfg/build/nos3 -DMISSION_DEFS="$1/cfg/build/nos3_defs" -DCFS_APP_PATH="baseline_apps:apps/sbn/modules/protocol:../components:"
arch="$2/amd64-nos3/default_cpu1"
for bias in 0 5 15 30; do
  cmake -S "$1/fsw/cfe" -B "$arch" -DGENERIC_ADCS_ST_Z_BIAS_DEG="$bias" -DGENERIC_ADCS_UPDATE_VARIANT="guard-observed-$bias"
  cmake --build "$arch" --target generic_adcs -j4
  cp "$arch/apps/generic_adcs/fsw/cfs/generic_adcs.so" "/out/adcs-$bias.so"
done
'''
    with (out/'build.log').open('w') as log:
        subprocess.run(['docker','run','--rm','--network','none','-u',f'{os.getuid()}:{os.getgid()}','-v',f'{NOS}:{NOS}:ro','-v',f'{build}:{build}','-v',f'{overlay}:{source}:ro','-v',f'{HERE}:/defense:ro','-v',f'{out}:/out','ivvitc/nos3-64:20251107','bash','-c',script,'_',str(NOS),str(build)],stdout=log,stderr=subprocess.STDOUT,check=True)
    paths=[source,overlay,*HERE.glob('*.h'),HERE/'adcs_guard_app.c',*out.glob('*.so')]
    (out/'manifest.json').write_text(json.dumps({str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths},indent=2))
if __name__=='__main__':main()
