# Satellite Security Testbed

NOS3의 cFS 비행 소프트웨어에서 자세 입력 변조와 텔레메트리 버스트를 구현하고, 탐지·대응 유무에 따른 영향을 측정한 자료다. 아래 목록은 공격 목적별 탐색 구조이며 모든 전술을 실제 침해로 수행했다는 의미는 아니다.

## Attack Scenarios

| Reconnaissance | Resource Development | Initial Access | Execution | Impact |
|---|---|---|---|---|
| ST0001 · 정찰 | ST0002 · 자원 준비 | ST0003 · 초기 접근 | ST0004 · 실행 | ST0009 · 영향 |
| [cFS 앱·메시지·모드 분석](tactic-recon.md) | [ADCS 변경 후보 생성](tactic-resources.md#adcs) | [개발 권한·탑재 전제](tactic-access.md) | [Attitude Spoofing](02-adcs.md) | [실제 자세 지향 오차](tactic-impact.md#adcs) |
| [명령·파일 경로 확인](tactic-recon.md) | [탑재 버스트 모듈 준비](tactic-resources.md#telemetry) | [업데이트 경로의 범위](tactic-access.md) | [Telemetry Flooding](03-telemetry.md) | [CFDP 파일 수신 누락](tactic-impact.md#telemetry) |
| 사전 소스 분석 | 연구자 에뮬레이션 | 권한 보유 가정 | 실제 탑재 앱 실행 | 부분 통합시험 측정 |

## 두 공격 경로

**ADCS:** 개발 권한 전제 → 후보 소스 변경·빌드 → 시험 모듈 적재 → MGR/SC 과학운용 → 자세 입력 편향 → 실제 몸체 오차 → 잔차 감시·정상본 전환.

**텔레메트리:** 사전 탑재 전제 → NAV 앙각 조건 → 탑재 TRIGGER의 SB 명령 → ATTACK HK 버스트 → CF 메시지와 자원 경합 → 파일 수신 누락 → TO 출력 제한.

## 구현·증거

| 문서 | 내용 |
|---|---|
| [환경·권한](01-environment.md) | 호스트 셸과 웹 셸, 외부 빌드 전제 |
| [Attitude Spoofing](02-adcs.md) | 코드·명령·과학모드·증거 |
| [Telemetry Flooding](03-telemetry.md) | NAV 트리거·버스트·파일 수신 |
| [탐지·대응](04-response.md) | 실제 감시 입력·임계치·전환·출력 제한 |
| [최종 결과표](results/00_결과표.md) | 정상 / 공격 무대응 / 공격 대응 |
| [증거 색인](05-evidence.md) | 원시 로그·해시·측정 정의 |
| [코드 변경·병합](06-changes.md) | 기준 커밋 3040a04와 외부 NOS3 변경 |
| [위협 매핑](07-threat-mapping.md) | SPARTA·ATT&CK 적용 근거 |
| [검증 구조](08-assurance.md) | DT·OT 성격과 IV&V 연결 |

## 범위

현재 정량 결과는 실제 cFS·NOS3·42 자세 폐루프 300초 시험과 실제 CF→SB→TO→로컬 UDP 파일 수신 60초 시험이다. 전체 OMNeT 업링크·실제 궤도 진입·공격·탐지·복구를 하나의 실행으로 연결한 결과는 아니다. 초기 접근, 정찰, 지속성, 회피, 횡적 이동 또는 유출 성공을 주장하지 않는다.

## 구조 참조

분류별 공격 목록과 개별 절차 문서의 탐색 방식은 [Damn Vulnerable Drone · Attack Scenarios](https://github.com/nicholasaleks/Damn-Vulnerable-Drone/wiki/Attack-Scenarios)를 참고했다. 본 위키의 분류는 [SPARTA Tactics](https://sparta.aerospace.org/tactic/SPARTA)를 사용한다. DVD의 드론 공격 명령이나 결과를 위성 실험 증거로 사용하지 않는다.
