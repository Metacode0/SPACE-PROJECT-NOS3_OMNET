"""Receiver checks against retained actual CF/TO frames, not generated payloads."""
import importlib.util
import json
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('report_tm_file',ROOT/'live_ot/scenarios/onboard_activation/report_tm_file.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def frames():
 p=ROOT/'live_ot/results/onboard-tm-file-pilot/udp-frames.jsonl'
 if not p.exists():pytest.skip('requires retained local CF pilot evidence')
 return [json.loads(s) for s in p.read_text().splitlines()]

def file_packets(data):
 return [(t,p) for t,p in m.packets(data) if int.from_bytes(p[:2],'big')==0x0ffd]

def test_actual_cf_file_reassembles():
 data=frames();packets=file_packets(data)
 assert len(packets)>=598
 filedata=[]
 for _,p in packets:
  p=p[16:];n=4+2*(((p[3]>>4)&7)+1)+(p[3]&7)+1
  if p[0]&16:filedata.append((int.from_bytes(p[n:n+4],'big'),p[n+4:]))
 reconstructed=b''.join(v for _,v in sorted(filedata))
 assert reconstructed==(ROOT/'live_ot/results/onboard-tm-file-pilot/mission.ds').read_bytes()

def test_frame_loss_never_invents_bytes():
 data=frames();indices=[i for i,r in enumerate(data) if any(int.from_bytes(p[:2],'big')==0x0ffd for _,p in m.packets([r]))]
 assert len(indices)>2
 original=len(file_packets(data));del data[indices[len(indices)//2]]
 assert len(file_packets(data))<original

def test_unknown_security_format_rejected():
 data=frames()[:1];raw=bytearray.fromhex(data[0]['hex']);raw[11]=6;data[0]['hex']=raw.hex()
 with pytest.raises(ValueError):list(m.packets(data))
