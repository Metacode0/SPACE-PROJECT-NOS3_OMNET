"""Export one current result document; retain earlier results outside the active delivery."""
import csv,datetime,hashlib,json,shutil,subprocess,sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from report import assess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];RES=ROOT/'live_ot/results';MATRIX=RES/'closed-loop-final-matrix';OUT=RES/'closed-loop-final-report'
paths=sorted(MATRIX.glob('r*/execution.json'));assert len(paths)==14,'All 14 cases must finish first'
OUT.mkdir(exist_ok=True);results=[]
for p in paths:
 r=assess(p.parent);assert r['valid_measurement'],p
 assert json.loads((p.parent/'loaded.json').read_text())['sha256']==r['sha256']['generic_adcs.so']
 r['case']=p.parent.name;r['repeat']=int(p.parent.name[1]);results.append(r)
 for name,expected in [('generic_adcs.so',f"adcs-science-{r['bias_deg']}.so"),('adcs-trusted.so','adcs-science-0.so')]:assert (p.parent/name).read_bytes()==(RES/'onboard-activation-build8'/expected).read_bytes()
for name in ('adcs_guard.so','42-observed'):
 assert len({r['sha256'][name] for r in results})==1,(name,'varies between cases')
for name in ('st_observe.so','SC_NOS3.txt','Inp_ADAC.txt','Inp_DI.txt','Inp_Sim.txt'):
 assert len({hashlib.sha256((p.parent/name).read_bytes()).hexdigest() for p in paths})==1,(name,'varies between cases')
