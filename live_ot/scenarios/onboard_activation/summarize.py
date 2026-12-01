"""Build reviewable repeat tables from saved results; never replace missing runs."""
import csv,hashlib,json
from physical_table import verified_table
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2];RESULTS=ROOT/'live_ot/results'
OUT=RESULTS/'onboard-repeat-comparison';OUT.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text())
def fmt(x):return '—' if x is None else f'{x:.3f}'
adcs=[];tm=[]
for p in sorted((RESULTS/'onboard-adcs-matrix').glob('r*/result.json')):
 r=read(p);r['case']=p.parent.name
 observations=[json.loads(line) for line in (p.parent/'fixture.jsonl').read_text().splitlines()]
 valid=[e for e in observations if e.get('event')=='observation' and e.get('valid') and isinstance(e.get('residual_deg'),(int,float))]
 post=[e['residual_deg'] for e in valid if 6<=e['elapsed_s']<45]
 tail=[e['residual_deg'] for e in valid if 35<=e['elapsed_s']<45]
 assert post and tail and abs(sum(tail)/len(tail)-r['last10s_mean_sensor_residual_deg'])<1e-8
 r.update(post_activation_mean_sensor_residual_deg=sum(post)/len(post),post_activation_samples=len(post),final_sensor_residual_deg=valid[-1]['residual_deg'],final_observation_elapsed_s=valid[-1]['elapsed_s'],mean_definition='arithmetic mean of valid received observations; post [6,45)s; tail [35,45)s; not time-weighted')
 adcs.append(r)
for p in sorted((RESULTS/'onboard-tm-file-matrix').glob('r*/summary.json')):
 r=read(p);r['case']=p.parent.name;tm.append(r)
adcs.sort(key=lambda r:(r['case'].split('-')[0],r['bias_deg'],r['defend']))
tm.sort(key=lambda r:(r['case'].split('-')[0],r['burst'],r['defend']))
for name,rows in [('adcs',adcs),('telemetry',tm)]:
 (OUT/f'{name}.json').write_text(json.dumps(rows,indent=2))
 keys=['case','bias_deg','burst','defend','passed','valid_measurement','peak_sensor_residual_deg','last10s_mean_sensor_residual_deg','post_activation_mean_sensor_residual_deg','final_sensor_residual_deg','final_observation_elapsed_s','alarm_from_science_activation_s','normal_confirmation_from_science_activation_s','actual_attempt_rate_pps','reception_pct','missing_bytes','coverage_complete_s','reconstructed_sha256_matches','alarm_latency_s','policy_dropped']
 with (OUT/f'{name}.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore');w.writeheader();w.writerows(rows)
