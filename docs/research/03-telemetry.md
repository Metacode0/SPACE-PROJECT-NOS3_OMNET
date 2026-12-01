# 탑재 텔레메트리 버스트 절차

**전술:** Execution · ST0004 → Impact · ST0009. NAV 조건으로 탑재 부하 코드를 실행하고 파일 수신 영향을 측정한다.

## T0. 전제·배치

ATTACK과 TRIGGER 모듈이 탑재되어 있다는 전제다. 이번 부분시험은 시작 스크립트로 모듈을 적재한다. 지상에서 매 버스트를 주입하는 구조가 아니다.

## T1. 소스와 명령 구조

외부 NOS3 `components/attack/fsw/cfs/src/attack_app.c`, `attack_app.h`, `attack_msg.h`가 부하 발생기와 명령 구조를 구현한다. `ATTACK_SET_LOAD_CC=5`, `ATTACK_STOP_LOAD_CC=6`이다. GSW의 ATTACK_CMD/TLM 정의가 비행 코드의 필드와 대응한다.

TRIGGER는 `live_ot/scenarios/onboard_activation/onboard_trigger_app.c`다. NAV ECEF 위치로 지상국 고도를 계산한 뒤 SB로 ATTACK 부하 시작 명령을 한 번 전송한다.

## T2. 탑재 트리거

```text
NAV 패킷 → TRIGGER → 지상국 앙각 ≥ 8°
→ ATTACK_SET_LOAD_CC(interval_ticks=10, burst=N)
→ ATTACK HK MID 0x09F0 버스트 → Software Bus → TO
```

지상국 설정: 위도 34.43°, 경도 127.53°. 위치·반경·설정값 유효성을 검사한다. 이번 반복시험의 NAV는 `tm_file_fixture.c`가 제공한 통제 입력이다. 실제 궤도에서 지상국 재접근으로 발동한 증거와 구분한다.

## T3. 부하와 파일 전송

버스트당 5/20/100개, interval_ticks=10(명목 100ms)을 사용한다. 실제 발생량은 약 50/200/995 msg/s이며 로그에서 계산한다. 시험 파일은 실제 NOS3 GNC/NAV DS 기록 `dt2000001002228.ds`, 119,054바이트다.

```text
CFDP Class 1 파일 분할 → SB → TO → 로컬 UDP 수신기
                         ↑ ATTACK HK와 자원 경합
```

## T4. 실행 명령

```bash
python3 live_ot/scenarios/onboard_activation/run_tm_file.py live_ot/results/tm-research-b100-d0 --to live_ot/results/defense-to-build2/to-guard.so --attack live_ot/results/defense-attack-build2/attack-v2.so --burst 100 --defend 0
python3 live_ot/scenarios/onboard_activation/run_tm_file.py live_ot/results/tm-research-b100-d1 --to live_ot/results/defense-to-build2/to-guard.so --attack live_ot/results/defense-attack-build2/attack-v2.so --burst 100 --defend 1
```

각 명령은 새 출력 디렉터리가 필요하다. 실행기는 기존 `onboard-activation-build7/trigger-onboard.so`, DS 원본, NOS3 빌드 및 runtime 설정을 참조한다. 정상 조건은 burst=0이며 TRIGGER를 시작하지 않는다. 단독 clone만으로 이러한 외부 준비물이 생기지는 않는다.

## T5. 측정·증거

| 파일 | 측정 |
|---|---|
| onboard_trigger.jsonl | 앙각과 onboard_load_command 시각 |
| attack_load_stats.jsonl | 실제 부하 발생 기록 |
| tm_guard.jsonl | 관측·통과·정책 차단 메시지 수 |
| udp-frames.jsonl | 수신 CFDP 프레임 |
| summary.json | 파일 수신율·누락 바이트·완료 시간 |
| cfs.log | SB/TO 오류와 출력 경로 상태 |

수신율은 중복을 제외한 파일 바이트/119,054이다. 완전 수신은 원본 해시로 대조한다. Class 1 재조립 결과이며 ACK/NAK 기반 Class 2 전송 완료 증거가 아니다. 60초 동안 미완료한 전송은 완료시간을 표시하지 않는다.