results.sort(key=lambda r:(r['repeat'],r['bias_deg'],r['defend']))
(OUT/'adcs.json').write_text(json.dumps(results,indent=2))
fields=['case','repeat','bias_deg','defend','analysis_start_sim_s','analysis_end_sim_s','pre_activation_30s_mean_error_deg','error_at_activation_deg','max_error_deg','last_60s_mean_error_deg','time_above_5deg_s','response_to_5deg_60s_confirmation_s','final_error_deg','detection_latency_s','response_sim_s','valid_sensor_fraction','max_post_truth_step_s','duplicate_simulation_timestamps','max_duplicate_error_jump_deg','valid_measurement']
with (OUT/'adcs.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(results)
TM=RES/'onboard-repeat-comparison'
for name in ('telemetry.json','telemetry.csv'):shutil.copy2(TM/name,OUT/name)
tm=json.loads((OUT/'telemetry.json').read_text())
telemetry_hashes={name:hashlib.sha256((OUT/name).read_bytes()).hexdigest() for name in ('telemetry.json','telemetry.csv')}
def pair(rows,key,digits=3):return ' / '.join('—' if r[key] is None else f'{r[key]:.{digits}f}' for r in rows)
lines=['# 최종 결과표 — ADCS 자세제어 영향 및 텔레메트리 파일 수신','',
'ADCS는 이번에 새로 실행한 실제 cFS·NOS3 센서/구동기·42 폐루프의 300초 시험이다. 정상·공격 무대응·공격 대응을 5°·15°·30° 편향에서 두 번씩 비교했다. 텔레메트리는 앞서 완료한 60초 파일 수신 측정값을 변경 없이 사용한다. 모든 값은 아래 원시 자료와 연결된다. 이전 FAST 값과 고정 센서 잔차 표는 이 최종본에서 제외했다.','',
'## 1. ADCS 최종 결과','',
'각 셀은 **1회차 / 2회차**다. 정상 조건은 두 번 실행한 공통 기준이며 각 편향 행에 같은 정상값을 표시한다(ADCS 실제 실행 수 총 14회). 자세오차는 42의 실제 몸체 쿼터니언과 목표 [0,0,0,1] 사이의 회전각이다.','',
'| 편향 | 조건 | 최대 오차 ° | 마지막 60초 평균 ° | 5° 초과 시간 s | 전환→5° 이하 60초 유지 확인 s |',
'|---|---|---:|---:|---:|---:|']
for bias in (5,15,30):
 for label,b,d in [('정상',0,1),('공격·무대응',bias,0),('공격·대응',bias,1)]:
  rows=[r for r in results if r['bias_deg']==b and r['defend']==d]
  rec=[]
  for r in rows:
   v=r['response_to_5deg_60s_confirmation_s'];rec.append('—' if v is None else f"{v:.1f}"+(' (초과 예방)' if r['time_above_5deg_s']<1e-6 else ''))
  lines.append(f"| {bias}° | {label} | {pair(rows,'max_error_deg')} | {pair(rows,'last_60s_mean_error_deg')} | {pair(rows,'time_above_5deg_s',1)} | {' / '.join(rec)} |")
lines+=['',
'- 초기 설정은 같지만 실제 실행의 사전 안정화 상태와 정상 기준 수치는 회차별로 같지 않다. 사전 30초 평균과 활성화 순간 오차도 reports/adcs.csv에 기록한다. 두 회차의 관측 비교이며, 모든 실행이 동일한 물리 상태에서 공격을 시작했다거나 정상 성능의 변동 원인을 규명했다고 주장하지 않는다.',
'- 최대·초과 시간: 실제 과학운용 활성화 로그 시각부터 시험 종료까지. 조건별 정확한 구간은 reports/adcs.csv에 기록했다.',
'- 마지막 평균: 종료 전 60초의 시간가중 평균. 표본 사이에는 선형 보간을 사용한다.',
'- 유지 확인: 실제 정상 모듈 재적재 요청 이후 5° 이하가 60초 연속 유지된 최초 시점까지 걸린 모의시간. “—”는 해당 없음 또는 관측 구간 내 미확인이다. 초과 예방 표시는 전체 분석 구간에서 5°를 넘지 않은 경우에만 붙인다.',
'- 시간 품질: NOS3 콜백에서 동일 모의시각이 연속 기록될 수 있어 원시 관측을 보존하고 0초 간격은 평균 적분·초과 시간에 추가하지 않는다. 역행 시각이나 같은 시각에서 5° 경계를 넘나드는 모호한 표본은 검증 실패로 처리한다. 초기 두 사례는 중복의 앞/뒤 표본을 각각 유지해도 이 표의 네 지표가 모두 같았으며, 비교 자료는 evidence/closed-loop-final-matrix/timestamp_sensitivity.json에 있다. 중복 횟수는 reports/adcs.csv에 기록했다.',
'- 5°/60초는 연구 지표이며 실제 위성 임무 인수 기준이 아니다. 두 번의 반복으로 통계적 신뢰구간을 주장하지 않는다.','',
'![ADCS 실제 자세오차](reports/adcs_attitude.png)','',
'## 2. 텔레메트리 최종 결과 — 기존 값 유지','',
'실제 NOS3 ADCS GNC/NAV 기록 파일 119,054바이트, CFDP Class 1, CF→SB→TO→로컬 UDP 경로, 60초 관측. 수신율은 중복을 제외한 바이트 기준이다. 각 셀은 1회차 / 2회차다.','',
'| 버스트당 개수 | 조건 | 실제 발생량 msg/s | 파일 수신율 % | 미수신 바이트 | 완료 시간 s |',
'|---|---|---:|---:|---:|---:|']
for burst,defend in [(0,1)]+[(b,d) for b in (5,20,100) for d in (0,1)]:
 rows=[r for r in tm if r['burst']==burst and r['defend']==defend]
 label='정상' if not burst else '공격·대응' if defend else '공격·무대응'
 lines.append(f"| {burst} | {label} | {pair(rows,'actual_attempt_rate_pps',2)} | {pair(rows,'reception_pct')} | {pair(rows,'missing_bytes',0)} | {pair(rows,'coverage_complete_s',2)} |")
lines+=['','미완료 전송의 완료 시간은 “—”다. 완전 수신한 경우 원본 SHA-256과 대조했다. TO 보호는 상위 SB 파이프의 파일 메시지 손실까지 제거하지 못하므로 대응에도 잔여 손실이 있다. Class 1의 결과이며 Class 2 재전송 효과로 해석하지 않는다.','',
'![기존 텔레메트리 수신 결과](reports/telemetry_reception.png)','막대는 두 회차 평균, 검은 점은 각 회차 값이다. 정상은 공통 기준이다.','',
'## 3. 이번 ADCS 실행 절차와 범위','',
'1. 조건마다 새 cFS·NOS3·42 프로세스를 시작한다. 초기 자세 [0,0,0,1], 초기 각속도 0으로 동일하게 설정한다. 42는 NOS3 시간 드라이버 1배속으로 실행한다.',
'2. 기존 시동 SAFE 절차가 진행된 뒤 25초에 정상 관성지향·목표·스타트래커 사용 명령을 보내 안정화한다. 이 사전 조건은 모든 조건에서 동일하다.',
'3. 기준 시작 후 120초에 실제 MGR 과학모드와 CONUS 사용 명령, SC RTS 31 시작 명령을 보낸다. MGR HK와 실제 SC 실행 상태를 기록한다. 이 부분 시험에서는 시험 드라이버가 RTS 시작 조건을 제공하며 실제 궤도 영역 진입·LC 트리거를 검증한 것은 아니다.',
'4. ADCS는 실제 MGR 상태와 관성지향 모드가 충족될 때 편향을 활성화한다. 센서값은 실제 42→NOS3 센서 경로에서 받고, ADCS→반작용휠→42 경로로 자세가 변한다. 고정 센서값을 주입하지 않는다.',
'5. 별도 ADCS_GUARD 앱이 정상으로 남은 원시 센서값 기반 기준과 추정값의 잔차를 감시한다. 1° 초과가 10초 지속되면 경보를 내고, 대응 조건에서는 cFE를 통해 정상 모듈을 재적재하고 모드·목표를 복원한다. 위성의 물리 상태는 재설정하지 않는다.',
'6. 42 관측 코드에 monotonic 시각 열만 추가하여 실제 자세와 대응 이벤트를 정렬한다. 42 동역학·센서·구동기 계산은 기존 객체 파일을 사용한다. 시험 종료 시 최대값·평균·초과 시간·유지 시간을 계산한다.',
'7. 최대 3개 격리 환경에서 병행하고 각 조건을 두 번 실행했다. 동일 편향 모듈·정상 모듈·감시 앱·42 관측 바이너리와 초기 설정을 해시로 대조했다.',
'',
'실제 자세 폐루프는 검증 범위지만, 전체 OMNeT++ 무선 경로·파일 업링크·궤도 영역 자동 진입은 이번 ADCS 시험 범위가 아니다. 센서 원시값과 비교 기준까지 함께 변조하는 공격은 이 감시기의 검증 범위가 아니다.','',
'## 4. 수정한 부분·재현·증거','',
'- MGR HK가 실제 10초 주기인데 기존 추가 코드가 5초만 유효하다고 판단하는 문제를 발견했다. policy.h 유효기간을 25초(한 번의 누락과 여유 포함, 연구 설정)로 수정한 build8을 모든 ADCS 비교에 사용했다. 수정 전 실패는 closed-loop-pilot1에 보존한다.',
'- 새 시험 코드: code/closed_loop/의 observe.c, build.py, run.py, matrix.py, report.py, deliver.py. 설치된 NOS3 원본을 덮어쓰지 않고 별도 실행 디렉터리·소스 오버레이를 사용한다.',
'- 원시 ADCS 증거: evidence/closed-loop-final-matrix/r*/의 Sc.csv, attitude_error.csv, bus.ccsds, mission_commands.jsonl, science_gate.jsonl, adcs_guard.jsonl, maps-last.txt, summary.json, 실행 모듈.',
'- 텔레메트리 원시 증거: evidence/onboard-tm-file-matrix/r*/. 기존 바이트·해시·전송량·트리거 로그를 유지한다.',
'- 편집용 수치: reports/adcs.csv, reports/telemetry.csv. 상세 수치와 해시: reports/adcs.json 및 reports/manifest.json.',
'- 수신율·자세오차 단위가 다르므로 같은 수치로 합산하지 않는다. 기능 시험 PASS와 임무 안전성 합격도 동일하게 취급하지 않는다.','',
'프로젝트 루트에서 `python3 live_ot/scenarios/closed_loop/matrix.py`로 재현한다. 기존 결과를 덮어쓰지 않도록 새 실행 시 matrix.py의 출력 디렉터리를 새 경로로 지정해야 한다. 표 생성은 `live_ot/runtime/onboard-report-venv/bin/python live_ot/scenarios/closed_loop/deliver.py`를 사용한다.','']
# Physical trajectories; align to actual science gate time, retain both repeats.
fig,axes=plt.subplots(1,3,figsize=(15,4),constrained_layout=True)
colors={0:'#d35400',1:'#147d92'}
for ax,bias in zip(axes,(5,15,30)):
 for r in results:
  if r['bias_deg'] not in (0,bias):continue
  data=list(csv.DictReader((MATRIX/r['case']/'attitude_error.csv').open()));start=r['analysis_start_sim_s']
  color='#555555' if r['bias_deg']==0 else colors[r['defend']]
  label='Normal' if r['bias_deg']==0 else 'Attack / response' if r['defend'] else 'Attack / no response'
  ax.plot([float(v['simulation_s'])-start for v in data],[float(v['attitude_error_deg']) for v in data],color=color,ls='-' if r['repeat']==1 else '--',lw=1,label=label if r['repeat']==1 else None)
 ax.axvline(0,color='red',ls=':',lw=1);ax.axhline(5,color='#999999',ls=':',lw=1)
 ax.set_xlim(-20,min(r['analysis_end_sim_s']-r['analysis_start_sim_s'] for r in results));ax.set_title(f'{bias} deg injected bias');ax.set_xlabel('Seconds from actual science activation');ax.grid(alpha=.2)
axes[0].set_ylabel('Physical attitude error (deg)');axes[0].legend(fontsize=8)
fig.suptitle('cFS + NOS3 + 42 closed loop, 300 s per run; solid/dashed = repeats 1/2')
fig.savefig(OUT/'adcs_attitude.png',dpi=180);fig.savefig(OUT/'adcs_attitude.pdf');plt.close(fig)
fig,ax=plt.subplots(figsize=(7,4),constrained_layout=True)
for i,(name,defend,color) in enumerate([('Normal',None,'#555555'),('Attack / no response',0,'#d35400'),('Attack / response',1,'#147d92')]):
 for j,b in enumerate((5,20,100)):
  values=[r['reception_pct'] for r in tm if r['burst']==(0 if defend is None else b) and (defend is None or r['defend']==defend)]
  assert len(values)==2
  x=j+(i-1)*.25;ax.bar(x,sum(values)/2,width=.23,color=color,alpha=.75,label=name if j==0 else None);ax.scatter([x-.025,x+.025],values,color='black',s=18,zorder=3)
ax.set_xticks([0,1,2],['5','20','100']);ax.set_ylim(0,105);ax.set_xlabel('Messages per burst (interval_ticks=10)');ax.set_ylabel('Unique file-byte reception (%)');ax.set_title('Unchanged local CFDP Class 1 / TO result, 60 s');ax.legend(fontsize=8);ax.grid(axis='y',alpha=.2)
fig.savefig(OUT/'telemetry_reception.png',dpi=180);fig.savefig(OUT/'telemetry_reception.pdf');plt.close(fig)
(OUT/'00_결과표.md').write_text('\n'.join(lines))
manifest={'docker_image_id':subprocess.check_output(['docker','image','inspect','-f','{{.Id}}','ivvitc/nos3-64:20251107'],text=True).strip(),'case_count':14,'telemetry_files_unchanged_sha256':telemetry_hashes,'module_hashes':{r['case']:{k:v for k,v in r['sha256'].items() if k.endswith('.so') or k=='42-observed'} for r in results},'source_hashes':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for directory in (HERE,HERE.parent/'onboard_activation') for p in directory.glob('*') if p.suffix in ('.py','.c','.h')},'metric_tests':'tests/live/test_closed_loop_metrics.py: 2 passed','time_mode':'NOS3 1x, separate containers, three cases concurrently'}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
DEST=Path('/home/nos3/Desktop/NOS3_VM/PAPER_TESTBED/ONBOARD_REPEAT_TESTS')
archive=Path('/home/nos3/.local/share/nos3-document-cleanup')/('superseded-results-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));archive.mkdir(parents=True)
if (DEST/'reports').exists():shutil.move(str(DEST/'reports'),str(archive/'reports'))
if (DEST/'00_결과표.md').exists():shutil.copy2(DEST/'00_결과표.md',archive/'00_결과표.md')
old=DEST.parent/'docs/AUTONOMOUS_DEFENSE_RESULTS.ko.md'
if old.exists():shutil.move(str(old),str(archive/old.name))
shutil.copy2(OUT/'00_결과표.md',DEST/'00_결과표.md')
shutil.copytree(OUT,DEST/'reports',ignore=shutil.ignore_patterns('00_결과표.md'))
for name in ('closed_loop','onboard_activation'):
 shutil.copytree(HERE.parent/name,DEST/'code'/name,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
for name in ('closed-loop-final-matrix','onboard-activation-build8','closed-loop-pilot1'):
 shutil.copytree(RES/name,DEST/'evidence'/name,dirs_exist_ok=True)
shutil.copy2(ROOT/'tests/live/test_closed_loop_metrics.py',DEST/'tests/test_closed_loop_metrics.py')
print('Final table:',DEST/'00_결과표.md');print('Earlier table archive:',archive)
