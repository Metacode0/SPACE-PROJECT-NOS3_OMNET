"""Plots observed local output frames, never relabels them as ground packets."""
import json
from pathlib import Path
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
fig,axes=plt.subplots(2,1,figsize=(10,7),sharex=True)
for arm in ('normal','unprotected','protected'):
    p=root/('defense-tm-v2-'+arm)
    events=[json.loads(s) for s in (p/'driver.jsonl').read_text().splitlines()]
    start=next(e['monotonic_s'] for e in events if e['event']=='attack_command_or_normal_marker')
    samples=[json.loads(s) for s in (p/'tm_guard.jsonl').read_text().splitlines()]
    samples=[s for s in samples if 'admitted' in s]
    axes[0].step([s['monotonic_s']-start for s in samples],[s['admitted'] for s in samples],where='post',label=arm)
    frames=[json.loads(s) for s in (p/'udp-frames.jsonl').read_text().splitlines()]
    bins=list(range(-10,31));counts=[sum(b<=f['monotonic_s']-start<b+1 for f in frames) for b in bins]
    axes[1].step(bins,counts,where='post',label=arm)
for ax in axes:
    ax.axvline(0,ls='--',color='red');ax.axvline(20,ls=':',color='gray');ax.legend();ax.grid(alpha=.3)
axes[0].set_ylabel('TO admitted messages (cumulative)');axes[1].set_ylabel('Local UDP frames per 1 s')
axes[1].set_xlabel('Wall-clock seconds from exposure marker')
fig.suptitle('Actual cFS TO policy test: local output only, no OMNeT / ground packet metrics')
fig.tight_layout();fig.savefig(out/'tm-local-comparison.png',dpi=180);fig.savefig(out/'tm-local-comparison.pdf')