lines=['# 탑재 공격 활성화·대응 부분 시험: 2회 반복 비교','',f'완료된 결과: ADCS {len(adcs)}/14회, 텔레메트리 {len(tm)}/14회. 누락된 시험은 완료로 처리하지 않는다.','',
'## 시험 범위','',
'- 실제 cFS 코어와 ADCS·ADCS_GUARD 또는 TRIGGER·ATTACK·TO·CF 모듈을 격리된 컨테이너에서 실행했다. 각 조건은 새 프로세스로 시작했다.',
'- MGR/센서/NAV 입력은 시험 fixture가 제공한다. 실제 MGR→LC→SC 실행, 궤도 진입, 업링크, OMNeT++ 및 무선 링크는 이번 시험에 포함하지 않는다.',
'- ADCS 감시는 정상으로 남은 원시 센서값을 비교 기준으로 사용한다. 원시 센서와 비교 기준까지 동시에 조작된 경우의 탐지 성능은 이 시험으로 증명하지 않는다.',
'- ADCS 수치는 센서 기반 추정값의 편향 잔차다. 42 물리 모델의 자세오차·임무 지향성 회복량으로 인용하면 안 된다.',
'- 텔레메트리 경로는 실제 CF 앱 → SB → 실제 TO/SDLS 프레임 → 컨테이너 내부 UDP → 파일 바이트 재조립이다. CFDP Class 1이며 ACK/NAK 재전송이 있는 Class 2와 구분한다.',
'- 파일 바이트 재조립기는 알려진 송신 파일의 크기와 해시를 사용한다. 수신 완료 시간은 바이트 커버리지 완료이며 CFDP 트랜잭션 종료 확인 시간이 아니다.',
'- 두 번의 일치 여부는 제한된 반복성 확인이다. 통계적 신뢰도나 통합 시험 합격을 의미하지 않는다. 두 시험군은 같은 호스트에서 병행되었고, 각 시험군 내부의 조건은 순차 실행했다.','',
verified_table()[0],'## ADCS 보조: 탑재 기능의 정상 / 공격 무대응 / 공격 대응','',
'입력: 초기 SAFE, 3초에 SCIENCE(영역 밖), 6초에 CONUS 과학운용 상태. ADCS는 관성지향 모드. 총 45초 동안 실제 ADCS 앱이 동작한다. 활성화 이후 평균은 시험 시작 후 6초 이상 45초 미만, 마지막 10초 평균은 35초 이상 45초 미만의 유효 관측값 산술평균이다(시간가중평균 아님). 마지막 값은 종료 직전 마지막 유효 관측값이며 관측 시각을 함께 기록한다. 감시 앱은 공격 시각을 입력받지 않고 잔차 1° 초과가 10초 지속될 때 경보를 발생시킨다. 대응 조건에서는 정상 ADCS 모듈을 cFE로 재적재하고 모드·목표 복원을 확인한다. 정상 센서 입력은 고정된 이상적 쿼터니언이며 실제 궤도 센서가 아니다.','',
'| 회차 | 공격 편향 | 조건 | 최대 센서 잔차(°) | 활성화 이후 평균(°) | 마지막 10초 평균(°) | 마지막 값(°) | 마지막 관측(s) | 활성화 후 탐지(s) | 정상 모듈·모드 확인(s) | 검사 |',
'|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|']
for r in adcs:
 cond='정상' if not r['bias_deg'] else ('공격 대응' if r['defend'] else '공격 무대응')
 lines.append(f"| {r['case'].split('-')[0]} | {r['bias_deg']} | {cond} | {fmt(r['peak_sensor_residual_deg'])} | {fmt(r['post_activation_mean_sensor_residual_deg'])} | {fmt(r['last10s_mean_sensor_residual_deg'])} | {fmt(r['final_sensor_residual_deg'])} | {fmt(r['final_observation_elapsed_s'])} | {fmt(r['alarm_from_science_activation_s'])} | {fmt(r['normal_confirmation_from_science_activation_s'])} | {'PASS' if r['passed'] else 'FAIL'} |")
lines+=['','## 텔레메트리: 동일 파일 60초 전송 관측','',
'파일은 기존 NOS3 DS에서 실제 수집한 ADCS GNC/NAV 기록 dt2000001002228.ds(119,054바이트)이다. 임의로 채운 파일이 아니다. 이번 부분 시험에서는 이 한 파일만 사용했다. EVS 파일까지 합한 이전 134,330바이트 묶음과 혼동하지 않는다.',
'초기 NAV는 가시권 밖이고 10초부터 고흥 지상국 직상공 위치를 제공한다. 탑재 TRIGGER가 고도각 8° 이상을 판정하여 ATTACK에 내부 시작 명령을 한 번 전송한다. 정상 조건에서는 TRIGGER를 적재하지 않으며 TO 보호는 켠다. 버스트 주기는 interval_ticks=10으로 고정하고 실제 발생률은 ATTACK 시작/종료 누계로 계산한다. 파일 요청 시점부터 60초를 관측하고, 이후 부하 종료 명령은 시험 종료 정리이며 방어 동작이 아니다.',
'TO 보호는 MID 0x09F0에 설정된 초당 50개 기준과 2개 관측 구간 조건을 사용한다. MID는 출처에 대한 인증이 아니라 메시지 분류이며, 다른 MID 또는 상위 SB 자원 고갈까지 방어한다고 주장하지 않는다. 임계값은 연구 설정이다.',
'수신율=중복을 제외한 파일 바이트/119,054. 완료 시간은 전체 바이트가 수신된 시점이며 완전 수신 시 SHA-256을 대조한다. 미완료는 60초 완료로 대체하지 않는다.','',
'| 회차 | 버스트당 개수 | 조건 | 실제 msg/s | 파일 수신율(%) | 미수신(bytes) | 완료(s) | 해시 일치 | 탐지(s) | 제한 메시지 누계* |',
'|---|---:|---|---:|---:|---:|---:|---|---:|---:|']
for r in tm:
 cond='정상' if not r['burst'] else ('공격 대응' if r['defend'] else '공격 무대응')
 lines.append(f"| {r['case'].split('-')[0]} | {r['burst']} | {cond} | {fmt(r['actual_attempt_rate_pps'])} | {fmt(r['reception_pct'])} | {r['missing_bytes']} | {fmt(r['coverage_complete_s'])} | {r['reconstructed_sha256_matches']} | {fmt(r['alarm_latency_s'])} | {r['policy_dropped']} |")
