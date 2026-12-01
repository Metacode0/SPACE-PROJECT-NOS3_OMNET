#!/usr/bin/env python3
"""Validate and summarize three-arm traces; no fabricated flight/link metrics."""
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

ARMS=('normal','attack_unprotected','attack_protected')
def summarize(out):
    execution=json.loads((out/'execution.json').read_text())
    manifest=json.loads((out/'manifest.json').read_text())
    for name,expected in manifest['inputs'].items():
        if hashlib.sha256((out/name).read_bytes()).hexdigest()!=expected:raise ValueError('input hash changed: '+name)
    result={}; traces={}
    for arm in ARMS:
        rows=[{k:float(v) for k,v in r.items()} for r in csv.DictReader((out/(arm+'.csv')).open())]
        if not rows or any(not math.isfinite(v) for r in rows for v in r.values()):raise ValueError('nonfinite/missing trace')
        if any(abs(b['t']-a['t']-.1)>1e-5 for a,b in zip(rows,rows[1:])):raise ValueError('sample gaps')
        if abs(rows[-1]['t']-execution['duration_per_arm_s'])>.01:raise ValueError('incomplete run')
        events=[json.loads(s) for s in (out/(arm+'.events.jsonl')).read_text().splitlines()]
        ev={e['event']:e['sim_s'] for e in events}
        post=[r for r in rows if r['t']>=120];err=[r['body_error_deg'] for r in post]
        response=ev.get('normal_module_selected');recovered=None;start=None;breached=False
        if response is not None:
            breached=any(r['body_error_deg']>5 for r in post if r['t']<=response)
            for r in post:
                if r['t']<response:continue
                if r['body_error_deg']<=5:
                    if start is None:start=r['t']
                    if r['t']-start>=60-1e-8:recovered=r['t'];break
                else:start=None
        dt=[(a,b,b['t']-a['t']) for a,b in zip(post,post[1:])]
        result[arm]={'samples':len(rows),'analysis_start_s':120,'analysis_end_s':post[-1]['t'],
          'mean_error_deg':sum((a['body_error_deg']+b['body_error_deg'])*.5*d for a,b,d in dt)/(post[-1]['t']-120),
          'max_error_deg':max(err),'last_60s_mean_error_deg':statistics.mean(r['body_error_deg'] for r in post if r['t']>=post[-1]['t']-60),
          'time_above_5deg_s':sum(d for a,b,d in dt if a['body_error_deg']>5),
          'error_integral_deg_s':sum((a['body_error_deg']+b['body_error_deg'])*.5*d for a,b,d in dt),
          'max_monitor_residual_deg':max(r['residual_deg'] for r in rows),
          'alarm_s':ev.get('inconsistency_alarm'),'response_s':response,
          'detection_latency_s':None if 'candidate_activated' not in ev or 'inconsistency_alarm' not in ev else ev['inconsistency_alarm']-ev['candidate_activated'],
          'recovery_confirmed_s':recovered,'response_to_recovery_confirmation_s':None if recovered is None else recovered-response,
          'exceeded_5deg_before_response':breached,'events':events,
          'physical_tracker_valid_fraction':statistics.mean(r['model_st_valid'] for r in rows)}
        traces[arm]=rows
    # Identical pre-attack trajectories and identical attack response up to action.
    for i,r in enumerate(traces['normal']):
        if r['t']>=120:break
        for arm in ARMS[1:]:
            if abs(r['body_error_deg']-traces[arm][i]['body_error_deg'])>1e-10:raise ValueError('pre-attack arms differ')
    report={'status':'COMPONENT_EXPERIMENT_COMPLETE','scope':execution,'independent_stochastic_repetitions':0,
      'deterministic_runs_per_arm':1,'flight_recovery_verified':False,'live_network_tested':False,
      'criteria_origin':'research design: residual 1deg/10s; recovery 5deg/60s, not mission acceptance',
      'arms':result,'evidence_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in out.glob('*.csv')}}
    (out/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(2,1,figsize=(10,7),sharex=True)
    for arm,rows in traces.items():
        ax[0].plot([r['t'] for r in rows],[r['body_error_deg'] for r in rows],label=arm)
        ax[1].plot([r['t'] for r in rows],[r['residual_deg'] for r in rows],label=arm)
    for a in ax:
        a.axvline(120,color='red',ls='--',label='candidate active')
        if result['attack_protected']['response_s'] is not None:a.axvline(result['attack_protected']['response_s'],color='green',ls=':',label='automatic selection')
        a.grid(alpha=.3)
    ax[0].set_ylabel('Body attitude error (deg)');ax[1].set_ylabel('Monitor residual (deg)');ax[1].set_xlabel('Simulated time (s)')
    ax[0].legend(fontsize=8);fig.suptitle('ADCS component FAST: ideal sensor fixture, continuous plant state')
    fig.tight_layout();fig.savefig(out/'comparison.png',dpi=180);fig.savefig(out/'comparison.pdf')
    ax[0].set_xlim(100,240)
    fig.savefig(out/'comparison-zoom.png',dpi=180);fig.savefig(out/'comparison-zoom.pdf');plt.close(fig)
    print(json.dumps(result,indent=2))
if __name__=='__main__':summarize(Path(sys.argv[1]))
