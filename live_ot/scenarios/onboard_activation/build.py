#!/usr/bin/env python3
"""Build onboard activation variants via read-only source overlays."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2] if len(HERE.parents)>2 else Path("/home/nos3/SPACE-PROJECT-NOS3_OMNET")
NOS=Path('/home/nos3/nos3')

def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--inside',action='store_true');a=p.parse_args();out=a.output.resolve()
    if a.inside:
        includes=set();defines=set()
        for app in ('generic_adcs','novatel_oem615','attack','mgr'):
            flags=list((NOS/'fsw/build').glob(f'*/default_cpu1/apps/{app}/fsw/cfs/CMakeFiles/{app}.dir/flags.make'))
            if not flags:raise RuntimeError(f'missing build flags {app}')
            opts=dict(line.split(' = ',1) for line in flags[0].read_text().splitlines() if ' = ' in line)
            includes.update(shlex.split(opts['C_INCLUDES']));defines.update(shlex.split(opts['C_DEFINES']))
        subprocess.run(['gcc',*sorted(includes),*sorted(defines),'-Wall','-Wextra','-Werror','-shared','-fPIC',HERE/'onboard_trigger_app.c','-o',out/'trigger-onboard.so','-lm'],check=True)
        subprocess.run(['gcc',*sorted(includes),*sorted(defines),'-Wall','-Wextra','-Werror','-shared','-fPIC',HERE/'fixture.c','-o',out/'fixture.so','-lm'],check=True)
        return
    out.mkdir(parents=True,exist_ok=False)
    app=NOS/'components/generic_adcs/fsw/cfs/src/generic_adcs_app.c'
    adac=NOS/'components/generic_adcs/fsw/shared/generic_adcs_adac.c'
    s=app.read_text();pos=s.index('\n',s.rindex('#include '))
    s=s[:pos+1]+'#include "/activation/science_gate.h"\n#include "/defense/guard_publish.h"\n'+s[pos+1:]
    anchor='    status = CFE_SB_Subscribe(CFE_SB_ValueToMsgId(GENERIC_ADCS_CMD_MID), Generic_ADCS_AppData.CmdPipe);'
    assert s.count(anchor)==1
    s=s.replace(anchor,'    status = CFE_SB_Subscribe(CFE_SB_ValueToMsgId(MGR_HK_TLM_MID), Generic_ADCS_AppData.CmdPipe);\n    if (status != CFE_SUCCESS) return status;\n'+anchor)
    anchor='        case GENERIC_ADCS_ADAC_UPDATE_MID:';assert s.count(anchor)==1
    s=s.replace(anchor,'        case MGR_HK_TLM_MID:\n            science_ingest((const CFE_SB_Buffer_t *)Generic_ADCS_AppData.MsgPtr);\n            break;\n'+anchor+'\n            science_gate_step(Generic_ADCS_AppData.GNCPacket.Payload.Mode);')
    anchor='            Generic_ADCS_output_to_actuators(&Generic_ADCS_AppData.GNCPacket.Payload,';assert s.count(anchor)==1
    s=s.replace(anchor,'            GuardPublish(&Generic_ADCS_AppData.DIPacket.Payload, &Generic_ADCS_AppData.ADPacket.Payload,\n                         &Generic_ADCS_AppData.GNCPacket.Payload, &Generic_ADCS_AppData.ACSPacket.Payload);\n'+anchor)
    (out/app.name).write_text(s)
    s=adac.read_text();anchor='if (GENERIC_ADCS_ST_Z_BIAS_DEG == 0)';assert s.count(anchor)==1
    s='int ResearchScienceBiasActive = 0; /* armed by onboard MGR science state */\n'+s.replace(anchor,'if (GENERIC_ADCS_ST_Z_BIAS_DEG == 0 || !ResearchScienceBiasActive)')
    (out/adac.name).write_text(s)
    build=ROOT/'live_ot/runtime/onboard-activation-build';build.mkdir(parents=True,exist_ok=True)
    script='''set -e
python3 /activation/build.py /out --inside
cmake -S "$1/fsw/cfe" -B "$2" -DCMAKE_BUILD_TYPE=debug -DMISSIONCONFIG=../cfg/build/nos3 -DMISSION_DEFS="$1/cfg/build/nos3_defs" -DCFS_APP_PATH="baseline_apps:apps/sbn/modules/protocol:../components:"
arch="$2/amd64-nos3/default_cpu1"
for bias in 0 5 15 30; do
 cmake -S "$1/fsw/cfe" -B "$arch" -DGENERIC_ADCS_ST_Z_BIAS_DEG="$bias" -DGENERIC_ADCS_UPDATE_VARIANT="science-gated-$bias"
 cmake --build "$arch" --target generic_adcs -j4
 cp "$arch/apps/generic_adcs/fsw/cfs/generic_adcs.so" "/out/adcs-science-$bias.so"
done
'''
    with (out/'build.log').open('w') as log:
        subprocess.run(['docker','run','--rm','--network','none','-u',f'{os.getuid()}:{os.getgid()}',
                        '-v',f'{NOS}:{NOS}:ro','-v',f'{build}:{build}','-v',f'{out}:/out',
                        '-v',f'{HERE}:/activation:ro','-v',f'{ROOT}/live_ot/scenarios/defense:/defense:ro',
                        '-v',f'{out/app.name}:{app}:ro','-v',f'{out/adac.name}:{adac}:ro',
                        'ivvitc/nos3-64:20251107','bash','-c',script,'_',str(NOS),str(build)],stdout=log,stderr=subprocess.STDOUT,check=True)
    paths=[app,adac,*HERE.glob('*.h'),HERE/'onboard_trigger_app.c',out/app.name,out/adac.name,*out.glob('*.so')]
    (out/'manifest.json').write_text(json.dumps({str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths},indent=2)+'\n')

if __name__=='__main__':main()
