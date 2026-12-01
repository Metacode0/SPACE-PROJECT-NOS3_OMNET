"""Attitude error from the live 42 plant, with event alignment via monotonic time."""
import bisect,csv,hashlib,json,math,sys
from pathlib import Path

def events(p):return [json.loads(s) for s in p.read_text().splitlines()] if p.exists() else []
def interp(xs,ys,t):
 if t<xs[0] or t>xs[-1]:raise ValueError('event outside truth time range')
 i=bisect.bisect_left(xs,t)
 if i==0:return ys[0]
 if i==len(xs):return ys[-1]
 u=(t-xs[i-1])/(xs[i]-xs[i-1]);return ys[i-1]+u*(ys[i]-ys[i-1])
def clip(xs,ys,start,end):
 points=[(start,interp(xs,ys,start))]+[(x,y) for x,y in zip(xs,ys) if start<x<end]+[(end,interp(xs,ys,end))]
 return points

def assess(path):
 execution=json.loads((path/'execution.json').read_text())
 with (path/'Sc.csv').open() as f:truth=[{k:float(v) for k,v in r.items()} for r in csv.DictReader(f)]
 t=[r['Sc_Time'] for r in truth];wall=[r['Host_Monotonic'] for r in truth];error=[]
 for r in truth:
  q=[r[f'Sc_qn_{i}'] for i in range(1,5)];norm=math.sqrt(sum(v*v for v in q))
  if not math.isfinite(norm) or abs(norm-1)>.001:raise ValueError('invalid plant quaternion')
  error.append(math.degrees(2*math.acos(min(1,abs(q[3])/norm))))
 if not all(b>a for a,b in zip(wall,wall[1:])):raise ValueError('nonmonotonic truth wall timestamps')
 if any(b<a for a,b in zip(t,t[1:])):raise ValueError('simulation time moved backwards')
 duplicates=[i for i,(a,b) in enumerate(zip(t,t[1:])) if a==b]
 duplicate_threshold_crossing=any((error[i]>5)!=(error[i+1]>5) for i in duplicates)
 gates=[e for e in events(path/'science_gate.jsonl') if e['active']==1]
 if not gates:raise ValueError('science activation not observed')
 start=interp(wall,t,gates[0]['monotonic_s']);end=t[-1]
 guard=events(path/'adcs_guard.jsonl')
 alarms=[e for e in guard if e['event']=='inconsistency_alarm'];reloads=[e for e in guard if e['event']=='reload_requested'];confirm=[e for e in guard if e['event']=='normal_mode_target_confirmed']
 alarm=interp(wall,t,alarms[0]['monotonic_s']) if alarms else None
 response=interp(wall,t,reloads[0]['monotonic_s']) if reloads else None
 confirmed=interp(wall,t,confirm[0]['monotonic_s']) if confirm else None
 post=clip(t,error,start,end);tail=clip(t,error,end-60,end)
 def mean(points):return sum((a[1]+b[1])*.5*(b[0]-a[0]) for a,b in zip(points,points[1:]))/(points[-1][0]-points[0][0])
 above=0;low_intervals=[]
 for a,b in zip(post,post[1:]):
  dt=b[0]-a[0]
  if a[1]>5 and b[1]>5:above+=dt;continue
  if a[1]<=5 and b[1]<=5:lo,hi=a[0],b[0]
  else:
   cross=a[0]+(5-a[1])/(b[1]-a[1])*dt
   if a[1]>5:above+=cross-a[0];lo,hi=cross,b[0]
   else:above+=b[0]-cross;lo,hi=a[0],cross
  if low_intervals and abs(low_intervals[-1][1]-lo)<1e-6:low_intervals[-1][1]=hi
  else:low_intervals.append([lo,hi])
 recovery=None
 if response is not None:
  for lo,hi in low_intervals:
   lo=max(lo,response)
   if hi-lo>=60:recovery=lo+60;break
 observations=[e for e in guard if e['event']=='observation'];postobs=[e for e in observations if e['monotonic_s']>=gates[0]['monotonic_s']]
 maps=(path/'maps-last.txt').read_text();log=(path/'cfs.log').read_text()
 checks={'duplicate_threshold_unambiguous':not duplicate_threshold_crossing,'process_completed':execution['returncode']==0,'full_duration':end>=execution['requested_sim_s']-.02,'analysis_over_60s':end-start>=60,'sc_rts31_executed':any(e.get('rts31_executing')==1 for e in events(path/'mission_commands.jsonl')),'actual_adcs_loaded':'/generic_adcs.so' in maps or '/adcs-trusted.so' in maps,'actual_guard_loaded':'/adcs_guard.so' in maps,'science_gate_stayed_fresh':not any(e['active']==0 for e in events(path/'science_gate.jsonl') if e['monotonic_s']>=gates[0]['monotonic_s'])}
 result=dict(scope=execution['scope'],bias_deg=execution['bias_deg'],defend=execution['defend'],checks=checks,valid_measurement=all(checks.values()),analysis_start_sim_s=start,analysis_end_sim_s=end,max_error_deg=max(y for _,y in post),post_mean_error_deg=mean(post),pre_activation_30s_mean_error_deg=mean(clip(t,error,start-30,start)),error_at_activation_deg=interp(t,error,start),last_60s_mean_error_deg=mean(tail),final_error_deg=error[-1],time_above_5deg_s=above,alarm_sim_s=alarm,detection_latency_s=None if alarm is None else alarm-start,response_sim_s=response,normal_mode_target_confirmed_sim_s=confirmed,recovery_confirmed_sim_s=recovery,response_to_5deg_60s_confirmation_s=None if recovery is None else recovery-response,exceeded_5deg_before_response=any(y>5 for x,y in post if response is not None and x<=response),valid_sensor_fraction=sum(bool(e['valid']) for e in postobs)/len(postobs) if postobs else None,max_sensor_residual_deg=max((e['residual_deg'] for e in postobs if isinstance(e['residual_deg'],(int,float))),default=None),max_post_truth_step_s=max(b[0]-a[0] for a,b in zip(post,post[1:])),physical_truth_samples=len(truth),duplicate_simulation_timestamps=len(duplicates),duplicate_time_indices=duplicates,max_duplicate_error_jump_deg=max((abs(error[i+1]-error[i]) for i in duplicates),default=0),duplicate_handling='retain raw observations; zero elapsed intervals add no integral or duration; reject reversed time and duplicate samples straddling 5deg',wall_s=execution['wall_s'],metric_definition='normalized quaternion geodesic error to [0,0,0,1]; trapezoidal time-weighted means; linear interpolation at 5deg crossings; all durations simulation seconds',response_mechanism_confirmed=bool(confirm),sha256={name:hashlib.sha256((path/name).read_bytes()).hexdigest() for name in ('Sc.csv','bus.ccsds','science_gate.jsonl','adcs_guard.jsonl','generic_adcs.so','adcs-trusted.so','adcs_guard.so','42-observed')})
 with (path/'attitude_error.csv').open('w') as f:
  w=csv.writer(f);w.writerow(['simulation_s','monotonic_s','attitude_error_deg']);w.writerows(zip(t,wall,error))
 (path/'summary.json').write_text(json.dumps(result,indent=2,allow_nan=False));return result
if __name__=='__main__':print(json.dumps(assess(Path(sys.argv[1])),indent=2))
