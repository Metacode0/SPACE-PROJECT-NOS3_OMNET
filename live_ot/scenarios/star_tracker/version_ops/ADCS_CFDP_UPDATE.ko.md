# NOS3·OMNeT 실제 ADCS CFDP 업데이트

## 무엇을 실제로 시험하는가

이 절차는 별도 모사 앱이나 호스트 공유 디렉터리 수신기를 사용하지 않는다. NOS3의 실제
`generic_adcs` 소스에서 reload 호환 후보를 빌드하고, NOS3에 이미 있는 COSMOS CFDP와 cFS CF 앱으로
다음 경로를 통과시킨다.

```text
지상 generic_adcs-v2.so
  → COSMOS CFDP SEND_FILE(Entity 23 → 24, MID 0x1FFD)
  → COSMOS RADIO UDP 6010
  → CryptoLib
  → OMNeT++/INET S-band
  → jn-nos3 generic-radio-sim
  → cFS generic_radio → Software Bus → CF
  → /cf/generic_adcs-v2-실행ID.so
```

Class 2에서는 CF의 ACK·NAK·Finished가 `0x0FFD`로 TO와 같은 무선 경로를 거꾸로 돌아온다.
`CFDP_INT`는 우회 네트워크가 아니라 `SEND_FILE`을 COSMOS 내부 CFDP 엔진에 전달하는 가상 인터페이스다.
실제 PDU는 CmdTlmServer의 `RADIO` 인터페이스에 묶인 `PDU_TX/PDU_RX`가 처리한다.

## 기준본과 후보본

| 역할 | 위치 | 의미 |
|---|---|---|
| 기준본 | `/cf/generic_adcs.so` | NOS3 시작 이미지이며 항상 rollback 대상으로 보존한다. |
| 지상 후보 | `/tmp/nos3/uplink/generic_adcs-v2-실행ID.so` | `jn-gsw`에서 읽을 수 있는 CFDP 원본이다. |
| 탑재 후보 | `/cf/generic_adcs-v2-실행ID.so` | CFDP가 cFS 파일시스템에 만든 파일이다. |

후보는 기존 앱과 같은 `ADCS_AppMain`, Software Bus MID, 센서 입력, 설정 파일을 사용한다. 차이는
유효한 Star Tracker 쿼터니언에 연구 조건인 Z축 +30°를 적용하는 것이다. 빌드 기본값은 0°라서
일반 NOS3 빌드는 기존 동작을 유지한다. 후보 전용 CMake 설정만 `30`과
`st-z-bias-30-v2`를 넣는다.

관련 구현:

- NOS3 `generic_adcs_adac.c`: `GENERIC_ADCS_ST_Z_BIAS_DEG`, 후보 식별 문자열
- NOS3 `generic_adcs` CMakeLists: 후보 전용 빌드 변수
- `build_generic_adcs_update.sh`: 별도 빌드 트리, ABI·식별값·30° 구성품 시험, SHA-256
- `run_adcs_cfdp_update.sh`: CFDP, 해시 비교, reload, 실행 매핑, 텔레메트리, rollback

## 실행

먼저 일반 라이브 테스트베드를 띄우고 OMNeT 시뮬레이션을 실행한다.

```bash
cd /home/nos3/SPACE-PROJECT-NOS3_OMNET
live_ot/scripts/run.sh up
sudo live_ot/simulations/generated/net-up.sh
# Qtenv에서 ▶▶ 또는 프로젝트의 Cmdenv 실행 절차로 OMNeT을 실행
```

Class 2 전체 시험:

```bash
CFDP_CLASS=2 live_ot/scripts/run_adcs_cfdp_update.sh \
  live_ot/results/$(date +%Y%m%d-%H%M%S)-adcs-cfdp-class2
```

Class 1을 따로 시험하려면 `CFDP_CLASS=1`만 바꾼다. Class 1은 수신 확인 없는 전송이고 Class 2는
ACK·NAK와 재전송을 사용하므로, 링크 지연·손실 복구 평가는 Class 2가 주 시험이다.

수동으로 파일 하나만 보내는 명령은 다음과 같다.

```bash
live_ot/nos3/nos3.sh cfdp-send 2 \
  /tmp/nos3/uplink/generic_adcs-v2.so \
  /cf/generic_adcs-v2.so 300
```

그 뒤 reload 명령은 반드시 파일 해시 승인 후 실행한다.

