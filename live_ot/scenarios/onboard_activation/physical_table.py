"""Read-only verification of earlier 42 FAST attitude traces; not a new repeat."""
import csv,hashlib,json,math,statistics
from pathlib import Path
ROOT=Path('/home/nos3/SPACE-PROJECT-NOS3_OMNET')
def verified_table():
 lines=['## ADCS 주 결과 — 자세오차와 회복 성능 (이전 42 FAST 시험)','',
 '아래는 이전 구성요소 M&S 시험의 물리 모델 자세오차다. 각 실행은 모의시간 5,739초, 분석 구간은 120~5,739초, 마지막 평균 구간은 5,679~5,739초다. 목표 쿼터니언은 [0,0,0,1]이다. 강도·조건별 1회 결정론적 실행이며, 이번 MGR 상태 입력 기반 2회 반복 시험의 결과로 표시하지 않는다. 이상적 센서 입력, 120초 공격 모듈 선택 및 모의시간 기반 감시·정상 모듈 선택을 사용한 FAST 구성요소 시험이다. 실제 cFS MGR/LC/SC 또는 OMNeT++ 통합 실행 결과가 아니다.','',
 '| 편향 | 조건 | 최대 오차 ° | 마지막 60초 평균 ° | 5° 초과 시간 s | 전환→5° 이하 60초 유지 확인 s |',
 '|---|---|---:|---:|---:|---:|']
 records=[]
 for bias in (5,15,30):
  path=ROOT/f'live_ot/results/defense-adcs-orbit-{bias}';summary=json.loads((path/'summary.json').read_text())
  for arm,label in [('normal','정상'),('attack_unprotected','공격·무대응'),('attack_protected','공격·대응')]:
   file=path/(arm+'.csv');digest=hashlib.sha256(file.read_bytes()).hexdigest();assert digest==summary['evidence_sha256'][file.name]
   with file.open() as f:rows=[{k:float(v) for k,v in r.items()} for r in csv.DictReader(f)]
   post=[r for r in rows if r['t']>=120];end=post[-1]['t'];assert end==5739
   values={'max_error_deg':max(r['body_error_deg'] for r in post),'last_60s_mean_error_deg':statistics.mean(r['body_error_deg'] for r in post if r['t']>=end-60),'time_above_5deg_s':sum(b['t']-a['t'] for a,b in zip(post,post[1:]) if a['body_error_deg']>5)}
   prior=summary['arms'][arm]
   for key,v in values.items():assert math.isclose(v,prior[key],rel_tol=1e-9,abs_tol=1e-7),(bias,arm,key)
   response=prior['response_s'];recovery=None;start=None
   if response is not None:
    for r in post:
     if r['t']<response:continue
     if r['body_error_deg']<=5:
      if start is None:start=r['t']
      if r['t']-start>=60-1e-8:recovery=r['t']-response;break
     else:start=None
   expected=prior['response_to_recovery_confirmation_s'];assert recovery==expected or (recovery is not None and expected is not None and abs(recovery-expected)<1e-7)
   recovery_label='—' if recovery is None else f'{recovery:.1f}'
   if arm=='attack_protected' and not prior['exceeded_5deg_before_response']:recovery_label+=' (초과 예방)'
   lines.append(f"| {bias}° | {label} | {values['max_error_deg']:.3f} | {values['last_60s_mean_error_deg']:.3f} | {values['time_above_5deg_s']:.1f} | {recovery_label} |")
   records.append(dict(bias_deg=bias,condition=arm,**values,response_to_recovery_confirmation_s=recovery,source_csv=str(file),sha256=digest,scope='prior_FAST_component_one_deterministic_run_not_new_onboard_repeat'))
 lines+=['','5° 초과 시간은 0.1초 표본 간격의 왼쪽 표본 기준으로 집계한다. 5°/60초는 연구 지표이며 실제 임무 인수 기준이 아니다. 유지 확인 시간은 정상 모듈로 전환한 순간부터 계산하며, 5° 대응군의 60초는 초과 예방 확인이지 60초 동안 자세가 틀어졌다는 뜻이 아니다. 원본 CSV 해시 및 각 지표 재계산으로 이전 결과와 일치함을 확인했다.','',
 '근거: PAPER_TESTBED/defense_results/defense-adcs-orbit-{5,15,30}/의 CSV·summary.json. 아래 센서 잔차 보조 표와 측정 대상·시간 구간·실행 방식이 다르다.','']
 return '\n'.join(lines),records
