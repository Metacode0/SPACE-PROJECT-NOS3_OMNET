"""Decode this testbed's clear SPI=5 TM frames, then measure actual CF file bytes.
Not a general SDLS receiver: reject other frame/security formats explicitly.
"""
import json,hashlib,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'defense'))
from file_reception import FileReception

def rows(p):return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
def packets(frames):
 pending=b'';previous=None
 for row in frames:
  raw=bytes.fromhex(row['hex'])
  if len(raw)!=1790 or raw[:4]!=bytes.fromhex('1acffc1d') or raw[10:12]!=b'\0\5':raise ValueError('Unsupported TM/SDLS frame format')
  count=raw[6];fhp=int.from_bytes(raw[8:10],'big')&2047;payload=raw[24:]
  if previous is not None and count!=(previous+1)%256:pending=b''
  previous=count
  if fhp==2046:pending=b'';continue
  if fhp==2047:
   if not pending:continue
   pending+=payload;data=b''
  else:
   if fhp>len(payload):raise ValueError('Invalid first header pointer')
   if pending:pending+=payload[:fhp]
   data=payload[fhp:]
  if pending:
   if len(pending)>=6:
    length=int.from_bytes(pending[4:6],'big')+7
    if len(pending)>=length:yield row['monotonic_s'],pending[:length];pending=b''
   if fhp!=2047:pending=b''
  while data:
   if len(data)<6:pending=data;break
   length=int.from_bytes(data[4:6],'big')+7
   if len(data)<length:pending=data;break
   yield row['monotonic_s'],data[:length];data=data[length:]

def report(out):
 execution=json.loads((out/'execution.json').read_text());driver=rows(out/'driver.jsonl');start=next(e['monotonic_s'] for e in driver if e['event']=='file_request_and_exposure_marker')
 source=(out/'mission.ds').read_bytes();receiver=FileReception(len(source),hashlib.sha256(source).hexdigest());metadata=[];file_pdus=0
 for now,packet in packets(rows(out/'udp-frames.jsonl')):
  if int.from_bytes(packet[:2],'big')!=0x0ffd or not 0<=now-start<=60:continue
  p=packet[16:];entity=((p[3]>>4)&7)+1;seq=(p[3]&7)+1;header=4+2*entity+seq
  if p[0]&3 or p[3]&8:raise ValueError('Unsupported CFDP CRC/large file/segment metadata')
  if ((p[0]>>5)&7)!=1:raise ValueError('Bad CFDP version')
  length=int.from_bytes(p[1:3],'big');body=p[header:header+length]
  if len(body)!=length:raise ValueError('Truncated PDU')
  if p[0]&16:
   offset=int.from_bytes(body[:4],'big');receiver.accept(offset,body[4:],now-start);file_pdus+=1
  elif body[0]==7:metadata.append(body.hex())
 holes=[];begin=None
 for i,present in enumerate(receiver.present):
  if not present and begin is None:begin=i
  elif present and begin is not None:holes.append([begin,i]);begin=None
 if begin is not None:holes.append([begin,len(receiver.present)])
 frames=rows(out/'udp-frames.jsonl');counts=[bytes.fromhex(e['hex'])[6] for e in frames]
 summary=receiver.summary();summary['missing_byte_ranges_end_exclusive']=holes
 summary['captured_frame_counter_gap_events']=sum(b!=(a+1)%256 for a,b in zip(counts,counts[1:]))
 summary['module_sha256']={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ('attack.so','to.so','trigger.so','tm_driver.so')}
 stats=rows(out/'attack_load_stats.jsonl');first=next((e for e in stats if e['event']=='first_burst'),None);stop=next((e for e in stats if e['event']=='stopped'),None)
 guard=rows(out/'tm_guard.jsonl');alarm=next((e for e in guard if e['event']=='alarm'),None);commands=[e for e in rows(out/'onboard_trigger.jsonl') if e['event']=='onboard_load_command'];snap=[e for e in guard if 'policy_dropped' in e]
 summary.update(scope=execution['scope'],burst=execution['burst'],defend=execution['defend'],file_data_pdus=file_pdus,metadata_pdus=len(metadata),trigger_count=len(commands),actual_attempt_rate_pps=(stop['attempted']-first['attempted'])/(stop['monotonic_s']-first['monotonic_s']) if first and stop else 0,alarm_latency_s=alarm['monotonic_s']-first['monotonic_s'] if alarm and first else None,policy_dropped=snap[-1]['policy_dropped'] if snap else 0,missing_bytes=len(source)-receiver.unique,output_route_disabled='Disabling route:0' in (out/'cfs.log').read_text(),wall_s=execution['wall_s'])
 summary['cf_transaction_completion_assessed']=False
 summary['byte_coverage_uses_known_source_manifest']=True
 summary['counter_conservation']=stop is not None and stop['attempted']==stop['transmit_ok']+stop['transmit_error']
 summary['valid_measurement']=summary['counter_conservation'] and execution['returncode']==0 and receiver.conflicts==0 and (len(commands)==1 and commands[0]['transmit_status']==0 and first is not None and stop is not None and first['monotonic_s']>=commands[0]['monotonic_s'] if execution['burst'] else not commands and not first)
 if receiver.unique==len(source):(out/'received.ds').write_bytes(receiver.data)
 (out/'summary.json').write_text(json.dumps(summary,indent=2));return summary
if __name__=='__main__':print(json.dumps(report(Path(sys.argv[1])),indent=2))
