#!/usr/bin/env python3
"""Audit this NOS3 build's DS container and CCSDS packet boundaries.

cFE file header=64 B; DS header=uint32*2+uint16*2+filename[64]=76 B.
This layout is specific to the inspected build, not a universal DS file parser.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

NAMES={0x0808:'cFE EVS event',0x0943:'ADCS GNC state',0x0871:'NOVATEL navigation device telemetry',0x08b8:'DS housekeeping',0x18fb:'SAMPLE housekeeping request'}

def audit(path):
    data=path.read_bytes()
    if data[:4]!=b'cFE1' or int.from_bytes(data[8:12],'big')!=64:
        raise ValueError('unexpected cFE file header')
    position=140;counts=Counter();sizes=Counter()
    while position<len(data):
        if position+6>len(data):raise ValueError('truncated CCSDS header')
        n=int.from_bytes(data[position+4:position+6],'big')+7
        if position+n>len(data):raise ValueError('truncated CCSDS packet')
        mid=int.from_bytes(data[position:position+2],'big')
        counts[mid]+=1;sizes[n]+=1;position+=n
    return dict(file=path.name,bytes=len(data),header_bytes=140,packet_count=sum(counts.values()),
                message_ids={f'0x{mid:04x}':{'count':count,'meaning':NAMES.get(mid,'unmapped')} for mid,count in counts.items()},
                packet_sizes=dict(sizes),parse_end=position)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);a=p.parse_args()
    result=[audit(f) for f in sorted(a.directory.glob('*.ds'))]
    (a.directory/'content-audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
