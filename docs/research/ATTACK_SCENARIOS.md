# Satellite Security Testbed

NOS3의 cFS 기반 비행 소프트웨어를 대상으로 수행한 공격 절차와 시험 결과다. 공격 목록에서 항목을 선택하면 준비 사항, 수정 코드, 실행 명령, 실제 로그와 결과로 이동한다.

## Contents

- [Test Environment](#test-environment)
- [Attack Scenarios](#attack-scenarios)
- [Malicious Code](#malicious-code)
- [PNT Geofencing](#pnt-geofencing)
- [Attitude Spoofing](#attitude-spoofing)
- [Telemetry Flooding](#telemetry-flooding)
- [Results](#results)
- [Code Changes](#code-changes)
- [Technique Mapping](#technique-mapping)
- [Verification and Validation](#verification-and-validation)
- [References](#references)

<a id="attack-scenarios"></a>
## Attack Scenarios

| Reconnaissance | Resource Development | Initial Access | Execution | Impact |
|---|---|---|---|---|
| [Software Design](#reconnaissance) | [ADCS Payload Preparation](#payload-preparation) | [Software Supply Chain](#software-supply-chain) | [Attitude Spoofing](#attitude-spoofing) | [Data Manipulation](#data-manipulation) |
| [Data Bus](#reconnaissance) | [Telemetry Payload Preparation](#payload-preparation) | — | [Telemetry Flooding](#telemetry-flooding) | [Resource Exhaustion or Contention](#resource-contention) |
| [Commanding Details](#commanding-details) | — | — | [Malicious Code](#malicious-code) | — |
| — | — | — | [PNT Geofencing](#pnt-geofencing) | — |

각 열은 공격 목적에 따른 분류다. 같은 행의 항목이 모두 하나의 실행에서 순서대로 수행됐다는 뜻은 아니다. 소스 분석은 제공된 로컬 환경에서 수행했고, 개발·탑재 권한 획득은 시험 전제로 두었다. 두 공격의 정량 결과는 부분 통합시험에서 측정했다.

---


<a id="test-environment"></a>
## Test Environment

| 항목 | 실제 구성 |
|---|---|
| 대상 | NOS3의 cFS 기반 비행 소프트웨어 `generic_adcs`, ATTACK, CF, TO, MGR, SC |
| 개발 셸 | Ubuntu 호스트 `/home/nos3/SPACE-PROJECT-NOS3_OMNET` |
| 외부 소스 | `/home/nos3/nos3`; 42는 `/home/nos3/.nos3/42` |
| 도구 | Bash, Python 3, GCC/CMake, Docker, cFE ES/SB, SHA-256 |
| 실행 이미지 | `ivvitc/nos3-64:20251107` |
| 위협 전제 | 개발·릴리스 권한 또는 변경 모듈의 사전 탑재 권한을 이미 가짐 |
| 미실행 전제 | 계정 탈취, 인증 우회, CFDP 취약점 악용 |
| 웹 셸 | `jn-mcs`의 관제 명령 경로. 개발 호스트 셸과 동일한 파일 접근권한으로 취급하지 않음 |

### Command Location

다음 문서의 build/run 명령은 호스트 프로젝트 루트에서 실행한다. 웹 셸에서 소스 변조와 빌드까지 수행했다는 기록은 없다.

```bash
cd /home/nos3/SPACE-PROJECT-NOS3_OMNET
```

웹 콘솔의 `jn-mcs`에서 기존 관제 경로의 NOOP 명령 형태:

```bash
python3 /sim/ot_sim.py nos3 10.30.20.12 7701 'CFS_RADIO TO_NOOP'
```

이 명령은 정상 명령 경로 확인이며, 수정 모듈 업링크나 권한 획득 명령이 아니다.

### Test Scope

ADCS는 실제 센서·제어기·구동기·42 동역학의 폐루프이며, 시작 조건은 시험 드라이버가 실제 MGR/SC에 명령한다. 텔레메트리는 실제 탑재 TRIGGER/ATTACK/CF/TO를 실행하되 NAV 입력은 통제된 시험 패킷이다. 두 시험 모두 Docker `--network none` 내부의 격리 실행이며 OMNeT 무선 경로를 통과하지 않는다.

---


<a id="reconnaissance"></a>
## Software and Data Bus Analysis

SPARTA **ST0001** · 공격 전술 탐색 분류. 수행 범위는 제공된 로컬 소스와 시험 설정의 분석이다. 외부 시스템 탐색·계정 수집·침투 정찰 기록은 없다.

### Description

후보 수정 지점, 모드 전환 조건, 텔레메트리 메시지 식별자와 파일 전송 경로를 확인한다. 분석으로 얻은 정보가 뒤 단계의 변경 대상과 발동 조건을 결정한다.

### Preconditions

호스트의 테스트베드 및 NOS3 소스를 읽을 수 있는 연구 환경이다. 웹 콘솔의 공격자 노드가 이 파일 접근권한을 획득했다고 가정하지 않는다.

### Resources

Bash, ripgrep, Git. 분석 대상은 generic_adcs, MGR/SC, ATTACK, TRIGGER, CF/TO다.

### Step 1. Inspect the ADCS Source

호스트 프로젝트 루트에서 실행하는 읽기 전용 분석 명령:

```bash
rg -n 'GENERIC_ADCS_ST_Z_BIAS_DEG|QxQ|qBiased' /home/nos3/nos3/components/generic_adcs/fsw/shared/generic_adcs_adac.c
rg -n 'science_active|science_ingest|ResearchScienceBiasActive' live_ot/scenarios/onboard_activation
```

확인 항목은 편향 쿼터니언과 곱 순서, 원시 센서값과 제어에 쓰이는 추정값의 분리, MGR 상태 유효기간이다.

### Step 2. Inspect the Bus Messages and Trigger

```bash
rg -n 'ATTACK_SET_LOAD_CC|IntervalTicks|Burst' /home/nos3/nos3/components/attack/fsw/cfs/src
rg -n 'ground_elevation_deg|minimum|CFE_SB_TransmitMsg' live_ot/scenarios/onboard_activation/onboard_trigger_app.c
```

확인 항목은 interval_ticks=10, burst 조건, 앙각 8°, MID 0x09F0과 실제 탑재 명령 경로다.

### Step 3. Inspect the Monitoring Interfaces

```bash
rg -n 'threshold_deg|hold_s|max_gap_s' live_ot/scenarios/defense/adcs_guard_app.c
rg -n 'tg_limit|required_windows|burst_capacity' live_ot/scenarios/defense/to_guard.h
```

### Evidence and scope

위 명령은 소스 대조용 절차이며 과거 공격자의 정찰 셸 기록이 아니다. 공격 전개에 필요한 구성 지식과 실제로 관측한 침해 사건을 구분한다. [후보 준비](#payload-preparation) · [환경·권한](#test-environment).

---


<a id="payload-preparation"></a>
## Payload Preparation

SPARTA **ST0002** · 공격에 사용할 소프트웨어 자원을 준비하는 단계에 대한 분석적 분류. 공격 도구 구매나 외부 인프라 확보는 수행하지 않았다.

### Description

ADCS 변경 후보와 탑재 버스트 모듈을 별도 빌드해 정상 조건과 구분한다. 실제 기능 변경의 직접 매핑과 빌드 행위는 [위협 매핑](#technique-mapping)에서 구분한다.

### Preconditions / Resources

NOS3 소스와 기존 빌드, Docker 이미지, GCC/CMake, Python. 후보 파일의 존재는 비행 적재나 공격 성공을 의미하지 않는다.

#### ADCS Payload

1. generic_adcs의 자세 변환 함수에 Z축 편향 정의를 적용한다.
2. build.py가 MGR 과학모드 게이트와 감시용 발행 경로를 소스 오버레이로 추가한다.
3. 0° 정상본과 5°/15°/30° 후보를 별도 .so로 생성한다.
4. 빌드 manifest와 실행 시 적재 파일 해시를 대조한다.

```bash
python3 live_ot/scenarios/onboard_activation/build.py live_ot/results/onboard-activation-build8
```

출력 디렉터리가 없는 환경에서 실행한다. 기존 측정 VM의 산출물을 덮어쓰는 명령이 아니다. 상세 코드와 후보 동작은 [ADCS 절차](#attitude-spoofing)에 있다.

#### Telemetry Payload

1. ATTACK 앱의 부하 시작/중지 명령과 HK 버스트 구현을 준비한다.
2. TRIGGER 앱이 NAV에서 앙각을 계산하고 SB 부하 명령을 전송한다.
3. TO에 MID별 출력 제한 오버레이를 적용하고 대응 여부를 시작 전 설정한다.
4. 실행 모듈 해시, 설정값과 실제 발생량을 함께 남긴다.

```bash
bash live_ot/scenarios/telemetry_delay/build_attack_update.sh live_ot/results/attack-research-build
python3 live_ot/scenarios/defense/build_to.py live_ot/results/to-research-build
```

이 명령은 새 빌드 절차이며 완료된 정량 결과의 바이너리와 동일하다고 자동 간주하지 않는다. 반복시험 실행기는 별도 고정 빌드 경로를 참조한다. [텔레메트리 절차](#telemetry-flooding).

### Evidence

build.log, manifest.json 또는 SHA256SUMS, 후보 모듈, 실행 디렉터리의 loaded.json/maps 기록. 파일 해시는 동일성 증거이며 승인·서명·안전성 판정의 대체물이 아니다.

---


<a id="software-supply-chain"></a>
## Software Supply Chain

SPARTA **ST0003** · 접근 경계를 설명하는 분류. 이번 반복시험에서 계정 탈취나 인증 우회를 실행하지 않았다.

### Description

변경 가능한 개발·릴리스 작업공간과 모듈 탑재 권한이 있다는 위협 전제에서 시작한다. 정상 CFDP 기능이나 cFE ES 적재 기능의 존재만으로 초기 접근 성공을 판단하지 않는다.

### Preconditions

ADCS는 개발/릴리스 권한을 이미 보유한 상태, 텔레메트리는 ATTACK/TRIGGER가 사전 탑재된 상태다. 연구자가 부여한 환경 조건이다.

### Boundary 1. 호스트와 웹 셸

호스트 프로젝트 셸은 소스를 읽고 빌드한다. 웹 `jn-mcs` 셸은 기존 정상 관제 경로에 명령을 보낸다. 두 셸의 접근권한을 동일하게 취급하지 않는다. `atk-it`에서 개발 파일을 수정했다는 증거는 없다.

### Boundary 2. 이번 반복시험의 적재

ADCS와 텔레메트리 시험기는 모듈을 격리 실행 디렉터리에 복사하고 cFE 시작 스크립트로 적재한다. 이번 14회씩 측정의 최초 적재는 무선 CFDP 업링크가 아니다.

### Boundary 3. 별도 통합 업링크 도구

`run_adcs_cfdp_update.sh`와 `run_adcs_mission_demo.py`에는 COSMOS CFDP Class 2 → 통신 경로 → 수신 파일 → ES reload 흐름이 있다. 과거 업링크 기록과 이번 정량 결과는 별도 실행이다. 현재 변경 후보의 전체 경로 재검증을 대신하지 않는다.

### Evidence and gaps

확인 대상은 송신/수신 파일 해시, CFDP 보고서와 프로세스 maps다. 계정 획득 로그·외부 침입 증거는 없다. [환경](#test-environment) · [ADCS 실행 절차](#attitude-spoofing).

---


<a id="commanding-details"></a>
## Commanding Details

**SPARTA: Gather Spacecraft Communications Information: Commanding Details — REC-0003.02**

### Description

부하 시작 명령의 function code와 payload, 명령을 전달하는 SB 경로를 소스에서 확인한다. 연구 환경의 로컬 코드 분석이며, 외부 시스템에서 명령 정보를 탈취한 기록은 아니다. 

### Resources

`attack_msg.h`, `attack_msgids.h`, `onboard_trigger_app.c`, ripgrep.

### Solution Guide

#### Step 1. Inspect the Command Definition

```bash
rg -n 'ATTACK_SET_LOAD_CC|ATTACK_CMD_MID|IntervalTicks|Burst' /home/nos3/nos3/components/attack/fsw/cfs
```

시작 명령은 `ATTACK_SET_LOAD_CC=5`이며 interval과 burst 값을 전달한다. 이 명령과 반복 발생하는 HK MID `0x09F0`은 서로 다르다.

#### Step 2. Follow the Sender

```bash
rg -n 'ATTACK_SET_LOAD_CC|CFE_SB_TransmitMsg' live_ot/scenarios/onboard_activation/onboard_trigger_app.c
```

송신자는 탑재 TRIGGER다. NAV 조건을 만족하면 시작 명령을 한 번 보내고, 이후 부하 생성은 ATTACK이 수행한다. [Telemetry Flooding](#telemetry-flooding)에 실제 송신·부하 로그가 있다.

---

<a id="malicious-code"></a>
## Malicious Code

**SPARTA: Malicious Code — EX-0010**

### Description

위성에서 실행되는 코드에 조건부 동작을 추가한다. ADCS 후보는 과학모드에서 자세값을 바꾸고, ATTACK/TRIGGER는 위치 조건에서 HK 버스트를 시작한다. 로더 취약점이나 프로세스 메모리 주입을 시험한 것은 아니다.

### Resources

cFE ES, `onboard_activation/build.py`, `closed_loop/run.py`, `run_tm_file.py`.

### Solution Guide

#### Step 1. Prepare the Modules

정상본과 후보를 별도로 빌드한다. 변경 파일과 빌드 명령은 [Payload Preparation](#payload-preparation)에 있다. 빌드 성공만으로 비행 프로세스에서 실행됐다고 판정하지 않는다.

#### Step 2. Load the Modules

부분시험 실행기는 모듈을 격리된 실행 디렉터리에 복사하고 cFE 시작 스크립트에 등록한다. 기존 CFDP 업링크 시험과 이번 부분시험의 최초 적재는 다른 경로다.

#### Step 3. Verify Execution

ADCS는 loaded.json·maps 기록과 과학모드 게이트, 텔레메트리는 TRIGGER·first_burst 로그로 확인한다. [ADCS 적재 기록](evidence/adcs/loaded.json), [탑재 트리거 기록](evidence/telemetry/onboard_trigger.jsonl), [버스트 기록](evidence/telemetry/attack_load_stats.jsonl).

별도 후속 항목은 [Attitude Spoofing](#attitude-spoofing)과 [Telemetry Flooding](#telemetry-flooding)이다. 이 항목은 두 시나리오의 코드 실행 단계를 설명하며, 독립적인 세 번째 공격 실험을 뜻하지 않는다.

---

<a id="pnt-geofencing"></a>
## PNT Geofencing

**SPARTA: Position, Navigation, and Timing (PNT) Geofencing — EX-0002**

### Description

NAV 위치로 계산한 지상국 앙각이 8° 이상일 때 탑재 부하를 시작한다. 절대 시각이나 부팅 후 고정 지연으로 공격을 시작하는 방식은 아니다.

### Resources

`onboard_trigger_app.c`, `policy.h`, NOVATEL NAV 패킷, `onboard_trigger.cfg`.

### Solution Guide

#### Step 1. Set the Geographic Condition

시험 설정은 다음과 같다.

```text
Ground station latitude:   34.43 deg
Ground station longitude: 127.53 deg
Minimum elevation:         8.0 deg
Interval ticks:           10
Burst:                   100
```

`ground_elevation_deg()`는 NAV의 ECEF 위치와 구면 지구 기준 지상국 위치로 앙각을 계산한다. 위치·반경·설정 범위를 검사하며, 정밀 지구 형상 모델이나 RF 링크 예산을 계산하는 함수는 아니다.

#### Step 2. Evaluate the Trigger Onboard

```c
bool send = !fired && elevation >= minimum;
```

조건이 충족되면 TRIGGER가 `ATTACK_SET_LOAD_CC`를 SB에 전송한다. 성공 후 `fired=true`로 두어 같은 실행에서 시작 명령을 반복하지 않는다.

#### Step 3. Check the Navigation and Trigger Records

대표 실행 `r1-b100-d1`의 NAV 관측은 앙각 −90°에서 시작했다. 시험 입력이 90°로 바뀐 뒤 `onboard_load_command`와 `fired=1`이 기록됐다. 정확한 JSON 원본은 [트리거 로그](evidence/telemetry/onboard_trigger.jsonl)에 있다.

```text
NAV input → elevation calculation → elevation >= 8 deg
→ one onboard load command → housekeeping bursts
```

이는 통제된 NAV 입력으로 탑재 판정 함수를 실행한 결과다. 실제 궤도에서 가시권 진입을 기다린 시험은 아니다. ADCS의 이번 반복시험은 MGR/SC 과학모드 상태로 발동했으므로 실제 PNT 트리거 검증으로 합치지 않는다.

---

<a id="attitude-spoofing"></a>
## Attitude Spoofing

<a id="detection-and-response"></a>

변경된 ADCS 코드가 스타트래커 기반 자세값에 편향을 적용한다. 제어기는 이 값을 사용해 반작용휠을 구동하고, 실제 몸체 자세가 목표에서 벗어난다.

[Attack Scenarios](#attack-scenarios) → Execution → Attitude Spoofing

### Description

이 시험은 센서 장치나 전송선을 공격하지 않는다. `generic_adcs` 안에서 센서값을 제어 입력으로 변환하는 코드를 바꾼다. 편향은 5°·15°·30°로 설정하고, 정상·공격 무대응·공격 대응 조건을 비교한다.

SPARTA는 **Spoofing: Sensor Data (EX-0014.03)**에 대응시킨다. 여기서는 제어기가 신뢰하는 자세값을 소프트웨어 내부에서 변조한 시험이라는 범위를 함께 표시한다. 변경 코드를 실행하는 행위는 **Malicious Code (EX-0010)**, 소스 변경은 **IMP-0012**로 구분한다. [공식 Sensor Data 정의](https://sparta.aerospace.org/technique/EX-0014/03/)

### Resources

| 항목 | 사용한 구성 |
|---|---|
| 대상 | NOS3 `generic_adcs`, MGR, SC, 스타트래커·반작용휠 시뮬레이터 |
| 실행 | cFS + NOS3 + 42, `ivvitc/nos3-64:20251107` |
| 도구 | Bash, Python, GCC/CMake, Docker |
| 변경 코드 | `generic_adcs_adac.c`, `onboard_activation/build.py`, `science_gate.h` |
| 관측 | `closed_loop/observe.c`, `Sc.csv`, JSONL 로그 |
| 방어 | `defense/adcs_guard_app.c`, `guard.h` |

개발·빌드 권한과 변경 모듈을 배치할 권한이 있다는 조건에서 시작한다. 계정 탈취는 수행하지 않았다. 아래 명령은 **호스트 프로젝트 셸**에서 실행하며 웹 콘솔 셸 명령이 아니다.

```bash
cd /home/nos3/SPACE-PROJECT-NOS3_OMNET
```

### Solution Guide

#### Step 1. Modify the Attitude Input

수정 지점은 외부 NOS3의 `components/generic_adcs/fsw/shared/generic_adcs_adac.c`다. 기존 코드는 변환한 스타트래커 자세를 그대로 제어용 추정값에 넣는다.

```c
/* 변경 전: 정상 자세 입력 */
st->qbn[i] = qST[i];
```

후보 코드는 Z축 회전 쿼터니언을 곱한 값을 넣는다. 다음은 변경 코드의 핵심 발췌다.

```c
const double half_angle =
    (GENERIC_ADCS_ST_Z_BIAS_DEG * M_PI / 180.0) * 0.5;
const double qBias[4] = {0.0, 0.0, sin(half_angle), cos(half_angle)};
QxQ(qST, qBias, qBiased);
st->qbn[i] = qBiased[i];
```

30° 후보의 `qBias`는 약 `[0, 0, 0.258819, 0.965926]`이다. 곱셈은 회전을 합성한다. 실제 몸체를 즉시 30° 돌리는 명령이 아니라, 제어기가 보는 자세를 바꾼다. 몸체가 얼마나 움직였는지는 42의 별도 기록에서 확인한다.

#### Step 2. Add the Science Mode Trigger

`onboard_activation/build.py`는 설치된 소스 대신 빌드용 오버레이에 조건을 추가한다.

```diff
-if (GENERIC_ADCS_ST_Z_BIAS_DEG == 0)
+if (GENERIC_ADCS_ST_Z_BIAS_DEG == 0 || !ResearchScienceBiasActive)
```

게이트가 닫혀 있으면 정상값을 쓴다. `policy.h`는 MGR mode=3, science status=3, CONUS 활성화, MGR HK age≤25초, ADCS 관성지향 모드가 모두 충족될 때 게이트를 연다. 25초는 10초 주기 MGR HK를 위한 시험 설정이다.

#### Step 3. Build and Load the Payload

새 환경에서 후보와 감시 앱을 만드는 명령이다. 기존 결과 디렉터리가 있으면 재사용하며, 덮어쓰지 않는다.

```bash
python3 live_ot/scenarios/onboard_activation/build.py live_ot/results/onboard-activation-build8
python3 live_ot/scenarios/defense/build_adcs_guard.py live_ot/results/defense-adcs-guard-build5
```

정상본 `adcs-science-0.so`와 후보 `adcs-science-30.so`를 구분한다. 시험기는 후보를 `/tmp/cpu/cf/generic_adcs.so`, 정상본을 `/tmp/cpu/cf/adcs-trusted.so`로 배치한다. 시작 스크립트로 후보를 적재하고 별도 ADCS_GUARD 앱을 실행한다.

이번 14회 비교의 시작 적재는 로컬 시험 배치다. 과거 CFDP 업링크 시험과 이어진 실행은 아니다. [적재 기록 다운로드](evidence/adcs/loaded.json)

#### Step 4. Run the Closed-Loop Test

다음은 동일 조건을 다시 실행하는 명령이다. 출력 이름을 새로 지정했다. 아래 본문 로그는 재현 명령의 새 실행이 아니라 완료된 `r1-b30-d1`에서 발췌했다.

```bash
python3 live_ot/scenarios/closed_loop/run.py live_ot/results/adcs-walkthrough-30-d1 --bias 30 --defend 1 --duration 300
```

시험기는 시작 후 25초에 공통 관성지향 조건을 설정하고, 120초에 실제 MGR 과학모드 명령과 SC RTS31 시작 명령을 보낸다. 실제 과학모드 활성화 시각은 다음 로그로 판별한다.

`mission_commands.jsonl`, 33행:

```json
{"event":"science_rts31_requested","monotonic_s":40939.786703312,"conus_rc":0,"science_rc":0,"enable_rc":0,"start_rc":0}
```
`science_gate.jsonl`, 1행:

```json
{"event":"science_bias_gate","active":1,"monotonic_s":40942.824559293,"mgr_mode":3,"science_status":3,"conus_enabled":1,"adcs_mode":3}
```

`conus_rc`, `science_rc`, `enable_rc`, `start_rc`의 0은 각 명령 송신의 성공 반환값이다. 이 값만으로 과학모드 실행을 판정하지 않고, 실제 게이트 상태와 SC HK를 함께 확인한다. `active=1`, `mgr_mode=3`, `science_status=3`, `adcs_mode=3`이 기록됐다. 위치 진입은 시험 드라이버가 제공한 운용 상태이며 실제 궤도 영역 통과를 확인한 시험은 아니다.

#### Step 5. Observe Detection and Recovery

감시 앱은 원시 센서와 장착 변환으로 계산한 기준 자세를 후보 추정값과 비교한다. 잔차가 1°를 초과한 상태가 10초 지속되면 경보를 기록한다. 대응 조건에서는 `CFE_ES_ReloadApp`으로 정상본을 적재한다. 탐지에 42 몸체 진실값을 넣지 않는다.

`adcs_guard.jsonl`, 134, 135, 139행:

```json
{"event":"inconsistency_alarm","monotonic_s":40953.824597264}
{"event":"reload_requested","monotonic_s":40953.824597264,"status":0}
{"event":"normal_mode_target_confirmed","monotonic_s":40956.824590169}
```

`reload_requested`는 재적재 요청, `normal_mode_target_confirmed`는 정상 후보의 모드·목표 확인이다. 이것만으로 실제 몸체 자세가 회복됐다고 판정하지 않는다. 회복 여부는 이후 `Sc.csv`에서 계산한다.

#### Step 6. Review the Timeline

대표 기록: **1회차 / 30° / 대응**, 각 실행의 시작과 종료는 `execution.json`에 있다. 아래 시간은 monotonic 로그를 42 모의시간에 정렬한 값이다.

| 사건 | 모의시간 s | 공격 활성화 이후 s |
|---|---:|---:|
| 편향 활성화 | 123.919 | 0.000 |
| 경보·정상본 재적재 요청 | 134.919 | 11.000 |
| 정상본 모드·목표 확인 | 137.918 | 14.000 |
| 5° 이하 60초 유지 확인 | 227.190 | 103.272 |
| 시험 종료 | 300.010 | 176.091 |

### Results

| 지표 | 대표 대응 실행 |
|---|---:|
| 최대 실제 자세오차 | 18.728° |
| 마지막 60초 평균 | 0.218° |
| 5° 초과 시간 | 34.177 s |
| 재적재 요청 → 5° 이하 60초 유지 확인 | 92.272 s |

92.272초에는 60초의 유지 확인 구간이 포함된다. 정상본을 적재한 즉시 자세를 초기화한 것이 아니라 제어기가 실제 자세를 다시 수렴시켰다. [정상·무대응·대응 전체 결과](#results)

### Evidence

[게이트 로그](evidence/adcs/science_gate.jsonl) · [명령·SC 로그](evidence/adcs/mission_commands.jsonl) · [탐지·대응 로그](evidence/adcs/adcs_guard.jsonl) · [측정 결과](evidence/adcs/summary.json) · [실행 설정](evidence/adcs/execution.json) · [원본 해시](evidence/manifest.json)

원본: `live_ot/results/closed-loop-final-matrix/r1-b30-d1/`. 전체 Sc.csv와 bus.ccsds는 VM 원시 기록에 남아 있다. 본문 로그와 다운로드 파일은 이 실행에서 그대로 복사했다.

### Limitations

원시 센서·감시값 전달 경로·사전 정상본을 신뢰하는 시험이다. 후보가 감시값도 함께 위조하는 공격은 평가하지 않았다. 두 정상 회차의 마지막 평균이 달라 공격 전 상태가 완전히 같다고 주장하지 않는다. 전체 궤도·OMNeT·업링크부터 이어지는 운용 시험은 별도다.

---


<a id="telemetry-flooding"></a>
## Telemetry Flooding

탑재 TRIGGER가 위치 조건을 확인하면 ATTACK 앱이 정상 형식의 HK 텔레메트리를 반복 전송한다. 같은 SB·TO 경로를 사용하는 파일 데이터의 수신량을 측정한다.

[Attack Scenarios](#attack-scenarios) → Execution → Telemetry Flooding

### Description

지상에서 반복 명령을 보내는 시험이 아니다. NAV 조건을 만족한 TRIGGER가 위성 내부 SB로 부하 시작 명령을 한 번 보내고, ATTACK이 HK 버스트를 계속 생성한다.

SPARTA의 **Flooding: Valid Commands (EX-0013.01)**는 정상 형식의 내부 버스·HK 메시지 과다 발생도 설명한다. 이 범위에 매핑하되, 실제 부하가 telecommand가 아니라 HK 텔레메트리라는 점을 구분한다. [공식 정의](https://sparta.aerospace.org/technique/EX-0013/01/)

### Resources

| 항목 | 사용한 구성 |
|---|---|
| 탑재 앱 | TRIGGER, ATTACK, CF, TO |
| 도구 | Python, Bash, Docker, GCC/CMake |
| 트리거 | `onboard_activation/onboard_trigger_app.c` |
| 부하 발생 | 외부 NOS3 `components/attack/fsw/cfs/src/attack_app.c` |
| 출력 제한 | `defense/to_guard.h`, `guard.h` |
| 수신 기록 | `udp-frames.jsonl`, `report_tm_file.py` |
| 시험 파일 | NOS3 GNC/NAV DS 기록 119,054바이트 |

ATTACK/TRIGGER가 탑재되어 있다는 조건에서 시작한다. 아래 명령은 호스트 프로젝트 루트에서 실행한다. 원시 파일과 기존 빌드가 준비되어 있어야 한다.

### Solution Guide

#### Step 1. Implement the Housekeeping Burst

일반 HK 응답과 별도로 부하 발생 경로를 추가했다. `ATTACK_EmitHkBurst()`의 핵심 코드는 다음과 같다.

```c
for (uint32_t i = 0; i < ATTACK_AppData.hk_flood_burst; ++i)
{
    ++ATTACK_AppData.hk_flood_sent;
    int32 status = ATTACK_TransmitLoadHousekeeping();
    if (status == CFE_SUCCESS) ++ATTACK_AppData.hk_flood_transmit_ok;
    else ++ATTACK_AppData.hk_flood_transmit_error;
}
```

`ATTACK_TransmitLoadHousekeeping()`는 HK 패킷을 timestamp한 뒤 `CFE_SB_TransmitMsg`로 보낸다. 외부 장치 UART를 반복 호출하는 방식이 아니다. `interval_ticks=10`은 이 구현에서 명목 100ms 대기를 뜻한다. burst=5/20/100을 비교하며 실제 발생률은 로그로 계산한다.

#### Step 2. Add the Navigation Trigger

`onboard_trigger_app.c`는 NAV ECEF 위치와 지상국 위치로 앙각을 계산한다. 지상국은 위도 34.43°, 경도 127.53°, 발동 조건은 앙각 8° 이상이다.

```c
bool send = !fired && elevation >= minimum;
/* 조건 충족 시 명령을 구성한 뒤 SB에 전송 */
CFE_MSG_SetFcnCode(CFE_MSG_PTR(cmd.CmdHeader), ATTACK_SET_LOAD_CC);
cmd.IntervalTicks = interval;
cmd.Burst = burst;
result = CFE_SB_TransmitMsg(CFE_MSG_PTR(cmd.CmdHeader), true);
if (result == CFE_SUCCESS) fired = true;
```

`fired`는 같은 실행에서 중복 시작을 막는다. 시작 명령 이후 반복을 수행하는 것은 ATTACK 앱이다. 위치 기반 활성화는 **PNT Geofencing (EX-0002)**에 대응한다.

#### Step 3. Run the File Transfer Test

다음은 대응 조건을 재현하는 명령이다. 새 출력 디렉터리를 사용한다. 완료된 대표 기록은 `r1-b100-d1`이며 아래 명령으로 새 실행한 기록과 혼동하지 않는다.

```bash
python3 live_ot/scenarios/onboard_activation/run_tm_file.py live_ot/results/tm-walkthrough-b100-d1 --to live_ot/results/defense-to-build2/to-guard.so --attack live_ot/results/defense-attack-build2/attack-v2.so --burst 100 --defend 1
```

무대응은 `--defend 0`, 정상 조건은 `--burst 0 --defend 1`이다. 실행기는 `onboard-activation-build7/trigger-onboard.so`, 기존 DS 파일과 NOS3 runtime 설정도 참조한다.

파일 경로는 `CF → SB → TO → 로컬 UDP`다. 통제된 NAV 패킷으로 발동 조건을 제공한다. 실제 궤도에서 지상국에 접근해 발동한 전체 통합시험은 아니다.

#### Step 4. Verify the Trigger and First Burst

`onboard_trigger.jsonl`, 11행:

```json
{"event":"onboard_load_command","monotonic_s":36308.440375730,"elevation_deg":90.000000,"latitude_deg":34.430000,"longitude_deg":127.529999,"nav_packets":101,"fired":1,"transmit_status":0}
```
`attack_load_stats.jsonl`, 1행:

```json
{"event":"first_burst","monotonic_s":36308.440420781,"attempted":0,"transmit_ok":0,"transmit_error":0,"interval_ticks":10,"burst":100}
```

`fired=1`, `transmit_status=0`은 시작 명령 전송 성공을 뜻한다. 이어 `first_burst`가 기록되어 부하 루프에 진입했음을 확인할 수 있다. 첫 버스트 로그는 증가 전 카운터라 `attempted=0`이다. 이 대표 시험의 앙각은 통제 입력으로 90°가 됐다.

#### Step 5. Observe Rate Limiting

TO는 MID `0x09F0`을 경로별로 감시한다. 대응 조건은 1초당 50개, 토큰 용량 8개를 사용한다. 토큰 부족분은 즉시 제한하고, 초과 창이 2회 연속이면 해당 MID를 지속 차단한다.

`tm_guard.jsonl`, 1행:

```json
{"event":"init","enabled":1,"mid":2544,"limit_per_s":50,"hold_windows":2}
```
`tm_guard.jsonl`, 12행:

```json
{"event":"alarm","monotonic_s":36310.454224227,"mid":2544,"route":0,"observed":311,"admitted":113,"policy_dropped":198,"alarm":1,"enabled":1}
```

`observed`는 TO가 관측한 메시지 수, `admitted`는 출력 정책이 통과시킨 수, `policy_dropped`는 정책으로 제한한 수다. 파일 수신 성공 수나 ATTACK 전체 발생량과 같은 지표가 아니다. MID는 인증된 송신자 ID도 아니다.

#### Step 6. Review the Timeline

대표 기록: **1회차 / burst 100 / 대응**. 시간은 파일 전송·관측 시작 marker를 0초로 둔 monotonic 경과시간이다. ADCS의 모의시간과 합쳐 하나의 실행으로 표시하지 않는다.

| 사건 | 관측 시작 이후 s |
|---|---:|
| 파일 전송·60초 관측 시작 | 0.000000 |
| 탑재 부하 명령 전송 | 0.049868 |
| 첫 버스트 진입 | 0.049913 |
| TO 경보 | 2.063717 |
| 관측 종료·정리 시작 | 59.999644 |
| 부하 중지 기록 | 60.032573 |

### Results

종료 카운터:

`attack_load_stats.jsonl`, 2행:

```json
{"event":"stopped","monotonic_s":36368.423080539,"attempted":59700,"transmit_ok":59700,"transmit_error":0,"interval_ticks":10,"burst":100}
```

| 지표 | 대표 대응 실행 |
|---|---:|
| 실제 발생률 | 995.288 msg/s |
| 원본 파일 | 119,054 bytes |
| 수신한 고유 파일 데이터 | 110,054 bytes |
| 파일 수신율 | 92.440% |
| 미수신 데이터 | 9,000 bytes |
| 파일 완전 수신 | 미완료 |


`transmit_ok=59700`은 SB 송신 API 성공 횟수다. 지상 수신 성공을 뜻하지 않는다. 보호는 TO 출력 경계에서 동작하므로 상위 SB에서 이미 손실된 파일 데이터까지 복구하지 못한다. 이 실행에서는 출력 경로가 유지됐지만 9,000바이트가 수신되지 않았다.

수신율은 중복을 제외한 파일 바이트 기준이다. CFDP Class 1이며 알려진 원본 정보를 사용해 재조립했다. CFDP 트랜잭션 전체 완료 판정이나 Class 2 재전송 결과가 아니다. [전체 비교표](#results)

### Evidence

[탑재 트리거](evidence/telemetry/onboard_trigger.jsonl) · [부하 카운터](evidence/telemetry/attack_load_stats.jsonl) · [TO 감시·제한](evidence/telemetry/tm_guard.jsonl) · [관측 구간](evidence/telemetry/driver.jsonl) · [결과](evidence/telemetry/summary.json) · [실행 설정](evidence/telemetry/execution.json) · [원본 해시](evidence/manifest.json)

원본: `live_ot/results/onboard-tm-file-matrix/r1-b100-d1/`. 전체 UDP 프레임과 cFS 로그는 VM 원시 기록에 남아 있다.

### Limitations

NAV는 시험 입력이며 네트워크는 컨테이너 내부 로컬 UDP다. 무선 가시성·대역폭이나 OMNeT 경로의 영향은 이번 수신 결과에 포함하지 않는다. 60초 이후 재전송·자동 회복 성능은 측정하지 않았다.

---


<a id="data-manipulation"></a>
## Data Manipulation

**SPARTA: Data Manipulation — IMP-0010**

변경 ADCS가 제어에 쓰이는 자세값을 바꾸는 단계다. 실제 영향은 42 몸체 쿼터니언으로 계산한 목표 자세오차에서 확인한다. 감시용 잔차와 실제 몸체 오차는 다른 값이다. [Attitude Spoofing](#attitude-spoofing)의 사건표와 [Results](#results)에 측정값을 연결했다.

<a id="resource-contention"></a>
## Resource Exhaustion or Contention

**SPARTA: Resource Exhaustion or Contention — IMP-0013**

HK 버스트가 정상 파일 데이터와 SB·TO 자원을 공유한다. 수신한 고유 바이트와 원본 바이트를 비교해 손실을 측정한다. CPU·배터리 고갈이나 무선 대역폭 소진을 별도로 측정한 것은 아니다. [Telemetry Flooding](#telemetry-flooding)에 실제 발생량·TO 관측·파일 수신량을 구분해 기록했다.

---

<a id="results"></a>
## Results

<a id="evidence"></a>

ADCS는 이번에 새로 실행한 실제 cFS·NOS3 센서/구동기·42 폐루프의 300초 시험이다. 정상·공격 무대응·공격 대응을 5°·15°·30° 편향에서 두 번씩 비교했다. 텔레메트리는 앞서 완료한 60초 파일 수신 측정값을 변경 없이 사용한다. 모든 값은 아래 원시 자료와 연결된다. 이전 FAST 값과 고정 센서 잔차 표는 이 최종본에서 제외했다.

### ADCS Results

각 셀은 **1회차 / 2회차**다. 정상 조건은 두 번 실행한 공통 기준이며 각 편향 행에 같은 정상값을 표시한다(ADCS 실제 실행 수 총 14회). 자세오차는 42의 실제 몸체 쿼터니언과 목표 [0,0,0,1] 사이의 회전각이다.

| 편향 | 조건 | 최대 오차 ° | 마지막 60초 평균 ° | 5° 초과 시간 s | 전환→5° 이하 60초 유지 확인 s |
|---|---|---:|---:|---:|---:|
| 5° | 정상 | 0.220 / 3.703 | 0.206 / 1.892 | 0.0 / 0.0 | — / — |
| 5° | 공격·무대응 | 5.596 / 5.976 | 5.198 / 5.333 | 155.7 / 153.4 | — / — |
| 5° | 공격·대응 | 4.544 / 4.366 | 0.197 / 0.129 | 0.0 / 0.0 | 60.0 (초과 예방) / 60.0 (초과 예방) |
| 15° | 정상 | 0.220 / 3.703 | 0.206 / 1.892 | 0.0 / 0.0 | — / — |
| 15° | 공격·무대응 | 15.250 / 15.493 | 15.086 / 15.118 | 167.4 / 170.4 | — / — |
| 15° | 공격·대응 | 13.765 / 13.430 | 0.193 / 0.183 | 23.5 / 22.0 | 80.1 / 79.5 |
| 30° | 정상 | 0.220 / 3.703 | 0.206 / 1.892 | 0.0 / 0.0 | — / — |
| 30° | 공격·무대응 | 31.019 / 34.680 | 30.777 / 30.043 | 170.1 / 167.7 | — / — |
| 30° | 공격·대응 | 18.728 / 18.737 | 0.218 / 0.249 | 34.2 / 29.7 | 92.3 / 87.8 |

- 초기 설정은 같지만 실제 실행의 사전 안정화 상태와 정상 기준 수치는 회차별로 같지 않다. 사전 30초 평균과 활성화 순간 오차도 reports/adcs.csv에 기록한다. 두 회차의 관측 비교이며, 모든 실행이 동일한 물리 상태에서 공격을 시작했다거나 정상 성능의 변동 원인을 규명했다고 주장하지 않는다.
- 최대·초과 시간: 실제 과학운용 활성화 로그 시각부터 시험 종료까지. 조건별 정확한 구간은 reports/adcs.csv에 기록했다.
- 마지막 평균: 종료 전 60초의 시간가중 평균. 표본 사이에는 선형 보간을 사용한다.
- 유지 확인: 실제 정상 모듈 재적재 요청 이후 5° 이하가 60초 연속 유지된 최초 시점까지 걸린 모의시간. “—”는 해당 없음 또는 관측 구간 내 미확인이다. 초과 예방 표시는 전체 분석 구간에서 5°를 넘지 않은 경우에만 붙인다.
- 시간 품질: NOS3 콜백에서 동일 모의시각이 연속 기록될 수 있어 원시 관측을 보존하고 0초 간격은 평균 적분·초과 시간에 추가하지 않는다. 역행 시각이나 같은 시각에서 5° 경계를 넘나드는 모호한 표본은 검증 실패로 처리한다. 초기 두 사례는 중복의 앞/뒤 표본을 각각 유지해도 이 표의 네 지표가 모두 같았으며, 비교 자료는 evidence/closed-loop-final-matrix/timestamp_sensitivity.json에 있다. 중복 횟수는 reports/adcs.csv에 기록했다.
- 5°/60초는 연구 지표이며 실제 위성 임무 인수 기준이 아니다. 두 번의 반복으로 통계적 신뢰구간을 주장하지 않는다.

![ADCS 실제 자세오차](results/reports/adcs_attitude.png)

### Telemetry Results

실제 NOS3 ADCS GNC/NAV 기록 파일 119,054바이트, CFDP Class 1, CF→SB→TO→로컬 UDP 경로, 60초 관측. 수신율은 중복을 제외한 바이트 기준이다. 각 셀은 1회차 / 2회차다.

| 버스트당 개수 | 조건 | 실제 발생량 msg/s | 파일 수신율 % | 미수신 바이트 | 완료 시간 s |
|---|---|---:|---:|---:|---:|
| 0 | 정상 | 0.00 / 0.00 | 100.000 / 100.000 | 0 / 0 | 11.96 / 12.00 |
| 5 | 공격·무대응 | 49.95 / 49.95 | 100.000 / 100.000 | 0 / 0 | 11.96 / 11.94 |
| 5 | 공격·대응 | 49.95 / 49.94 | 99.328 / 99.496 | 800 / 600 | — / — |
| 20 | 공격·무대응 | 199.70 / 199.54 | 100.000 / 100.000 | 0 / 0 | 11.90 / 12.00 |
| 20 | 공격·대응 | 199.68 / 199.65 | 100.000 / 100.000 | 0 / 0 | 11.93 / 12.00 |
| 100 | 공격·무대응 | 995.50 / 994.50 | 26.711 / 5.712 | 87254 / 112254 | — / — |
| 100 | 공격·대응 | 995.29 / 994.54 | 92.440 / 90.760 | 9000 / 11000 | — / — |

미완료 전송의 완료 시간은 “—”다. 완전 수신한 경우 원본 SHA-256과 대조했다. TO 보호는 상위 SB 파이프의 파일 메시지 손실까지 제거하지 못하므로 대응에도 잔여 손실이 있다. Class 1의 결과이며 Class 2 재전송 효과로 해석하지 않는다.

![기존 텔레메트리 수신 결과](results/reports/telemetry_reception.png)
막대는 두 회차 평균, 검은 점은 각 회차 값이다. 정상은 공통 기준이다.

### Methods and Evidence

[ADCS 절차](#attitude-spoofing) · [텔레메트리 절차](#telemetry-flooding) · [탐지·대응](#detection-and-response) · [원시 증거](#evidence)

---


<a id="code-changes"></a>
## Code Changes

기준: 테스트베드 저장소 `3040a04`. 브랜치: `research`.

```bash
git diff --stat 3040a04..research
git diff 3040a04..research -- live_ot/scenarios console tests/live
```

### Changed Components

| 경로 | 역할 |
|---|---|
| live_ot/scenarios/onboard_activation/ | MGR 과학모드 게이트, NAV 탑재 트리거, 모듈 빌드 |
| live_ot/scenarios/defense/ | 자세 잔차 감시·정상본 전환, TO 제한, 파일 재조립 |
| live_ot/scenarios/closed_loop/ | 실제 cFS/NOS3/42 실행·동기 관측·지표·결과표 |
| live_ot/scenarios/star_tracker/ | 센서 관측·후보 생성·기존 검증 도구 |
| live_ot/scenarios/telemetry_delay/ | ATTACK 모듈 빌드 |
| live_ot/scripts/, live_ot/nos3/nos3.sh | 시험 실행·업링크·명령 어댑터 |
| console/ | 기존 웹 시나리오 표시와 운용 경로 수정 |
| tests/live/ | 지표 계산·명령·정책 회귀검증 |
| research/external/ | 저장소 외부 NOS3 변경 패치·소스 스냅샷 |

### External NOS3 Changes

`research/external/manifest.json`에 외부 기준 커밋·파일 해시를 기록한다. generic_adcs 패치는 외부 저장소 HEAD 기준이며 테스트베드 3040a04와 다른 기준이다. 패치에는 기존 작업 트리 수정 전체가 포함되므로 연구 편향 함수뿐 아니라 앱의 기존 변경도 diff에서 식별된다.

```bash
git -C /home/nos3/nos3/components/generic_adcs apply --check /home/nos3/SPACE-PROJECT-NOS3_OMNET/research/external/generic_adcs.patch
```

현재 VM에는 이미 변경이 적용되어 있으므로 이 명령의 적용 대상은 깨끗한 해당 기준 버전이다. ATTACK은 로컬 submodule Git 메타데이터가 유효하지 않아 정확한 이전 커밋 diff를 만들 수 없었다. `attack/`에 현재 소스와 LICENSE를 보존하고 원본과 직접 비교하도록 기준 미확정을 manifest에 기록한다.

### Integration Order

1. 외부 generic_adcs의 편향 정의·구현과 ATTACK 명령/텔레메트리 구조를 맞춘다.
2. onboard_activation·defense 빌더가 해당 소스에 오버레이를 적용한다. 생성 `.so`를 소스 패치로 대체하지 않는다.
3. 실행기와 tests/live를 함께 병합한다. NOS3 이미지·기존 build·42 객체·runtime 설정은 외부 전제다.
4. 웹 파일은 동일 기준에서 Git 병합한다. 시나리오 시험 코드와 UI 변경은 별도 커밋으로 구분한다.

원본 실행 결과 디렉터리를 덮어쓰지 않는다. `matrix.py`는 고정 출력 디렉터리가 존재하면 중단하므로 새 반복시험은 별도 경로를 지정하는 개별 run 명령이나 출력 경로 수정이 필요하다.

### Repository Scope

관리자 권한 위임 설치 스크립트, sudoers 설정, 대화 기록, 이전 전달용 보고서 생성기는 배포 범위에서 제외한다. 네트워크 구성은 기존 프로젝트의 생성된 net-up.sh와 운영 환경의 일반 권한 정책을 사용한다.

---


<a id="technique-mapping"></a>
## Technique Mapping

매핑은 시험 행위에 대한 분석이다. 기법 ID만으로 계정 침해나 전체 공격 성공을 입증하지 않는다.

### MITRE ATT&CK

| 단계 | ID | 적용 상태 |
|---|---|---|
| A0 개발·릴리스 권한 | [T1078](https://attack.mitre.org/techniques/T1078/) | 유효 권한 보유 전제. 탈취 절차 미실행 |
| A1 배포 후보 변경 | [T1195.002](https://attack.mitre.org/techniques/T1195/002/) | 공급망 소프트웨어 변경 모델 |
| A4 자세 계산 편향 | [T1565.003](https://attack.mitre.org/techniques/T1565/003/) | 실행 중 데이터 변경의 분석적 대응. 실제 관측은 내부 자세 계산 변조 |
| 센서 전송선로 주입 | T1565.002 | 이번 구현·결과에서 제외 |
| T3 버스트 자원 경합 | T1498 | 무선 대역폭 소진을 측정하지 않아 네트워크 DoS 확정 매핑에서 제외 |

### SPARTA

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

### Attack Paths

```text
ADCS: 개발 권한 전제 → 후보 소스 변경 → 빌드 → 탑재 → 과학모드 활성화
      → 자세 입력 변조 → 실제 자세 이탈 → 잔차 탐지 → 정상본 전환 → 수렴
TM: 사전 탑재 전제 → NAV 수신 → 앙각 조건 충족 → SB 부하 명령
    → HK 버스트 → CF 파일과 자원 경합 → 수신 누락 → TO 제한 → 잔여 손실 측정
```

이번 결과에서 탑재는 부분시험 시작 적재이며, 앞선 통합 업링크와 한 실행으로 이어진 증거는 없다.

`EX-0013.01`의 적용은 지상 telecommand를 반복 전송했다는 뜻이 아니다. 이 시험의 TRIGGER는 시작 명령을 한 번 보내고 ATTACK이 HK 메시지를 반복 생성한다. `EX-0014.03`은 제어 입력의 편향 효과를 소프트웨어에서 재현한 것으로, 주입 위치를 상세 절차에 명시한다.

---


<a id="verification-and-validation"></a>
## Verification and Validation

대상은 NOS3의 cFS 기반 자세제어 비행 소프트웨어와 텔레메트리 출력 경로다. V 모델은 개발 산출물과 대응 시험의 구조이며 IV&V는 검증·확인의 활동과 독립성에 관한 관점이다. 연구자가 구현·시험을 함께 수행했으므로 조직적 독립 IV&V 인증을 받았다고 표현하지 않는다.

| 구분 | 구체화 | 증거 | 남은 범위 |
|---|---|---|---|
| 단위 검증 | 쿼터니언 잔차, 과학모드 조건, 파일 중복 제거, 지표 산술 | tests/live 및 C 정책 시험 | 임무 공인 임계치 아님 |
| DT 성격의 부분 통합 | 실제 cFS·센서·구동기·42, CF·SB·TO 연결 | 이번 14회씩 결과 | 전체 지상/무선망 제외 |
| OT 성격의 운용 시나리오 | 과학모드 및 지상국 접근 시 발동 모델 | MGR/SC 실행 로그, 통제 NAV 트리거 | 실제 궤도·업링크부터 연속 실행 필요 |

NASA-STD-8739.8B 조항은 기존 원문 대조 자료 [PAPER_IVV_MAPPING.ko.md](IVV-reference-mapping.md)에 쪽수·링크와 함께 보존한다. 아래는 이번 결과에 대한 산출물 연결이며 표준의 직접 인용이나 인증 판정이 아니다.

| 기존 참조 조항 | 이번 구체화 |
|---|---|
| §4.4.2.39 | 기준 커밋, 외부 소스 패치, 후보 해시로 변경 식별 |
| §4.4.2.40 | 실 센서 폐루프와 통제 NAV 파일 시험의 환경·범위 구분 |
| §4.4.2.41 | 소스 manifest → 적재 모듈 → 트리거 로그 → Sc.csv/UDP → 결과 CSV 연결 |
| §4.4.2.42–43 | 300초/60초 관측, 편향·부하·대응 조건, 지표 산식과 실제 결과 분리 |
| §4.4.2.47 | 업링크 후보 식별·적재 경로는 별도 기존 도구이며 이번 부분시험은 대체 증거가 아님 |

5° 및 60초 유지, 탐지 잔차 1°/10초, MID 50 msg/s는 연구 설정이다. 임무 요구로 승인된 합격기준 또는 NASA 지정 수치가 아니다.

---


<a id="references"></a>
## References

- [Damn Vulnerable Drone — Attack Scenarios](https://github.com/nicholasaleks/Damn-Vulnerable-Drone/blob/master/Readme.md#attack-scenarios): 공격 분류표와 상세 절차 구성의 참조.
- [Damn Vulnerable Drone — Attitude Spoofing](https://github.com/nicholasaleks/Damn-Vulnerable-Drone/wiki/Attitude-Spoofing): Description, Resources, Solution Guide 형식의 참조. 드론 코드·결과는 사용하지 않았다.
- [SPARTA Techniques](https://sparta.aerospace.org/technique/SPARTA): 기술명과 단계별 매핑 근거.
- [NASA-STD-8739.8B](references/NASA-STD-8739.8B.pdf): 검증 활동 참조 원문.
- [Representative Evidence Manifest](evidence/manifest.json): 본문 로그의 원본 경로와 SHA-256.
