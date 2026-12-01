"""Summarize actual cFS TO guard evidence; ground loss/delay deliberately remain NA."""
import argparse
import hashlib
import json
from pathlib import Path

def rows(p):return [json.loads(s) for s in p.read_text().splitlines()] if p.exists() else []
def one(p):
    execution=json.loads((p/'execution.json').read_text());gen=rows(p/'attack_load_stats.jsonl');gate=rows(p/'tm_guard.jsonl')
    start=next((r for r in gen if r['event']=='first_burst'),None);stop=next((r for r in gen if r['event']=='stopped'),None)
    samples=[r for r in gate if r['event'] in ('sample','alarm')];alarm=next((r for r in samples if r['event']=='alarm'),None)
    if execution['returncode'] or not stop or not samples:raise ValueError('incomplete integration evidence: '+str(p))
    last=samples[-1]
    if stop['attempted']!=stop['transmit_ok']+stop['transmit_error']:raise ValueError('counter conservation failed')
    if last['observed']!=last['admitted']+last['policy_dropped']:raise ValueError('TO conservation failed')
    burst=execution['burst'];enabled=execution['defend'];maps=(p/'maps.txt').read_text()
    if '/to.so' not in maps or '/attack.so' not in maps:raise ValueError('modules not mapped')
    route_disabled='Disabling route:0' in (p/'cfs.log').read_text()
    passed=(alarm is None and last['policy_dropped']==0) if burst==0 else (alarm is not None and (last['policy_dropped']>0 if enabled else last['policy_dropped']==0))
    if enabled:passed=passed and not route_disabled
    frames=rows(p/'udp-frames.jsonl')
    result={'status':'PASS_COMPONENT_POLICY' if passed else 'FAIL_COMPONENT_POLICY','scope':execution['scope'],'alarm_observed':alarm is not None,
      'nominal_burst':burst,'nominal_interval_s':.1,'load_attempted':stop['attempted'],
      'actual_attempt_rate_pps':stop['attempted']/(stop['monotonic_s']-start['monotonic_s']) if start else 0,
      'transmit_return_ok':stop['transmit_ok'],'transmit_return_error':stop['transmit_error'],
      'last_to_snapshot':last,'alarm_latency_from_first_burst_s':alarm['monotonic_s']-start['monotonic_s'] if alarm and start else None,
      'local_udp_frame_count':len(frames),'ground_unique_packet_received':None,'ground_packet_loss':None,'ground_latency_ms':None,
      'output_route_disabled':route_disabled,
      'local_frames_after_stop_plus_5s':sum(r['monotonic_s']>=stop['monotonic_s']+5 for r in frames),
      'upstream_congestion_eliminated':False,'service_recovery_assessed':False,
      'measurement_notes':'TO counters are the last periodic snapshot, include ordinary HK, and are not a matched burst cohort. UDP frames may contain multiple/fragmented CCSDS packets. Do not subtract these counts to infer loss.',
      'sha256':{n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in ('attack.so','to.so','tm_driver.so','attack_load_stats.jsonl','tm_guard.jsonl','driver.jsonl')}}
    (p/'summary.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');return result
def main():
    p=argparse.ArgumentParser();p.add_argument('directories',nargs='+',type=Path);a=p.parse_args()
    for d in a.directories:print(d,json.dumps(one(d)))
if __name__=='__main__':main()
