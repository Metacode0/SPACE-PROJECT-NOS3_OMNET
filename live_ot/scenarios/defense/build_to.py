#!/usr/bin/env python3
"""Build TO with a boundary guard using read-only source overlays; no baseline replacement."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
HERE=Path(__file__).resolve().parent
NOS=Path('/home/nos3/nos3')
def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    source=NOS/'fsw/apps/to/fsw/src/to_app.c';text=source.read_text()
    anchor='iStatus = TO_CustomProcessData(pTlmMsg, size, iTblIdx, usRouteId);'
    if text.count(anchor)!=1:raise RuntimeError('TO hook context changed')
    text=text.replace('#include "to_app.h"','#include "to_app.h"\n#include "/defense/to_guard.h"')
    text=text.replace(anchor,'if (tm_guard_allow(CFE_SB_MsgIdToValue(usMsgId), usRouteId))\n                            '+anchor+'\n                        else iStatus = TO_SUCCESS;')
    overlay=out/'to_app.c';overlay.write_text(text)
    build=HERE.parents[1]/'runtime/defense-to-build';build.mkdir(parents=True,exist_ok=True)
    script='''set -e
cmake -S "$1/fsw/cfe" -B "$2" -DCMAKE_BUILD_TYPE=MinSizeRel -DMISSIONCONFIG=../cfg/build/nos3 -DMISSION_DEFS="$1/cfg/build/nos3_defs" -DCFS_APP_PATH="baseline_apps:apps/sbn/modules/protocol:../components:"
cmake --build "$2/amd64-nos3/default_cpu1" --target to -j4
cp "$2/amd64-nos3/default_cpu1/apps/to/to.so" /out/to-guard.so
'''
    with (out/'build.log').open('w') as log:
        subprocess.run(['docker','run','--rm','--network','none','-u',f'{os.getuid()}:{os.getgid()}','-v',f'{NOS}:{NOS}:ro','-v',f'{build}:{build}','-v',f'{overlay}:{source}:ro','-v',f'{HERE}:/defense:ro','-v',f'{out}:/out','ivvitc/nos3-64:20251107','bash','-c',script,'_',str(NOS),str(build)],stdout=log,stderr=subprocess.STDOUT,check=True)
    (out/'manifest.json').write_text(json.dumps({str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in (source,overlay,HERE/'guard.h',HERE/'to_guard.h',out/'to-guard.so')},indent=2))
if __name__=='__main__':main()
