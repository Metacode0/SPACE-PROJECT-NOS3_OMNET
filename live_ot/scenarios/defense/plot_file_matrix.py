#!/usr/bin/env python3
"""Plot measured repeated file-transfer outcomes, never replace censored times."""
import argparse
import csv
import json
from pathlib import Path
import statistics
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

COLORS={'normal':'#4b5563','unprotected':'#d1495b','protected':'#007f73'}
LABELS={'normal':'Normal','unprotected':'Attack, no protection','protected':'Attack, protected'}

def main():
    p=argparse.ArgumentParser();p.add_argument('matrix',type=Path);a=p.parse_args()
    rows=[]
    for f in sorted(a.matrix.glob('*/measurement/summary.json')):
        s=json.loads(f.read_text());s['trial']=f.parent.parent.name;rows.append((f,s))
    if not rows:raise ValueError('no measured outcomes')
    groups={}
    for f,s in rows:groups.setdefault((s['condition'],s['burst']),[]).append(s)
    aggregate=[]
    for (condition,burst),values in groups.items():
        rates=[v['actual_attempts_per_s'] for v in values if v['actual_attempts_per_s'] is not None]
        percents=[v['reception_pct'] for v in values]
        completed=[v['all_files_verified_s'] for v in values if v['all_files_verified_s'] is not None]
        aggregate.append(dict(condition=condition,burst=burst,repetitions=len(values),
                              valid_measurements=sum(v['measurement_valid'] for v in values),
                              actual_pps_mean=statistics.mean(rates) if rates else None,
                              reception_pct_mean=statistics.mean(percents),reception_pct_min=min(percents),reception_pct_max=max(percents),
                              all_files_completed_runs=len(completed),completion_s_mean_for_completed=statistics.mean(completed) if completed else None,
                              output_route_disabled_runs=sum(v['output_route_disabled'] for v in values)))
    (a.matrix/'aggregate.json').write_text(json.dumps(aggregate,indent=2)+'\n')
    with (a.matrix/'aggregate.csv').open('w',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(aggregate[0]));w.writeheader();w.writerows(aggregate)
    bursts=sorted({s['burst'] for _,s in rows if s['burst']})
    fig,axes=plt.subplots(1,len(bursts),figsize=(5*len(bursts),4),squeeze=False)
    for ax,burst in zip(axes[0],bursts):
        for condition in COLORS:
            selected=[(f,s) for f,s in rows if s['condition']==condition and (s['burst']==burst or condition=='normal')]
            for i,(f,s) in enumerate(selected):
                curve=json.loads((f.parent/'reception-curve.json').read_text())
                x=[e['elapsed_s'] for e in curve]+[s['deadline_s']]
                y=[e['reception_pct'] for e in curve]+[curve[-1]['reception_pct']]
                ax.step(x,y,where='post',color=COLORS[condition],alpha=.75,label=LABELS[condition] if i==0 else None)
        ax.set(title=f'{burst} messages / 100 ms (configured)',xlabel='Time since request sequence started (s)',ylabel='Unique file bytes received (%)',ylim=(-2,102))
        ax.grid(alpha=.2);ax.legend(fontsize=8)
    fig.suptitle('Actual NOS3–OMNeT++–COSMOS file downlink; all measured repetitions')
    fig.tight_layout();fig.savefig(a.matrix/'reception-curves.png',dpi=180);fig.savefig(a.matrix/'reception-curves.pdf');plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4))
    for condition in COLORS:
        selected=[s for s in aggregate if s['condition']==condition]
        x=[s['actual_pps_mean'] for s in selected];y=[s['reception_pct_mean'] for s in selected]
        error=[[s['reception_pct_mean']-s['reception_pct_min'] for s in selected],[s['reception_pct_max']-s['reception_pct_mean'] for s in selected]]
        ax.errorbar(x,y,yerr=error,fmt='o-',capsize=4,color=COLORS[condition],label=LABELS[condition])
    ax.set(xlabel='Measured producer attempts per second',ylabel='File bytes received by deadline (%)',ylim=(-3,103),title='Mean and min–max of measured repetitions')
    ax.legend();ax.grid(alpha=.2);fig.tight_layout();fig.savefig(a.matrix/'load-vs-reception.png',dpi=180);fig.savefig(a.matrix/'load-vs-reception.pdf');plt.close(fig)
    print(json.dumps(aggregate,indent=2))

if __name__=='__main__':main()
