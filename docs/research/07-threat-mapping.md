# 공격 단계별 위협 매핑

매핑은 시험 행위에 대한 분석이다. 기법 ID만으로 계정 침해나 전체 공격 성공을 입증하지 않는다.

## MITRE ATT&CK

| 단계 | ID | 적용 상태 |
|---|---|---|
| A0 개발·릴리스 권한 | [T1078](https://attack.mitre.org/techniques/T1078/) | 유효 권한 보유 전제. 탈취 절차 미실행 |
| A1 배포 후보 변경 | [T1195.002](https://attack.mitre.org/techniques/T1195/002/) | 공급망 소프트웨어 변경 모델 |
| A4 자세 계산 편향 | [T1565.003](https://attack.mitre.org/techniques/T1565/003/) | 실행 중 데이터 변경의 분석적 대응. 실제 관측은 내부 자세 계산 변조 |
| 센서 전송선로 주입 | T1565.002 | 이번 구현·결과에서 제외 |
| T3 버스트 자원 경합 | T1498 | 무선 대역폭 소진을 측정하지 않아 네트워크 DoS 확정 매핑에서 제외 |

## SPARTA

| 단계 | ID | 적용 상태 |
|---|---|---|
| A1 변경 후보 배포 모델 | IA-0001.02 | Software Supply Chain |
| A1/A4 변경 코드 실행 | IMP-0012 | Software, Firmware, or Programmable Logic Manipulation |
| A4 자세 데이터 무결성 | IMP-0010 | Data Manipulation · 처리 자세값 변경의 보조 분류 |
| T3 자원 경합 | IMP-0013 | Resource Exhaustion or Contention · SB/출력 경합의 분석적 대응 |
| 조건부 탑재 코드 실행 | [EX-0010](https://sparta.aerospace.org/technique/EX-0010/) | Malicious Code · 과학모드 또는 NAV 조건에서 실행 |
| 자세 입력 편향 | [EX-0014.03](https://sparta.aerospace.org/technique/EX-0014/03/) | Spoofing: Sensor Data · 소프트웨어 내부 편향 에뮬레이션. 외부 센서/선로 침해 아님 |
| 위치 기반 버스트 발동 | EX-0002 | PNT Geofencing · 통제 NAV 입력으로 조건을 시험 |
| HK 메시지 버스트 | [EX-0013.01](https://sparta.aerospace.org/technique/EX-0013/01/) | Flooding: Valid Commands · 공식 설명의 정상 형식 내부 버스/HK 메시지 과다 발생에 대응 |

공식 [SPARTA 목록](https://sparta.aerospace.org/technique/SPARTA) 및 [위험 점수 목록](https://sparta.aerospace.org/notional-risk-scores). 2026-12-01 확인에서는 공식 검색 색인으로 IA-0001.02와 IMP-0012의 명칭을 대조했으며, IMP-0010·IMP-0013은 추가로 공식 Impact 목록과 v4.0 변경 기록의 검색 수록 내용에서 명칭·범위를 대조했다. 개별 기법 상세 페이지의 전수 확인을 뜻하지 않는다.

## 순서

```text
ADCS: 개발 권한 전제 → 후보 소스 변경 → 빌드 → 탑재 → 과학모드 활성화
      → 자세 입력 변조 → 실제 자세 이탈 → 잔차 탐지 → 정상본 전환 → 수렴
TM: 사전 탑재 전제 → NAV 수신 → 앙각 조건 충족 → SB 부하 명령
    → HK 버스트 → CF 파일과 자원 경합 → 수신 누락 → TO 제한 → 잔여 손실 측정
```

이번 결과에서 탑재는 부분시험 시작 적재이며, 앞선 통합 업링크와 한 실행으로 이어진 증거는 없다.

`EX-0013.01`의 적용은 지상 telecommand를 반복 전송했다는 뜻이 아니다. 이 시험의 TRIGGER는 시작 명령을 한 번 보내고 ATTACK이 HK 메시지를 반복 생성한다. `EX-0014.03`은 제어 입력의 편향 효과를 소프트웨어에서 재현한 것으로, 주입 위치를 상세 절차에 명시한다.
