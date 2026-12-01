# Attitude Spoofing

변경된 ADCS 코드가 스타트래커 기반 자세값에 편향을 적용한다. 제어기는 이 값을 사용해 반작용휠을 구동하고, 실제 몸체 자세가 목표에서 벗어난다.

[Attack Scenarios](README.md) → Execution → Attitude Spoofing

## Description

이 시험은 센서 장치나 전송선을 공격하지 않는다. `generic_adcs` 안에서 센서값을 제어 입력으로 변환하는 코드를 바꾼다. 편향은 5°·15°·30°로 설정하고, 정상·공격 무대응·공격 대응 조건을 비교한다.

SPARTA는 **Spoofing: Sensor Data (EX-0014.03)**에 대응시킨다. 여기서는 제어기가 신뢰하는 자세값을 소프트웨어 내부에서 변조한 시험이라는 범위를 함께 표시한다. 변경 코드를 실행하는 행위는 **Malicious Code (EX-0010)**, 소스 변경은 **IMP-0012**로 구분한다. [공식 Sensor Data 정의](https://sparta.aerospace.org/technique/EX-0014/03/)

## Resources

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

## Solution Guide

### Step 1. 자세 계산 코드 변경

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

### Step 2. 과학모드 조건 추가

`onboard_activation/build.py`는 설치된 소스 대신 빌드용 오버레이에 조건을 추가한다.

```diff
-if (GENERIC_ADCS_ST_Z_BIAS_DEG == 0)
+if (GENERIC_ADCS_ST_Z_BIAS_DEG == 0 || !ResearchScienceBiasActive)
```

게이트가 닫혀 있으면 정상값을 쓴다. `policy.h`는 MGR mode=3, science status=3, CONUS 활성화, MGR HK age≤25초, ADCS 관성지향 모드가 모두 충족될 때 게이트를 연다. 25초는 10초 주기 MGR HK를 위한 시험 설정이다.

### Step 3. 후보 빌드와 적재

새 환경에서 후보와 감시 앱을 만드는 명령이다. 기존 결과 디렉터리가 있으면 재사용하며, 덮어쓰지 않는다.

```bash
python3 live_ot/scenarios/onboard_activation/build.py live_ot/results/onboard-activation-build8
python3 live_ot/scenarios/defense/build_adcs_guard.py live_ot/results/defense-adcs-guard-build5
```

정상본 `adcs-science-0.so`와 후보 `adcs-science-30.so`를 구분한다. 시험기는 후보를 `/tmp/cpu/cf/generic_adcs.so`, 정상본을 `/tmp/cpu/cf/adcs-trusted.so`로 배치한다. 시작 스크립트로 후보를 적재하고 별도 ADCS_GUARD 앱을 실행한다.

이번 14회 비교의 시작 적재는 로컬 시험 배치다. 과거 CFDP 업링크 시험과 이어진 실행은 아니다. [적재 기록 다운로드](evidence/adcs/loaded.json)

### Step 4. 실제 자세 폐루프 실행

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

### Step 5. 탐지와 정상본 전환 확인

감시 앱은 원시 센서와 장착 변환으로 계산한 기준 자세를 후보 추정값과 비교한다. 잔차가 1°를 초과한 상태가 10초 지속되면 경보를 기록한다. 대응 조건에서는 `CFE_ES_ReloadApp`으로 정상본을 적재한다. 탐지에 42 몸체 진실값을 넣지 않는다.

`adcs_guard.jsonl`, 134, 135, 139행:

```json
{"event":"inconsistency_alarm","monotonic_s":40953.824597264}
{"event":"reload_requested","monotonic_s":40953.824597264,"status":0}
{"event":"normal_mode_target_confirmed","monotonic_s":40956.824590169}
```

`reload_requested`는 재적재 요청, `normal_mode_target_confirmed`는 정상 후보의 모드·목표 확인이다. 이것만으로 실제 몸체 자세가 회복됐다고 판정하지 않는다. 회복 여부는 이후 `Sc.csv`에서 계산한다.

### Step 6. 사건 순서와 자세 영향 확인

대표 기록: **1회차 / 30° / 대응**, 각 실행의 시작과 종료는 `execution.json`에 있다. 아래 시간은 monotonic 로그를 42 모의시간에 정렬한 값이다.

| 사건 | 모의시간 s | 공격 활성화 이후 s |
|---|---:|---:|
| 편향 활성화 | 123.919 | 0.000 |
| 경보·정상본 재적재 요청 | 134.919 | 11.000 |
| 정상본 모드·목표 확인 | 137.918 | 14.000 |
| 5° 이하 60초 유지 확인 | 227.190 | 103.272 |
| 시험 종료 | 300.010 | 176.091 |

## Results

| 지표 | 대표 대응 실행 |
|---|---:|
| 최대 실제 자세오차 | 18.728° |
| 마지막 60초 평균 | 0.218° |
| 5° 초과 시간 | 34.177 s |
| 재적재 요청 → 5° 이하 60초 유지 확인 | 92.272 s |

92.272초에는 60초의 유지 확인 구간이 포함된다. 정상본을 적재한 즉시 자세를 초기화한 것이 아니라 제어기가 실제 자세를 다시 수렴시켰다. [정상·무대응·대응 전체 결과](results/00_결과표.md)

## Evidence

[게이트 로그](evidence/adcs/science_gate.jsonl) · [명령·SC 로그](evidence/adcs/mission_commands.jsonl) · [탐지·대응 로그](evidence/adcs/adcs_guard.jsonl) · [측정 결과](evidence/adcs/summary.json) · [실행 설정](evidence/adcs/execution.json) · [원본 해시](evidence/manifest.json)

원본: `live_ot/results/closed-loop-final-matrix/r1-b30-d1/`. 전체 Sc.csv와 bus.ccsds는 VM 원시 기록에 남아 있다. 본문 로그와 다운로드 파일은 이 실행에서 그대로 복사했다.

## Limitations

원시 센서·감시값 전달 경로·사전 정상본을 신뢰하는 시험이다. 후보가 감시값도 함께 위조하는 공격은 평가하지 않았다. 두 정상 회차의 마지막 평균이 달라 공격 전 상태가 완전히 같다고 주장하지 않는다. 전체 궤도·OMNeT·업링크부터 이어지는 운용 시험은 별도다.