lines+=['','* 제한 메시지 수는 TO의 마지막 주기적 스냅샷이며 정확한 60초 코호트의 파일 손실량이 아니다. 파일 수신율 계산에는 사용하지 않는다.','',
'## 변경·재현·증거','',
'- 코드: live_ot/scenarios/onboard_activation/. build.py가 설치된 정상 소스를 덮어쓰지 않고 별도 ADCS 모듈을 만든다.',
'- 이번 로그 수정: fixture.c의 비유효 초기 잔차 nan을 JSON null로 기록. 유효하지 않은 센서값을 정상 0°로 바꾸지 않는다.',
'- run_adcs_matrix.py: 정상 1조건 + 5°/15°/30° × 무대응/대응 = 7조건, 각각 2회.',
'- run_tm_matrix.py: 정상 1조건 + 버스트 5/20/100 × 무대응/대응 = 7조건, 각각 2회. 두 번째 반복에서는 무대응/대응 순서를 반대로 한다.',
'- report_tm_file.py는 이 테스트베드의 길이 1790, SPI=5 clear TM 프레임만 해석한다. 다른 보안 형식은 오류로 거부한다. 캡처 프레임 수를 파일 수신량으로 대체하지 않는다.',
'- ADCS 원시 자료: live_ot/results/onboard-adcs-matrix/r*/ 안의 fixture.jsonl, adcs_guard.jsonl, science_gate.jsonl, cfs.log, result.json, 사용한 .so.',
'- TM 원시 자료: live_ot/results/onboard-tm-file-matrix/r*/ 안의 udp-frames.jsonl, onboard_trigger.jsonl, attack_load_stats.jsonl, tm_guard.jsonl, cfs.log, summary.json, mission.ds, 완전 수신 시 received.ds.',
'- 정상 파일 수신 예비시험과 수신기 검증: onboard-tm-file-pilot/; 프레임 누락 시험과 다른 보안 형식 거부 시험을 포함한다.',
'- 기존 활성화 보조 시험 두 번: onboard-activation-repeat1/result.json 및 onboard-activation-repeat2/result.json. 이 8항목 트리거 확인은 위 비교표와 별도다.',
'- 모듈/소스 해시: 이 디렉터리의 hashes.json. 통합시험에서 동일 모듈 사용 여부를 비교한다.','',
'## 다음 통합시험에 남긴 항목','',
'실제 MGR 명령→LC/SC→과학영역 활성화, 실제 NAV 가시권, 동일 모듈 업링크/적재, 42의 실제 자세오차 회복, OMNeT++/무선 경로의 파일 수신, Class 2 재전송을 별도로 확인해야 한다. 이번 결과만으로 이 항목의 성공을 주장하지 않는다.','']
(OUT/'RESULTS.ko.md').write_text('\n'.join(lines))
hashes={}
for directory in [HERE,RESULTS/'onboard-activation-build7',RESULTS/'onboard-adcs-matrix',RESULTS/'onboard-tm-file-matrix']:
 for p in directory.rglob('*'):
  if p.is_file() and p.suffix in ('.so','.c','.h','.py'):
   hashes[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
(OUT/'hashes.json').write_text(json.dumps(hashes,indent=2))
print({'adcs_cases':len(adcs),'tm_cases':len(tm),'adcs_pass':all(r['passed'] for r in adcs),'tm_valid':all(r['valid_measurement'] for r in tm)})
