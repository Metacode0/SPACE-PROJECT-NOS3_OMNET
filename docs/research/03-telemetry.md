# Telemetry Flooding

탑재 TRIGGER가 위치 조건을 확인하면 ATTACK 앱이 정상 형식의 HK 텔레메트리를 반복 전송한다. 같은 SB·TO 경로를 사용하는 파일 데이터의 수신량을 측정한다.

[Attack Scenarios](README.md) → Execution → Telemetry Flooding

## Description

지상에서 반복 명령을 보내는 시험이 아니다. NAV 조건을 만족한 TRIGGER가 위성 내부 SB로 부하 시작 명령을 한 번 보내고, ATTACK이 HK 버스트를 계속 생성한다.

SPARTA의 **Flooding: Valid Commands (EX-0013.01)**는 정상 형식의 내부 버스·HK 메시지 과다 발생도 설명한다. 이 범위에 매핑하되, 실제 부하가 telecommand가 아니라 HK 텔레메트리라는 점을 구분한다. [공식 정의](https://sparta.aerospace.org/technique/EX-0013/01/)

## Resources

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

## Solution Guide

### Step 1. HK 버스트 구현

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

### Step 2. NAV 조건으로 시작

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

### Step 3. 파일 전송과 부하 동시 실행

다음은 대응 조건을 재현하는 명령이다. 새 출력 디렉터리를 사용한다. 완료된 대표 기록은 `r1-b100-d1`이며 아래 명령으로 새 실행한 기록과 혼동하지 않는다.

```bash
python3 live_ot/scenarios/onboard_activation/run_tm_file.py live_ot/results/tm-walkthrough-b100-d1 --to live_ot/results/defense-to-build2/to-guard.so --attack live_ot/results/defense-attack-build2/attack-v2.so --burst 100 --defend 1
```

무대응은 `--defend 0`, 정상 조건은 `--burst 0 --defend 1`이다. 실행기는 `onboard-activation-build7/trigger-onboard.so`, 기존 DS 파일과 NOS3 runtime 설정도 참조한다.

파일 경로는 `CF → SB → TO → 로컬 UDP`다. 통제된 NAV 패킷으로 발동 조건을 제공한다. 실제 궤도에서 지상국에 접근해 발동한 전체 통합시험은 아니다.

### Step 4. 트리거와 첫 버스트 확인

`onboard_trigger.jsonl`, 11행:

```json
{"event":"onboard_load_command","monotonic_s":36308.440375730,"elevation_deg":90.000000,"latitude_deg":34.430000,"longitude_deg":127.529999,"nav_packets":101,"fired":1,"transmit_status":0}
```
`attack_load_stats.jsonl`, 1행:

```json
{"event":"first_burst","monotonic_s":36308.440420781,"attempted":0,"transmit_ok":0,"transmit_error":0,"interval_ticks":10,"burst":100}
```

`fired=1`, `transmit_status=0`은 시작 명령 전송 성공을 뜻한다. 이어 `first_burst`가 기록되어 부하 루프에 진입했음을 확인할 수 있다. 첫 버스트 로그는 증가 전 카운터라 `attempted=0`이다. 이 대표 시험의 앙각은 통제 입력으로 90°가 됐다.

### Step 5. 출력 제한 확인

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

### Step 6. 사건 순서 확인

대표 기록: **1회차 / burst 100 / 대응**. 시간은 파일 전송·관측 시작 marker를 0초로 둔 monotonic 경과시간이다. ADCS의 모의시간과 합쳐 하나의 실행으로 표시하지 않는다.

| 사건 | 관측 시작 이후 s |
|---|---:|
| 파일 전송·60초 관측 시작 | 0.000000 |
| 탑재 부하 명령 전송 | 0.049868 |
| 첫 버스트 진입 | 0.049913 |
| TO 경보 | 2.063717 |
| 관측 종료·정리 시작 | 59.999644 |
| 부하 중지 기록 | 60.032573 |

## Results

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

수신율은 중복을 제외한 파일 바이트 기준이다. CFDP Class 1이며 알려진 원본 정보를 사용해 재조립했다. CFDP 트랜잭션 전체 완료 판정이나 Class 2 재전송 결과가 아니다. [전체 비교표](results/00_결과표.md)

## Evidence

[탑재 트리거](evidence/telemetry/onboard_trigger.jsonl) · [부하 카운터](evidence/telemetry/attack_load_stats.jsonl) · [TO 감시·제한](evidence/telemetry/tm_guard.jsonl) · [관측 구간](evidence/telemetry/driver.jsonl) · [결과](evidence/telemetry/summary.json) · [실행 설정](evidence/telemetry/execution.json) · [원본 해시](evidence/manifest.json)

원본: `live_ot/results/onboard-tm-file-matrix/r1-b100-d1/`. 전체 UDP 프레임과 cFS 로그는 VM 원시 기록에 남아 있다.

## Limitations

NAV는 시험 입력이며 네트워크는 컨테이너 내부 로컬 UDP다. 무선 가시성·대역폭이나 OMNeT 경로의 영향은 이번 수신 결과에 포함하지 않는다. 60초 이후 재전송·자동 회복 성능은 측정하지 않았다.
