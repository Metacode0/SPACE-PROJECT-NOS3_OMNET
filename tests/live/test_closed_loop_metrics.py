"""Analytical synthetic traces test metric arithmetic, not flight functionality."""
import csv,importlib.util,json,math
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('closed_loop_report',ROOT/'live_ot/scenarios/closed_loop/report.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def test_known_threshold_crossing_and_recovery(tmp_path):
 (tmp_path/'execution.json').write_text(json.dumps(dict(returncode=0,bias_deg=10,defend=1,requested_sim_s=300,scope='synthetic_arithmetic_test_only',wall_s=300)))
 with (tmp_path/'Sc.csv').open('w') as f:
  w=csv.writer(f);w.writerow(['Sc_Time','Host_Monotonic','Sc_qn_1','Sc_qn_2','Sc_qn_3','Sc_qn_4'])
  for t in range(301):
   e=10 if 100<=t<=150 else max(0,160-t) if t>150 else 0
   # Sign of a quaternion must not change the resulting attitude error.
   sign=-1 if t%2 else 1;half=math.radians(e)/2
   w.writerow([t,1000+t,0,0,sign*math.sin(half),sign*math.cos(half)])
   if t==150:w.writerow([t,1000+t+.0001,0,0,sign*math.sin(half),sign*math.cos(half)])
 (tmp_path/'science_gate.jsonl').write_text(json.dumps(dict(active=1,monotonic_s=1100))+'\n')
 (tmp_path/'adcs_guard.jsonl').write_text('\n'.join(json.dumps(e) for e in [dict(event='reload_requested',monotonic_s=1150),dict(event='normal_mode_target_confirmed',monotonic_s=1151)]))
 (tmp_path/'mission_commands.jsonl').write_text(json.dumps(dict(rts31_executing=1)))
 (tmp_path/'maps-last.txt').write_text('/generic_adcs.so /adcs_guard.so /adcs-trusted.so')
 (tmp_path/'cfs.log').write_text('synthetic test only')
 for name in ('bus.ccsds','generic_adcs.so','adcs-trusted.so','adcs_guard.so','42-observed'):(tmp_path/name).write_bytes(b'test-only')
 r=m.assess(tmp_path)
 assert r['max_error_deg']==pytest.approx(10)
 assert r['last_60s_mean_error_deg']==pytest.approx(0)
 assert r['time_above_5deg_s']==pytest.approx(55)
 assert r['response_to_5deg_60s_confirmation_s']==pytest.approx(65)
 assert r['recovery_confirmed_sim_s']==pytest.approx(215)
 assert r['duplicate_simulation_timestamps']==1
 with (tmp_path/'Sc.csv').open() as f:reader=csv.DictReader(f);fields=reader.fieldnames;rows=list(reader)
 rows[120]['Sc_Time']='118.5'
 with (tmp_path/'Sc.csv').open('w') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
 with pytest.raises(ValueError,match='moved backwards'):m.assess(tmp_path)

def test_interpolation_rejects_extrapolated_event():
 with pytest.raises(ValueError):m.interp([1,2],[10,20],3)
 assert m.interp([1,2],[10,20],1.5)==15