```bash
live_ot/nos3/nos3.sh cmd \
  "CFS_RADIO CFE_ES_RELOAD_APP with APPLICATION 'ADCS', APPFILENAME '/cf/generic_adcs-v2.so'"
```

rollback:

```bash
live_ot/nos3/nos3.sh cmd \
  "CFS_RADIO CFE_ES_RELOAD_APP with APPLICATION 'ADCS', APPFILENAME '/cf/generic_adcs.so'"
```

## 결과 디렉터리

| 파일 | 정보 |
|---|---|
| `artifacts/generic_adcs-baseline.so` | 시험 시작 시 보존한 정상 기준본 |
| `artifacts/generic_adcs-v2.so` | 실제 CFDP로 보낸 후보본 |
| `artifacts/SHA256SUMS` | 두 바이너리의 지상 SHA-256 |
| `artifacts/component-probe.txt` | 단위 쿼터니언 입력에 후보가 +30°를 낸 구성품 시험 |
| `build.log` | 별도 CMake 빌드와 검증 기록 |
| `enable-radio-tm.log` | AOS 뒤 cFS 무선 텔레메트리 출력을 켠 COSMOS 명령 기록 |
| `cfdp.json` | Class, 지상·탑재 경로, COSMOS 성공/실패 카운터와 마지막 파일 |
| `before.json` | 교체 전 무선으로 받은 ADCS HK(수신·명령·명령 오류 카운터) |
| `after.json` | 후보 reload 후 앱이 다시 동작함을 확인한 ADCS HK |
| `rollback.json` | 정상본 rollback 후 앱이 다시 동작함을 확인한 ADCS HK |
| `candidate-maps.txt` | 실행 중 cFE 프로세스가 후보 `.so`를 실제 매핑한 증거 |
| `rollback-maps.txt` | 정상 `generic_adcs.so`로 돌아온 실행 매핑 증거 |
| `report.json` | 해시 일치, 전송 경로, reload·rollback, 앱 HK와 구성품 자세 시험의 최종 판정 |

자세 변화 자체는 `artifacts/component-probe.txt`에서 고정 입력에 대한 후보 계산을 검증한다. 현재
live TO 시작 이미지에는 AD 상세 텔레메트리 MID가 없으므로, 실행 중 확인은 항상 내려오는 ADCS HK와
프로세스 매핑을 사용한다. 저장소의 TO 테이블 수정은 다음 NOS3 재빌드부터 AD 상세 MID도 내리도록 한다.

## 2026-11-28 실제 통합시험 결과

결과는 `live_ot/results/20261128-final-adcs-cfdp-class2/`에 보존했다.

- `report.json`: `PASS`
- 실제 경로: COSMOS CFDP → RADIO → CryptoLib → OMNeT++ → generic_radio → cFS CF
- CFDP: Class 2, 성공 카운터 `3`, 실패 카운터 `0`
- 탑재 파일: `/cf/adcs-v2-104803.so`
- 송신·수신 SHA-256: `0c8b86683b9112615ecd3abd2ae5e77e9bed7a763a5337b00c7a3827dd84135b`
- 후보 실행: `candidate-maps.txt`에서 `/cf/adcs-v2-104803.so`의 실행 매핑 확인
- rollback: `rollback-maps.txt`에서 `/cf/generic_adcs.so`의 실행 매핑 확인
- 앱 상태: 후보와 rollback 뒤 모두 ADCS HK 재수신, 명령 오류 카운터 `0`
- 구성품 계산: `qbn_xyzw=0,0,0.258819045103,0.965925826289`, 즉 Z축 `+30°`

`report.json`이 만들어졌다는 사실만으로 서명 기반 인가가 입증되는 것은 아니다. 현재 러너의 SHA-256은
전송 오류와 다른 바이트의 실행을 검출하는 시험 통제다. 실제 운용 보안에는 서명된 매니페스트,
승인 키, anti-rollback 버전, 이중 슬롯 및 전원 중단 복구 정책이 추가로 필요하다.

## 실패 시 안전 동작

- CFDP 성공 카운터가 오르지 않거나 실패 카운터가 오르면 reload하지 않는다.
- 탑재 파일 SHA-256이 지상 후보와 다르면 reload하지 않는다.
- 후보 reload 이후 오류가 나면 trap이 `/cf/generic_adcs.so`로 rollback을 시도한다.
- 정상 종료도 후보 관측 후 기준본으로 rollback하고 실행 매핑과 ADCS 텔레메트리를 다시 확인한다.
- 기존 `/cf/generic_adcs.so`는 덮어쓰지 않는다.
