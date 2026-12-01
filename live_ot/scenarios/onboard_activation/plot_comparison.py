"""Standalone figures with both repeat points; ranges are not confidence intervals."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).resolve().parents[3]/'live_ot/results/onboard-repeat-comparison'
adcs=json.loads((root/'adcs.json').read_text());tm=json.loads((root/'telemetry.json').read_text())
if len(adcs)!=14 or len(tm)!=14:raise SystemExit('Refusing final figures for an incomplete matrix')
colors=['#404040','#d35400','#147d92']
fig,axes=plt.subplots(1,2,figsize=(11,4),constrained_layout=True)
for ax,rows,level,metric,xs,xlabel,ylabel in [(axes[0],adcs,'bias_deg','last10s_mean_sensor_residual_deg',[5,15,30],'Injected estimator bias (deg)','Final 10 s sensor residual (deg)'),(axes[1],tm,'burst','reception_pct',[5,20,100],'Messages per burst (interval_ticks=10)','Unique file-byte reception (%)')]:
 for i,(name,defend) in enumerate([('Normal',None),('Attack / no response',0),('Attack / response',1)]):
  for j,x in enumerate(xs):
   values=[r[metric] for r in rows if r[level]==(0 if defend is None else x) and (defend is None or r['defend']==defend)]
   pos=j+(i-1)*.25
   ax.bar(pos,sum(values)/len(values),width=.23,color=colors[i],alpha=.7,label=name if j==0 else None)
   ax.scatter([pos-.025,pos+.025],values,c='black',s=14,zorder=3)
  ax.set_xticks(range(len(xs)),[str(x) for x in xs]);ax.set_xlabel(xlabel);ax.set_ylabel(ylabel);ax.grid(axis='y',alpha=.2)
 axes[0].set_title('cFS controlled-input ADCS component test')
 axes[1].set_title('Local CFDP Class 1 / TO file transfer (60 s)')
axes[1].set_ylim(0,105);axes[0].legend(fontsize=8)
fig.savefig(root/'comparison.png',dpi=200);fig.savefig(root/'comparison.pdf');plt.close(fig)
