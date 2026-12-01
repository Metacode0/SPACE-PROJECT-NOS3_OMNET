#!/usr/bin/env python3
"""Prepare a flight filesystem overlay; installed NOS3 baseline remains intact."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
NOS=Path('/home/nos3/nos3')

def prepare(output, defend, cohort):
    cpu=NOS/'fsw/build/exe/cpu1'
    output.mkdir(parents=True,exist_ok=False)
    (output/'cf').mkdir()
    shutil.copy2(cpu/'core-cpu1',output/'core-cpu1')
    # Only normal startup/table inputs: old experiment modules and logs are excluded.
    startup=(cpu/'cf/cfe_es_startup.scr').read_text().split('!',1)[0]
    startup=startup.replace('CFE_APP, sample,                    SAMPLE_AppMain,           SAMPLE,',
                            'CFE_APP, attack,                    ATTACK_AppMain,           ATTACK,')
    if 'ATTACK_AppMain' not in startup:raise ValueError('SAMPLE replacement context changed')
    # Use the ATTACK task priority from the scenario (91), not SAMPLE's 71.
    lines=[]
    for line in startup.splitlines():
        if 'ATTACK_AppMain' in line:
            fields=line.split(',');fields[4]=' 91';fields[5]=' 32768';line=','.join(fields)
        lines.append(line)
    startup='\n'.join(lines)+'\n!\n'
    modules={line.split(',')[1].strip() for line in startup.splitlines() if line.startswith(('CFE_APP,','CFE_LIB,'))}
    for name in modules:
        if name=='attack':source=ROOT/'live_ot/results/defense-attack-build2/attack-v2.so'
        elif name=='to':source=ROOT/'live_ot/results/defense-to-build2/to-guard.so'
        else:source=cpu/'cf'/f'{name}.so'
        shutil.copy2(source,output/'cf'/f'{name}.so')
    for pattern in ('*.tbl','*.txt'):
        for source in (cpu/'cf').glob(pattern):shutil.copy2(source,output/'cf'/source.name)
    (output/'cf/cfe_es_startup.scr').write_text(startup)
    (output/'cf/tm_guard.cfg').write_text(f'{int(defend)} 09f0 50\n')
    shutil.copytree(cpu/'data',output/'data')
    # Remove prior run's recorder output while preserving unrelated mission data.
    for directory in ('evs','hk','cam','inst'):
        for f in (output/'data'/directory).glob('*.ds'):f.unlink()
    shutil.copytree(cohort,output/'data/downlink')
    manifest={'defense_enabled':bool(defend),'attack_substitutes_sample_slot':True,
              'cohort':str(cohort),'files':{str(p.relative_to(output)):hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [output/'core-cpu1',*sorted((output/'cf').iterdir())] if p.is_file()}}
    (output/'setup.json').write_text(json.dumps(manifest,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--defend',type=int,choices=(0,1),required=True);p.add_argument('--cohort',type=Path,required=True)
    a=p.parse_args();prepare(a.output.resolve(),a.defend,a.cohort.resolve())
