#!/usr/bin/env python3
"""Report within-deadline ground CFDP payload coverage and saved-file integrity."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
from file_reception import FileReception


def report(directory):
    run=json.loads((directory/'run.json').read_text())
    manifest=json.loads((directory/'manifest.json').read_text())
    states={f['name']:FileReception(f['size'],f['sha256']) for f in manifest['files']}
    events=[json.loads(s) for s in (directory/'ground-events.jsonl').read_text().splitlines() if s.strip()]
    # Metadata can arrive after data. Resolve identity first, then replay in time order.
    transactions={}
    for e in events:
        if e['kind']=='CFDP::PDUMetadata' and e['destination'].startswith(run['destination_prefix']):
            name=Path(e['source']).name
            if name not in states:raise ValueError('unknown file in experiment transaction')
            if e['size']!=states[name].size:raise ValueError('metadata size differs from frozen manifest')
            transactions[json.dumps(e['transaction'],sort_keys=True)]=name
    curve=[{'elapsed_s':0.0,'unique_bytes':0,'reception_pct':0.0}]
    for e in sorted(events,key=lambda e:e['monotonic_s']):
        t=e['monotonic_s']-run['start_monotonic_s']
        if t<0 or t>run['deadline_s'] or e['kind']!='CFDP::PDUFileData':continue
        name=transactions.get(json.dumps(e['transaction'],sort_keys=True))
        if name is None:continue
        states[name].accept(e['offset'],base64.b64decode(e['data_b64'],validate=True),t)
        n=sum(s.unique for s in states.values())
        curve.append({'elapsed_s':t,'unique_bytes':n,'reception_pct':100*n/manifest['total_bytes']})
    files=[]
    for f in manifest['files']:
        row={'name':f['name'],**states[f['name']].summary()}
        saved=directory/'received'/f['name']
        row['saved_file_sha256_matches']=hashlib.sha256(saved.read_bytes()).hexdigest()==f['sha256'] if saved.is_file() else False
        row['saved_verified_s']=run.get('saved_verified_s',{}).get(f['name'])
        row['usable_within_deadline']=bool(row['saved_file_sha256_matches'] and row['saved_verified_s'] is not None and row['saved_verified_s']<=run['deadline_s'] and row['reconstructed_sha256_matches'] and not row['conflicting_bytes'])
        files.append(row)
    all_usable=all(f['usable_within_deadline'] for f in files)
    n=sum(s.unique for s in states.values())
    summary=dict(condition=run['condition'],burst=run['burst'],interval_ticks=run['interval_ticks'],
                 deadline_s=run['deadline_s'],total_bytes=manifest['total_bytes'],unique_received_bytes=n,
                 reception_pct=100*n/manifest['total_bytes'],usable_files=sum(f['usable_within_deadline'] for f in files),
                 total_files=len(files),all_files_verified_s=max(f['saved_verified_s'] for f in files) if all_usable else None,
                 files=files,scope='actual NOS3/OMNeT/COSMOS radio-path; recorded flight status/events')
    summary['actual_attempts_per_s']=0.0 if run['burst']==0 else None
    # Flight-side two-event counter log yields real producer attempts, not recipient delivery.
    log=directory/'attack_load_stats.jsonl'
    if log.exists():
        stats=[json.loads(s) for s in log.read_text().splitlines() if s.strip()]
        summary['attack_log']=stats
        first=next((e for e in stats if e['event']=='first_burst'),None)
        stop=next((e for e in reversed(stats) if e['event']=='stopped'),None)
        summary['attack_stop_confirmed']=stop is not None
        if first and stop and stop['monotonic_s']>first['monotonic_s']:
            duration=stop['monotonic_s']-first['monotonic_s']
            summary['actual_attempts_per_s']=(stop['attempted']-first['attempted'])/duration
            summary['attack_start_elapsed_s']=first['monotonic_s']-run['start_monotonic_s']
            summary['attack_duration_s']=duration
    cfs=(directory/'cfs.log').read_text()
    summary['output_route_disabled']='Failed input status. Disabling route:0' in cfs
    summary['file_requests_accepted']=cfs.count('CF: file transfer successfully initiated')
    guard=directory/'tm_guard.jsonl'
    if guard.exists():
        logs=[json.loads(s) for s in guard.read_text().splitlines() if s.strip()]
        alarms=[e for e in logs if e['event']=='alarm']
        summary['guard_alarm_elapsed_s']=alarms[0]['monotonic_s']-run['start_monotonic_s'] if alarms else None
        drops=[e for e in logs if e.get('policy_dropped',0)>0]
        summary['guard_first_drop_elapsed_s']=drops[0]['monotonic_s']-run['start_monotonic_s'] if drops else None
    errors=[]
    if run['burst'] and not summary.get('attack_stop_confirmed'):errors.append('missing onboard stop evidence/attempt rate')
    summary['file_requests_missing_acceptance']=max(0,len(files)-summary['file_requests_accepted'])
    if not run['burst'] and summary['file_requests_missing_acceptance']:errors.append('normal preflight/command delivery failed')
    if any(f['conflicting_bytes'] for f in files):errors.append('conflicting data for same offset')
    summary['measurement_errors']=errors
    summary['measurement_valid']=not errors
    (directory/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (directory/'reception-curve.json').write_text(json.dumps(curve,indent=2)+'\n')
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);a=p.parse_args();print(json.dumps(report(a.directory),indent=2))
