# 결과와 증거 구조

[최종 결과표](results/00_결과표.md)는 ADCS 14회와 기존 텔레메트리 14회 결과를 포함한다. 정상 두 회는 각 편향의 공통 기준으로 반복 표시한다.

| 저장 위치 | 내용 |
|---|---|
| results/reports/adcs.csv, adcs.json | 실제 자세오차 지표 |
| results/reports/telemetry.csv, telemetry.json | 기존 파일 수신 결과, 수치 변경 없음 |
| results/reports/manifest.json | 결과·모듈·소스 해시 |
| evidence-index.json | 로컬 원시 파일의 경로·크기·SHA-256 |
| live_ot/results/closed-loop-final-matrix/r*/ | ADCS 원시 물리 기록·명령·탑재 상태 |
| live_ot/results/onboard-tm-file-matrix/r*/ | 텔레메트리 원시 프레임·부하·트리거 |

원시 기록은 로컬 VM 및 바탕화면 `PAPER_TESTBED/ONBOARD_REPEAT_TESTS/evidence`에 보존한다. Git에는 수치·그림·해시 인덱스를 포함하고 대용량 원시 로그와 실행 바이너리는 포함하지 않는다.

## 측정 구간

ADCS는 1배속 300초이며 공격 활성화 이후 약 176초를 분석한다. 마지막 평균은 종료 전 60초 시간가중 평균이다. 초과 시간은 5° 교차점 선형 보간으로 계산한다. 동일 모의시각 중복은 원본을 보존하고 0초 간격으로 처리한다. 역행 시각과 중복 시각의 모호한 임계치 교차는 검증 실패로 처리한다.

정상 두 회의 마지막 평균은 0.206°와 1.892°로 다르다. 설정은 같지만 공격 전 실제 상태가 완전히 일치하지 않으며 원인은 확정하지 않았다. 각 실행의 사전 30초 평균과 활성화 시점 오차를 CSV에 포함한다. 두 회 반복을 통계적 신뢰구간으로 해석하지 않는다.
