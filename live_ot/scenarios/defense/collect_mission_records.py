#!/usr/bin/env python3
"""Collect actual ADCS GNC and navigation packets using stock DS, via radio commands."""
import argparse
import json
from pathlib import Path
import subprocess
import time
from run_file_downlink import command, ruby
from freeze_files import freeze


def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--flight-overlay',type=Path,required=True);p.add_argument('--seconds',type=float,default=120);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    # Preflight requests are excluded from the collection interval.
    for _ in range(8):
        n=int(ruby("puts get_interface_info('RADIO')[5]").strip().splitlines()[-1])
        command("CFS_RADIO TO_ENABLE_OUTPUT with DEST_IP 'radio-sim', DEST_PORT 5011")
        command('CFS_RADIO TO_RESUME_OUTPUT');time.sleep(3)
        if int(ruby("puts get_interface_info('RADIO')[5]").strip().splitlines()[-1])>n:break
    else:raise RuntimeError('no ground telemetry')
    commands=['CFS_RADIO DS_SET_APP_STATE with ENABLESTATE 0, PADDING 0','CFS_RADIO DS_CLOSE_ALL',"CFS_RADIO DS_SET_DEST_BASE with FILETABLEINDEX 3, PADDING 0, BASENAME 'dt'"]
    existing=subprocess.run(['docker','logs','sc01_nos_fsw'],capture_output=True,text=True,check=True).stdout
    for mid in (0x0943,0x0871):
        if f'ADD MID command: MID = 0x{mid:08X}' not in existing:
            commands.append(f'CFS_RADIO DS_ADD_MID with MESSAGEID {mid}')
        commands += [f'CFS_RADIO DS_SET_FILTER_FILE with MESSAGEID {mid}, FILTERPARMSINDEX 0, FILETABLEINDEX 3',
                     f'CFS_RADIO DS_SET_FILTER_TYPE with MESSAGEID {mid}, FILTERPARMSINDEX 0, FILTERTYPE 1',
                     f'CFS_RADIO DS_SET_FILTER_PARMS with MESSAGEID {mid}, FILTERPARMSINDEX 0, ALGORITHM_N 1, ALGORITHM_X 1, ALGORITHM_O 0']
    commands += ['CFS_RADIO DS_SET_DEST_STATE with FILETABLEINDEX 3, ENABLESTATE 1','CFS_RADIO DS_SET_APP_STATE with ENABLESTATE 1, PADDING 0']
    for c in commands:command(c);time.sleep(.2)
    start=time.monotonic();(out/'collection.json').write_text(json.dumps(dict(commands=commands,start_monotonic_s=start,seconds=a.seconds,mid_names={'0x0943':'ADCS GNC','0x0871':'NOVATEL navigation device TM'}),indent=2))
    for _ in range(int(a.seconds)):
        time.sleep(1)
        if time.monotonic()-start>10 and not list((a.flight_overlay/'data/inst').glob('*.ds')):
            raise RuntimeError('No DS file after 10 seconds; inspect flight error event')
    command('CFS_RADIO DS_SET_APP_STATE with ENABLESTATE 0, PADDING 0');command('CFS_RADIO DS_CLOSE_ALL');time.sleep(2)
    with (out/'collection-cfs.log').open('w') as f:subprocess.run(['docker','logs','sc01_nos_fsw'],stdout=f,stderr=subprocess.STDOUT,check=True)
    files=sorted((a.flight_overlay/'data/inst').glob('*.ds'))
    if not files:raise RuntimeError('DS produced no mission records')
    m=freeze(files,out/'cohort',f'Actual NOS3 DS capture of ADCS GNC and NAV packets, {a.seconds}s requested collection; see collection.json and collection-cfs.log. No synthetic padding.')
    print(json.dumps(m,indent=2),flush=True)

if __name__=='__main__':main()
