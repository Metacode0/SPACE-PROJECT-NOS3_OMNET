# 현재 ADCS·텔레메트리 시험 코드 안내

현재 최종 결과는 `PAPER_TESTBED/ONBOARD_REPEAT_TESTS/00_결과표.md` 한 파일을 사용한다. ADCS는 `closed_loop/`의 실제 cFS·NOS3·42 자세 폐루프 시험이고, 텔레메트리는 기존 파일 수신 시험이다.

## 현재 실행 경로

- ADCS 빌드: `python3 live_ot/scenarios/onboard_activation/build.py <새 빌드 경로>` — 최종 비교는 build8의 0/5/15/30° 모듈을 사용한다.
- ADCS 단일 실행: `python3 live_ot/scenarios/closed_loop/run.py <새 결과 경로> --bias 15 --defend 1 --duration 300`
- ADCS 전체 비교: `python3 live_ot/scenarios/closed_loop/matrix.py` — 정상 공통 기준과 공격 3강도×무대응/대응, 총 7조건×2회, 3개 격리 컨테이너 병행.
- 최종 표 생성: `live_ot/runtime/onboard-report-venv/bin/python live_ot/scenarios/closed_loop/deliver.py`
- 기존 결과 경로를 덮어쓰지 않으므로 재실행할 때 실행기 출력 경로를 새로 지정한다.

## 소스의 역할

| 파일 | 역할 |
|---|---|
| policy.h / science_gate.h | 실제 MGR HK 상태·관성지향 모드에 따라 편향 활성화. HK 10초 주기에 맞춰 유효기간 25초 적용 |
| onboard_trigger_app.c | NAV 위치로 지상국 고도각을 계산하고 탑재 ATTACK에 내부 시작 명령 전송 |
| build.py | 원본 설치 소스를 덮어쓰지 않는 별도 ADCS/TRIGGER 빌드 |
| ../closed_loop/observe.c | 정상 사전 안정화와 실제 MGR·SC RTS31 시작 명령, 버스·SC 실행 증거 기록. 센서값을 만들지 않음 |
| ../closed_loop/build.py | 관측 앱과 monotonic 기록 열을 추가한 42 관측 바이너리 생성 |
| ../closed_loop/run.py / matrix.py | 실제 cFS·센서·구동기·42 폐루프 실행 |
| ../closed_loop/report.py / deliver.py | 실제 자세오차 지표 계산과 최종 문서 생성 |
| run_tm_file.py / report_tm_file.py | 실제 CF Class 1 기록 파일 전송·로컬 수신 및 바이트 평가 |

`fixture.c`, `run_fixture.py`, `run_adcs_matrix.py`의 고정 센서 입력 시험과 `physical_table.py`의 이전 FAST 자료는 과거 검증용이다. 현재 ADCS 최종 자세오차 표를 만드는 경로가 아니다. 이전 finalize.py로 옛 표를 다시 전달하지 않도록 실행을 안내 메시지로 종료한다.

## 실행 범위

ADCS는 실제 센서→ADCS→반작용휠→42 상태 변화가 이어진다. 정상 모듈 재적재 때 물리 상태를 초기화하지 않는다. 과학운용 RTS 시작은 부분 시험 드라이버가 요청하므로 실제 궤도 영역·LC 및 OMNeT++ 업링크 통합시험과 구분한다.

텔레메트리의 기존 60초 Class 1 로컬 수신 결과와 원시 기록은 변경하지 않는다. 실제 무선·Class 2 재전송을 이번 결과로 대신하지 않는다.
